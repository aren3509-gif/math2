"""按平台导出顺序核对实际课堂消息；库内仅留范围、来源标识与内容摘要。"""
from copy import deepcopy
import hashlib
import json
import os
import re
import tempfile
import time
from pathlib import Path
from urllib.parse import unquote


def digest(data):
    return hashlib.sha256(data).hexdigest()


def attachment_hash(part, folder):
    file = part.get('附件')
    claimed = part.get('附件SHA256')
    if claimed is not None and (not isinstance(claimed, str) or not re.fullmatch('[0-9a-fA-F]{64}', claimed)):
        raise ValueError('附件SHA256须为导出元数据中的完整SHA256')
    if not file:
        return claimed.lower() if claimed else None
    if not isinstance(file, str):
        raise ValueError('附件须为导出目录内的相对路径')
    path = (folder / file).resolve()
    if not path.is_relative_to(folder) or Path(file).is_absolute():
        raise ValueError('附件路径超出导出目录')
    if not path.exists():
        return claimed.lower() if claimed else None
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if claimed and actual != claimed.lower():
        # 字节是实际证据；保留导出内在矛盾，保存时一同报告。
        return '附件与导出SHA256不符'
    return actual


def observed_message(message, folder):
    if not isinstance(message, dict) or not isinstance(message.get('消息ID'), str) or not message['消息ID'].strip():
        raise ValueError('每条实际消息需要平台消息ID')
    if ('正文' in message) == ('图文' in message):
        raise ValueError('每条实际消息须有正文或按序列出的图文')
    parts = message.get('图文', [{'类型': '文字', '正文': message.get('正文')}])
    if not isinstance(parts, list):
        raise ValueError('图文须按实际消息顺序列出')
    summary = []
    marker = None
    for i, part in enumerate(parts):
        if not isinstance(part, dict):
            raise ValueError('图文段格式错误')
        if part.get('类型') == '图':
            image = {'类型': '图', '哈希': attachment_hash(part, folder)}
            if '平台图片引用' in part:
                name = Path(unquote(part['平台图片引用'])).name
                image['引用文件名指纹'] = digest(name.encode())
            summary.append(image)
        elif part.get('类型') == '文字' and isinstance(part.get('正文'), str):
            body = part['正文']
            if i == len(parts) - 1:
                match = re.search(r'(?:\A|\n\n)✅ 第([0-9]+)天·第([0-9]+)条\Z', body)
                if match:
                    marker = match.group().removeprefix('\n\n')
                    body = body[:match.start()]
                    if not body:
                        continue
            summary.append({'类型': '文字', '哈希': digest(body.encode())})
        else:
            raise ValueError('图文须为文字（正文）或图（附件路径或平台SHA256）')
    return {'消息ID': message['消息ID'], '末标': marker, '图文': summary}


def scope(data):
    if not isinstance(data, dict):
        raise ValueError('实发核对数据须为对象')
    day, first, last = (data.get(key) for key in ('天', '起号', '止号'))
    if any(type(v) is not int for v in (day, first, last)) or day < 1 or not 1 <= first <= last:
        raise ValueError('天、起号和止号须为有效的正整数范围')
    if not isinstance(data.get('来源'), str) or not data['来源'].strip():
        raise ValueError('需要本次平台导出的稳定来源标识')
    if not isinstance(data.get('消息'), list):
        raise ValueError('需要按导出顺序列出的消息数组')
    return day, first, last, data['来源']


def range_problems(report):
    day, first, last, _ = scope(report)
    actual = report['消息']
    issues = []
    if len(actual) != last - first + 1:
        issues.append(f'第{day}天第{first}—{last}条应有{last-first+1}条，平台范围内实有{len(actual)}条')
    ids = [msg['消息ID'] for msg in actual]
    if len(ids) != len(set(ids)):
        issues.append('本次导出含重复平台消息ID')
    return issues


# 实发原文与放行原文都已核回。仅在归档核验中结案这一条历史排版差异。
# 实际为“【段首】”与换行之间多两个 ASCII 空格。正文原字节和两份证据保持不变。
ARCHIVED_LAYOUT_DIFFERENCE = (
    3, 7, 'msg_0b1d0ab7a5ff6505016b03237ddc9c87d088872e25160119a0', '✅ 第3天·第7条', 1,
    '0c1e3136e8a42d736b5f74a18edeb3e322b8bd6fa713c6695bd87a01e6bbfeb9',
    '3795d2641da86840480bb15c66025960db4057eaf515e3cde804cbba2909fd7d',
)


