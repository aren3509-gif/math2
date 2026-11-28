"""把 Codex 官方会话接口或完整分页导出中的实发消息转换成闸门导入格式。"""
from contextlib import nullcontext
import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath


class Unavailable(Exception):
    """当前官方接口不可用或当前主机不持有该线程。"""


async def read_live(thread_id, local_history):
    command = ['codex', 'app-server']
    if not local_history:
        command.append('proxy')
    process = await asyncio.create_subprocess_exec(
        *command, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        limit=32 * 1024 * 1024)
    counter = 0

    async def call(method, params):
        nonlocal counter
        counter += 1
        request = {'id': counter, 'method': method, 'params': params}
        process.stdin.write(json.dumps(request).encode() + b'\n')
        await process.stdin.drain()
        async with asyncio.timeout(30):
            while line := await process.stdout.readline():
                response = json.loads(line)
                if response.get('id') == counter:
                    if 'error' in response:
                        error = response['error']
                        message = str(error.get('message', ''))
                        if error.get('code') == -32601 or 'thread not loaded' in message.lower():
                            raise Unavailable(f'{method}：{message}')
                        raise ValueError(f'{method} 失败：{message}')
                    return response['result']
            raise Unavailable('官方会话接口已关闭，未取得完整回复')

    try:
        await call('initialize', {'clientInfo': {'name': 'math2_readback', 'version': '1.0'},
                                  'capabilities': {'experimentalApi': True}})
        process.stdin.write(b'{"method":"initialized"}\n')
        metadata = await call('thread/read', {'threadId': thread_id})
        if metadata['thread']['id'] != thread_id:
            raise ValueError('官方接口返回了其他会话')
        turns, cursors = [], set()
        cursor = None
        while True:
            page = await call('thread/turns/list', {'threadId': thread_id, 'itemsView': 'full',
                              'sortDirection': 'asc', 'limit': 25, 'cursor': cursor})
            for turn in page['data']:
                if turn.get('itemsView') != 'full':
                    raise ValueError('接口未返回完整消息')
                turns.append(turn)
            cursor = page['nextCursor']
            if cursor is None:
                return turns
            if not cursor or cursor in cursors:
                raise ValueError('分页游标异常')
            cursors.add(cursor)
    finally:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        await process.wait()


def verified_turns(data, thread_id):
    info = data['exportInfo']
    if (data['thread']['id'] != thread_id or info.get('paginationComplete') is not True
            or info.get('textPreservedVerbatim') is not True
            or info.get('turnCount') != len(data['turns'])):
        raise ValueError('会话号不符或原文分页导出不完整')
    return data['turns']


def read_export(path, thread_id):
    return verified_turns(json.loads(path.read_bytes()), thread_id)


def current_branch_messages(conversation):
    nodes = conversation['mapping']
    key = conversation['current_node']
    seen, result = set(), []
    while key is not None:
        if key in seen or key not in nodes:
            raise ValueError('账户导出的当前分支断链或重复')
        seen.add(key)
        node = nodes[key]
        if node['id'] != key:
            raise ValueError('账户导出节点编号不一致')
        parent = node['parent']
        if parent is not None and key not in nodes[parent]['children']:
            raise ValueError('账户导出父子节点不一致')
        msg = node['message']
        key = parent
        if not msg or msg['author']['role'] != 'assistant':
            continue
        if (msg.get('metadata') or {}).get('is_visually_hidden_from_conversation') is True:
            continue
        if msg.get('recipient') not in (None, 'all') or msg.get('channel') in ('analysis', 'tool'):
            continue
        content = msg['content']
        item = {'type': 'agentMessage', 'id': msg['id'], 'text': ''}
        if (content.get('content_type') == 'text' and isinstance(content.get('parts'), list)
                and len(content['parts']) == 1 and isinstance(content['parts'][0], str)):
            item['text'] = content['parts'][0]
        else:
            item['account_content'] = content
        result.append(item)
    if not seen:
        raise ValueError('账户导出缺少当前分支')
    return messages([{'id': conversation['current_node'], 'items': reversed(result)}])


