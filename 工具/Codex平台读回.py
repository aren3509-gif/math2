"""把 Codex 官方会话接口或完整分页导出中的实发消息转换成闸门导入格式。"""
import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path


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
                        raise ValueError(f'{method} 失败：{response["error"].get("message")}')
                    return response['result']
            raise ValueError('官方会话接口已关闭，未取得完整回复')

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


def read_export(path, thread_id):
    data = json.loads(path.read_bytes())
    info = data['exportInfo']
    if (data['thread']['id'] != thread_id or info.get('paginationComplete') is not True
            or info.get('textPreservedVerbatim') is not True
            or info.get('turnCount') != len(data['turns'])):
        raise ValueError('会话号不符或原文分页导出不完整')
    return data['turns']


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--线程', default=os.getenv('CODEX_THREAD_ID'))
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--原始导出', type=Path)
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
    turns = (read_export(args.原始导出, args.线程) if args.原始导出 else
             asyncio.run(read_live(args.线程, args.本地历史)))
    items = messages(turns)
    if args.列消息:
        for msg in items:
            lines = msg['text'].splitlines()
            print(msg['id'], msg.get('phase'), lines[-1][:64] if lines else '')
        return
    if not (args.天 and args.天 > 0 and args.起流水 and args.止流水
            and 0 < args.起流水 <= args.止流水):
        parser.error('需要正整数天数和完整放行流水范围')
    ids = [item['id'] for item in items]
    start, end = ids.index(args.首消息), ids.index(args.末消息)
    if end < start:
        raise ValueError('实际消息范围颠倒')
    selected = items[start:end + 1]
    # 不按末标过滤消息，缺末标、多发或少发交给实发核对原样报告。
    print(json.dumps({'天': args.天, '起号': args.起流水, '止号': args.止流水,
                      '来源': 'Codex 会话 ' + args.线程,
                      '消息': [{'消息ID': item['id'], '图文': observed_parts(item['text'])}
                             for item in selected]}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, ValueError, TypeError, TimeoutError) as exc:
        sys.exit(f'Codex 平台读回失败：{exc}')