def message_problems(day, seq, message, expected, *, archive_check=False, pending=None):
    issues, unknown = [], []
    label = f'第{day}天·第{seq}条'
    wanted = expected(day, seq)
    classroom_number = seq
    if isinstance(wanted, dict):
        classroom_number = wanted['课堂条号']
        wanted = wanted['待发图文']
    if message['末标'] != f'✅ 第{day}天·第{classroom_number}条':
        issues.append(f'{label}放行对应的课堂末标缺失或不一致')
    if wanted is None:
        issues.append(f'{label}的平台消息没有对应的正式放行')
        return issues, unknown
    observed = message['图文']
    if [part['类型'] for part in observed] != [part['类型'] for part in wanted]:
        issues.append(f'{label}图文顺序或数量不符')
        return issues, unknown
    for n, (source, target) in enumerate(zip(observed, wanted), 1):
        if '引用文件名指纹' in source and '文件' in target:
            if source['引用文件名指纹'] != digest(Path(target['文件']).name.encode()):
                issues.append(f'{label}第{n}段图片引用与放行不符')
        if source['类型'] == '图' and source['哈希'] is None:
            unknown.append(f'{label}第{n}段图片缺实际附件字节或平台SHA256')
            if pending is not None:
                pending.append((day, seq, classroom_number, message['消息ID'], n, target['哈希']))
        elif source['哈希'] != target['哈希']:
            difference = (day, seq, message['消息ID'], message['末标'], n, source['哈希'], target['哈希'])
            confirmed_layout = archive_check and source['类型'] == '文字' and difference == ARCHIVED_LAYOUT_DIFFERENCE
            if not confirmed_layout:
                issues.append(f'{label}第{n}段{source["类型"]}与放行不符')
    return issues, unknown


def comparison(report, expected, *, archive_check=False):
    day, first, last, _ = scope(report)
    issues = range_problems(report)
    unknown = []
    for seq, message in enumerate(report['消息'][:last-first+1], first):
        errors, missing = message_problems(day, seq, message, expected, archive_check=archive_check)
        issues.extend(errors)
        unknown.extend(missing)
    return issues, unknown


def import_export(export, root, expected):
    data = json.loads(export.read_text(encoding='utf-8-sig'))
    day, first, last, source = scope(data)
    # 必须能定位相应课堂；该课堂中实际多发的消息仍须作为证据。
    expected(day, first)
    report = {'天': day, '起号': first, '止号': last, '来源': source,
              '消息': [observed_message(msg, export.parent.resolve()) for msg in data['消息']]}
    issues, unknown = comparison(report, expected)
    return record_report(report, root), issues, unknown


def supplement_report(original, attachments, source, expected):
    """只补原平台读回中的缺图；每条补证绑定放行流水、消息ID和图文位置。"""
    _, first, last, _ = scope(original)
    report = deepcopy(original)
    report.pop('登记纳秒', None)
    report['来源'] = source
    for (seq, message_id, position), actual in attachments.items():
        if not first <= seq <= last or position < 1:
            raise ValueError('附件位置超出原读回范围')
        message = report['消息'][seq - first]
        if message['消息ID'] != message_id or position > len(message['图文']):
            raise ValueError('补证与原平台消息或图文位置不符')
        part = message['图文'][position - 1]
        if (part.get('类型') != '图' or '哈希' not in part or part['哈希'] is not None
                or not isinstance(actual, str)
                or not re.fullmatch('[0-9a-f]{64}', actual)):
            raise ValueError('补证只接受原读回缺图的实际SHA256')
        part['哈希'] = actual
    issues, unknown = comparison(report, expected, archive_check=True)
    if issues or unknown:
        raise ValueError('；'.join(issues + unknown))
    return report


def read_report(path):
    report = json.loads(path.read_bytes())
    day, first, last, source = scope(report)
    timestamp = report.pop('登记纳秒')
    key = digest(json.dumps(report, ensure_ascii=False, sort_keys=True).encode())
    group = digest(json.dumps([first, last, source], ensure_ascii=False).encode())[:20]
    if (type(timestamp) is not int or path.stem != f'{group}-{timestamp:020d}-{key}'
            or path.parent.name != f'第{day:02d}天'):
        raise ValueError('证据摘要身份或路径不符')
    return report, timestamp, key