def account_messages(path, thread_id):
    """在本机扫描导出 JSON，不解包 ZIP，不输出其他对话。"""
    found = None

    def inspect(document):
        nonlocal found
        records = document.get('conversations', [document]) if isinstance(document, dict) else document
        if not isinstance(records, list):
            return
        for row in records:
            if not isinstance(row, dict):
                continue
            thread = row.get('thread') or {}
            if not isinstance(thread, dict):
                continue
            if thread_id not in (row.get('conversation_id'), row.get('id'), thread.get('id')):
                continue
            if found is not None:
                raise ValueError('同一线程匹配多份导出，须选择唯一原件')
            if thread.get('id') == thread_id and 'exportInfo' in row:
                found = messages(verified_turns(row, thread_id))
            elif 'mapping' in row and 'current_node' in row:
                if any(row.get(k) not in (None, thread_id) for k in ('id', 'conversation_id')):
                    raise ValueError('账户导出的会话标识冲突')
                found = current_branch_messages(row)
            else:
                raise ValueError('已找到目标线程，但原文结构未获支持')

    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            for entry in archive.infolist():
                name = entry.filename.lower()
                if not name.endswith('.json') or not any(
                        key in name for key in ('conversation', 'codex', 'thread', thread_id.lower())):
                    continue
                if entry.file_size > 256 * 1024 * 1024:
                    raise ValueError('导出成员超过 256 MiB，请从官方导出查看器定位单份会话 JSON')
                with archive.open(entry) as stream:
                    inspect(json.load(stream))
    else:
        with path.open('rb') as stream:
            inspect(json.load(stream))
    if found is None:
        raise ValueError('导出中没有找到支持格式的目标线程；请用官方导出查看器核对')
    return found


def messages(turns):
    seen_turns, seen_items = set(), set()
    result = []
    for turn in turns:
        if turn['id'] in seen_turns:
            raise ValueError('分页中有重复轮次')
        seen_turns.add(turn['id'])
        for item in turn['items']:
            if item.get('type') != 'agentMessage':
                continue
            key = item['id']
            if not key or key in seen_items or not isinstance(item['text'], str):
                raise ValueError('平台消息 ID 或正文异常')
            seen_items.add(key)
            result.append(item)
    return result


# 闸门为 Codex 输出的内嵌图片独占一段。保留文字段内的全部原始空白。
INLINE_IMAGE = re.compile(r'!\[课堂配图\]\(<([^<>\r\n]+)>\)')


def observed_parts(body):
    result, pending = [], []
    for block in body.split('\n\n'):
        image = INLINE_IMAGE.fullmatch(block)
        if image:
            if pending:
                result.append({'类型': '文字', '正文': '\n\n'.join(pending)})
                pending = []
            # 原消息中的引用可核顺序。实收原图须由平台附件或手机原文件另行补证。
            result.append({'类型': '图', '平台图片引用': image[1]})
        else:
            pending.append(block)
    if pending:
        result.append({'类型': '文字', '正文': '\n\n'.join(pending)})
    return result