def import_attachment_supplement(export, original, root, expected):
    original = original.resolve()
    if not original.is_relative_to(root.resolve()):
        raise ValueError('补图原记录必须来自实发核对档案')
    report, _, key = read_report(original)
    data = json.loads(export.read_text(encoding='utf-8-sig'))
    source = data['来源']
    if not isinstance(source, str) or not source.strip():
        raise ValueError('需要本次附件来源')
    attachments = {}
    for row in data['附件']:
        seq, message_id, position = (row[key] for key in ('放行流水', '平台消息ID', '图文位置'))
        slot = (seq, message_id, position)
        if type(seq) is not int or type(position) is not int or slot in attachments:
            raise ValueError('补图位置格式错误或重复')
        attachments[slot] = attachment_hash(row, export.parent.resolve())
    if not attachments:
        raise ValueError('补图清单为空')
    supplement = supplement_report(report, attachments, f'{source}；原读回 {key}', expected)
    return record_report(supplement, root)


def record_report(report, root, *, return_path=False):
    day, first, last, source = scope(report)
    evidence = json.dumps(report, ensure_ascii=False, sort_keys=True).encode()
    folder = root / f'第{day:02d}天'
    folder.mkdir(parents=True, exist_ok=True)
    key = digest(evidence)
    # 重导同一份当前证据不累计；纠正过的原始消息仍可再次提交真实读回。
    group = digest(json.dumps([first, last, source], ensure_ascii=False).encode())[:20]
    previous = max(folder.glob(group + '-*.json'), default=None)
    unchanged = previous is not None and previous.stem.endswith('-' + key)
    if unchanged:
        # 后续另一批可以重新读到同一编号的修订。再导入本范围时保留真实先后。
        last_seen = int(previous.stem.split('-')[1])
        for other in folder.glob('*-*.json'):
            if int(other.stem.split('-')[1]) <= last_seen:
                continue
            saved = json.loads(other.read_bytes())
            begin, end = max(first, saved['起号']), min(last, saved['止号'])
            if begin <= end and (saved['消息'][begin-saved['起号']:end-saved['起号']+1]
                                 != report['消息'][begin-first:end-first+1]):
                unchanged = False
                break
    if not unchanged:
        stamp = time.time_ns()
        path = folder / f'{group}-{stamp:020d}-{key}.json'
        stamped = dict(report, 登记纳秒=stamp)
        with tempfile.NamedTemporaryFile(dir=folder, prefix='.写入-', delete=False) as tmp:
            tmp.write((json.dumps(stamped, ensure_ascii=False, indent=1) + '\n').encode())
        os.replace(tmp.name, path)
    if return_path:
        return previous if unchanged else path
    return key


# 2026-11-27 用户不便导出平台数据，明确授权第3天放行流水20—34以本人确认代替平台逐字比对。
# 清单字节固定，只核这15条；清单被改、扩大或范围外的放行仍按平台导出严格核对。
DAY3_ATTESTED_LIST = '第03天-用户确认免核.json'
DAY3_ATTESTED_SHA256 = 'c4b24d7216e16e6c2fb79e6eb67bf4a23f44180291ead4968d325fcf602a991a'
DAY3_ATTESTED_RANGE = tuple(range(20, 35))


def user_attested(root, expected):
    path = root / DAY3_ATTESTED_LIST
    if not path.is_file():
        return set(), []
    data = path.read_bytes()
    if digest(data) != DAY3_ATTESTED_SHA256:
        return set(), ['第3天用户确认免核清单被改动，不能使用']
    rows = json.loads(data)['清单']
    if [row['放行流水'] for row in rows] != list(DAY3_ATTESTED_RANGE):
        return set(), ['第3天用户确认免核清单范围不符']
    problems = []
    session = json.loads((root.parent / '第03天.json').read_text(encoding='utf-8'))
    repo = root.parent.parent.parent
    for row in rows:
        seq = row['放行流水']
        entries = session.get('放行', [])
        entry = entries[seq - 1] if seq <= len(entries) else {}
        draft = repo / row['放行文件']
        if (entry.get('序号') != seq or entry.get('哈希') != row['放行哈希'] or entry.get('文件') != row['放行文件']
                or not draft.is_file() or digest(draft.read_bytes()) != row['放行哈希']):
            problems.append(f'第3天·第{seq}条放行与用户确认免核清单对不上')
    return ({(3, row['放行流水']) for row in rows} if not problems else set()), problems


def save_problems(root, expected, release_count, *, deferred=(), readback_required=None, new_gpt_releases=(), verified=None, additional_reports=(), tracked=(), outstanding=None, identities=None):
    """readback_required(day, seq) 为假时，该条放行的发出端没有平台读回接口，不要求平台核对；
    已导入的读回照常逐条核对。"""
    latest = {}
    tracked = set(tracked)
    received_images = {}
    for path in (*root.glob('第*天/*.json'), *additional_reports):
        try:
            report, timestamp, _ = read_report(path)
            day, first, last, source = scope(report)
            # 同一真实消息可分次取得多张图。只复用已按该条放行核准的附件位点。
            for seq, msg in enumerate(report['消息'][:last-first+1], first):
                if (day, seq) not in tracked or range_problems(report):
                    continue
                conflicts, _ = message_problems(day, seq, msg, expected, archive_check=True)
                if not conflicts:
                    for pos, part in enumerate(msg['图文']):
                        if part['类型'] == '图' and part['哈希'] is not None:
                            received_images[(day, seq, msg['消息ID'], pos)] = part['哈希']
            scope_id = (day, first, last, source)
            if scope_id not in latest or timestamp > latest[scope_id][0]:
                latest[scope_id] = (timestamp, report)
        except (KeyError, TypeError, ValueError, OSError) as exc:
            return [f'实发核对记录无法验证：{path.name}（{exc}）']

    attested, problems = user_attested(root, expected)
    numbers_by_id = {}
    ids_by_number = {}
    checked_days = set()
    try:
        # 同一编号、同一平台消息允许在重叠范围中更正，按最新观测核内容。
        for timestamp, report in sorted(latest.values(), key=lambda entry: entry[0]):
            day, first, last, _ = scope(report)
            checked_days.add(day)
            problems.extend(range_problems(report))
            for seq, msg in enumerate(report['消息'][:last-first+1], first):
                number = (day, seq)
                message_id = msg['消息ID']
                if message_id in numbers_by_id and numbers_by_id[message_id] != number:
                    prior_day, prior_seq = numbers_by_id[message_id]
                    problems.append(f'同一平台消息ID重复用于第{prior_day}天·第{prior_seq}条与第{day}天·第{seq}条')
                numbers_by_id[message_id] = number
                if number in ids_by_number and ids_by_number[number]['消息ID'] != message_id:
                    problems.append(f'第{day}天·第{seq}条的重叠导出对应不同平台消息ID')
                ids_by_number[number] = msg
        # 学习进度与收件证据分别记账。只有采用此流程的真实 GPT 放行可留待核。
        for number in tracked - ids_by_number.keys():
            if outstanding is not None:
                outstanding[number] = '平台消息待核'
        for day, seq in new_gpt_releases:
            if day not in checked_days and (day, seq) not in tracked:
                problems.append(f'第{day}天·第{seq}条新增 Codex 放行缺平台实发核对')
        for day in sorted(checked_days):
            for seq in range(1, release_count(day) + 1):
                if (day, seq) not in ids_by_number and (day, seq) not in attested and (day, seq) not in tracked and (
                        readback_required is None or readback_required(day, seq)):
                    problems.append(f'第{day}天·第{seq}条正式放行缺平台实发核对')
        for (day, seq), msg in sorted(ids_by_number.items()):
            if identities is not None:
                identities[(day, seq)] = msg['消息ID']
            if (day, seq) in tracked:
                msg = deepcopy(msg)
                for pos, part in enumerate(msg['图文']):
                    if part['类型'] == '图' and part['哈希'] is None:
                        part['哈希'] = received_images.get((day, seq, msg['消息ID'], pos))
            pending = []
            issues, unknown = message_problems(day, seq, msg, expected, archive_check=True, pending=pending)
            if verified is not None and not issues and not unknown:
                verified.add((day, seq))
            problems.extend(issues)
            if unknown and (day, seq) in tracked:
                if outstanding is not None:
                    outstanding[(day, seq)] = '、'.join(f'第{key[4]}段图片字节待核' for key in pending)
                continue
            problems.extend('实发附件未证实：' + item for item, key in zip(unknown, pending)
                            if key not in deferred)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        problems.append(f'实发核对记录无法验证：{exc}')
    return problems