def received_parts(item, archive):
    if 'account_content' not in item:
        return observed_parts(item['text'])
    content = item['account_content']
    if content.get('content_type') not in ('text', 'multimodal_text') or not isinstance(content.get('parts'), list):
        raise ValueError(f"所选实际消息 {item['id']} 含未支持的内容格式")
    result = []
    for part in content['parts']:
        if isinstance(part, str):
            result.extend(observed_parts(part))
            continue
        if not isinstance(part, dict) or part.get('content_type') != 'image_asset_pointer':
            raise ValueError(f"所选实际消息 {item['id']} 含未支持的附件格式")
        image = {'类型': '图'}
        pointer = re.fullmatch(r'(?:file-service|sediment)://(file[-_][A-Za-z0-9_-]+)', str(part.get('asset_pointer', '')))
        if pointer and archive:
            asset_id = pointer[1]
            candidates = []
            for entry in archive.infolist():
                name = PurePosixPath(entry.filename)
                if entry.is_dir():
                    continue
                is_image = name.suffix.lower() in ('.png', '.jpg', '.jpeg', '.gif', '.webp')
                if name.name == asset_id or (is_image and (name.stem == asset_id or name.parent.name == asset_id)):
                    candidates.append(entry)
            if len(candidates) > 1:
                raise ValueError(f"所选实际消息 {item['id']} 的附件标识对应多个文件")
            if candidates:
                entry = candidates[0]
                if entry.file_size > 128 * 1024 * 1024 or part.get('size_bytes') not in (None, entry.file_size):
                    raise ValueError(f"所选实际消息 {item['id']} 的附件大小超限或与元数据不符")
                with archive.open(entry) as stream:
                    image['附件SHA256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
        result.append(image)
    return result


def automatic_messages(thread_id):
    errors = []
    for local, label in ((False, '客户端接口'), (True, '本机历史')):
        try:
            turns = asyncio.run(read_live(thread_id, local))
            return messages(turns), None
        except (Unavailable, OSError, TimeoutError) as exc:
            errors.append(f'{label}：{str(exc) or type(exc).__name__}')
    archive = os.getenv('MATH2_CODEX_EXPORT')
    if archive:
        path = Path(archive).expanduser()
        return account_messages(path, thread_id), path
    raise Unavailable('；'.join(errors) + '。有账户导出时可指定 --账户导出 或 MATH2_CODEX_EXPORT。')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--线程', default=os.getenv('CODEX_THREAD_ID'))
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--原始导出', type=Path)
    source.add_argument('--账户导出', type=Path, help='在导出所在电脑读取 ZIP 或单份会话 JSON')
    source.add_argument('--本地历史', action='store_true', help='在保存该线程的 Codex 主机启动官方 stdio 接口')
    parser.add_argument('--列消息', action='store_true')
    parser.add_argument('--天', type=int)
    parser.add_argument('--起流水', type=int)
    parser.add_argument('--止流水', type=int)
    parser.add_argument('--首消息')
    parser.add_argument('--末消息')
    args = parser.parse_args()
    if not args.线程:
        parser.error('需要实际的 Codex 线程 ID')
    account = None
    if args.账户导出:
        items = account_messages(args.账户导出, args.线程)
        account = args.账户导出
    elif args.原始导出:
        items = messages(read_export(args.原始导出, args.线程))
    elif args.本地历史:
        items = messages(asyncio.run(read_live(args.线程, True)))
    else:
        items, account = automatic_messages(args.线程)
    if args.列消息:
        for msg in items:
            lines = msg['text'].splitlines()
            print(msg['id'], msg.get('phase'), lines[-1][:64] if lines else ('[图文或其他内容]' if 'account_content' in msg else ''))
        return
    if not (args.天 and args.天 > 0 and args.起流水 and args.止流水
            and 0 < args.起流水 <= args.止流水):
        parser.error('需要正整数天数和完整放行流水范围')
    ids = [item['id'] for item in items]
    start, end = ids.index(args.首消息), ids.index(args.末消息)
    if end < start:
        raise ValueError('实际消息范围颠倒')
    selected = items[start:end + 1]
    with zipfile.ZipFile(account) if account and zipfile.is_zipfile(account) else nullcontext() as archive:
        actual = [{'消息ID': item['id'], '图文': received_parts(item, archive)} for item in selected]
    source_name = 'Codex 账户导出 ' if account else 'Codex 会话 '
    # 不按末标过滤消息，缺末标、多发或少发交给实发核对原样报告。
    print(json.dumps({'天': args.天, '起号': args.起流水, '止号': args.止流水,
                      '来源': source_name + args.线程,
                      '消息': actual}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (Unavailable, OSError, KeyError, ValueError, TypeError, TimeoutError, zipfile.BadZipFile) as exc:
        sys.exit(f'Codex 平台读回失败：{exc}')
