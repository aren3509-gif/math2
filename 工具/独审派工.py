"""按稿、按独立会话交付顺读与后卷。批次目录由主控保管。"""
import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
import uuid

from 合并审查包 import read_source
from 审查回执底稿 import current_packet_problems
from 首次收取审查回执 import check_cold, submit
from 主控指令 import FORMAL_REVIEW_ACTION, delivery_scope


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def arguments(parser):
    parser.add_argument('阶段', choices=['首读', '后卷'])
    parser.add_argument('批次目录', type=Path)
    parser.add_argument('--稿序', required=True, type=int)
    parser.add_argument('--审查者稳定号', required=True)
    parser.add_argument('--审查会话', required=True)
    parser.add_argument('--顺读件', type=Path)
    parser.add_argument('--写稿身份', type=Path)
    parser.add_argument('--绑定冷读', type=Path)


def publish(folder, files):
    """一次展示完整的交付目录；重试只能认领相同内容。"""
    if not folder.exists():
        with TemporaryDirectory(dir=folder.parent) as tmp:
            stage = Path(tmp) / '交付'
            stage.mkdir()
            for name, data in files.items():
                (stage / name).write_bytes(data)
            try:
                stage.rename(folder)
            except OSError:
                if not folder.is_dir():
                    raise
    if folder.is_symlink() or set(files) != {p.name for p in folder.iterdir()} or any(
            not (folder / name).is_file() or (folder / name).is_symlink() or
            (folder / name).read_bytes() != data for name, data in files.items()):
        raise ValueError('已发布内容改变或含额外文件，拒绝复用')


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def reserve_reviewer(gate, folder, home, identity):
    """同一稿同一稳定号只允许一个会话，原会话可重试。"""
    if (home / '首读登记.json').is_file():
        return  # 既有登记仍由原绑定核验。
    stable = gate.reviewer_name_key(identity['审查者稳定号'])
    for path in home.parent.glob('*/首读登记.json'):
        if path.parent != home and gate.reviewer_name_key(load(path).get('审查者稳定号')) == stable:
            raise ValueError('本稿该审查者稳定号已有另一首读会话')
    directory = folder / '独审稳定号'
    directory.mkdir(exist_ok=True)
    lock = directory / (sha(stable.encode()) + '.json')
    with TemporaryDirectory(dir=directory) as tmp:
        source = Path(tmp) / '登记.json'
        source.write_bytes(encode({'审查会话': identity['审查会话']}))
        try:
            submit(source, lock)
        except ValueError:
            if not lock.is_file() or lock.read_bytes() != source.read_bytes():
                raise ValueError('本稿该审查者稳定号已有另一首读会话') from None


def student_display(gate, parts, state, header, fixed):
    names = ['待发图文.md']
    lines = []
    for kind, content in parts:
        if kind == '文字':
            lines.append(content)
        else:
            name = gate.delivery_asset(content).name
            names.append(name)
            lines.append('![课堂配图](' + name + ')')
    footer = ''
    if not fixed:
        entries = gate.session_releases(state)
        projection = {'天': int(header['天']), '放行': [{'序号': len(entries) + 1,
                                      '课堂条号': gate.next_classroom_number(entries, header)}]}
        footer = gate.marker(projection)
        lines.append(footer)
    return ('\n\n'.join(lines) + '\n').encode(), names, footer


def extra_review_fields(data):
    """兼容历版冷读的自身记录；检查附加字段中夹带的另一稿或正式卷。"""
    if isinstance(data, list):
        return {field for item in data for field in extra_review_fields(item)}
    if not isinstance(data, dict):
        return set()
    denied = {key for key in data if key in ('逐项', '逐处', '考核', '考核池长度', '发现的问题')
              or re.search(r'他稿|他审|别稿|其他稿|其他审|另一稿|另一审|往轮判词|历次判词|以前.*判词|正式回执|独审回执|上轮判词', key)}
    return denied | {field for key, value in data.items() if key != '输入SHA256'
                     for field in extra_review_fields(value)}


def dispatch(gate, a):
    batch = a.批次目录.resolve()
    if batch.is_relative_to(gate.ROOT):
        raise ValueError('请使用仓外教师送审批次')
    report = load(batch / '批次.json')
    if not 1 <= a.稿序 <= len(report['输入']):
        raise ValueError('批次没有此稿序')
    record = report['输入'][a.稿序 - 1]
    folder = batch / str(a.稿序)
    binding = {key: record[key] for key in ('稿件', '草稿哈希', '版本', '图文指纹')}
    identity = {'审查者稳定号': a.审查者稳定号.strip(), '审查会话': a.审查会话.strip()}
    if any(not gate.reviewer_name_key(value) for value in identity.values()):
        raise ValueError('请填写本人实际稳定号和会话')
    # 使用会话派发一次身份。同会话换稳定号会被登记内容的字节核验拦住。
    session = sha(gate.reviewer_name_key(identity['审查会话']).encode())
    home = folder / '独审收件' / session
    student = folder / '学生冷读'
    packet, preamble, sections = read_source(batch / '正式审查包.txt', report['正式包SHA256'])
    name, section = sections[a.稿序 - 1]
    template = section[1]
    if name != record['稿件'] or any(template[k] != binding[j] for k,j in (
            ('草稿哈希','草稿哈希'),('规则版本','版本'),('图文指纹','图文指纹'))):
        raise ValueError('正式包与本稿登记不符')
    draft = (gate.ROOT / name).read_text(encoding='utf-8')
    if sha(draft.encode()) != binding['草稿哈希']:
        raise ValueError('原稿已变，请重新出包')
    header, body = gate.parse_draft(draft)
    problems = current_packet_problems(template, gate, gate.ROOT / name, header)
    if problems:
        raise ValueError('；'.join(problems))
    day = int(header['天'])
    state = gate.load_session(day) or {'天': day}
    if gate.rules_version(state.get('新要求'), header['类型']) != binding['版本']:
        raise ValueError('本稿审查规则已变，请重新出包')
    scope = record.get('课堂投放')
    if report.get('独审派工版本', 1) >= 2 and not scope:
        raise ValueError('当前批次缺少课堂投放路径，请通过 工具/送审准备.py 重新出包')
    if scope is not None and scope != delivery_scope(gate, gate.ROOT / name, header, body, state, report['固定稿']):
        raise ValueError('批次的课堂投放路径与当前稿件不一致，请重新出包')
    actor = re.search(r'^本次负责出课端：(GPT|Claude)。', packet.decode(), re.M)
    if not actor:
        raise ValueError('正式包缺少负责端')
    parts = gate.prepare_delivery(body, state, render=False, actor=actor[1])
    delivery = gate.delivery_record(parts)
    if gate.delivery_digest(delivery) != binding['图文指纹']:
        raise ValueError('原稿生成的图文与正式包指纹不同')
    text, names, _ = student_display(gate, parts, state, header, report['固定稿'])
    visible = {}
    for item in delivery:
        if item['类型'] != '图':
            continue
        filename = Path(item['文件']).name
        image = student / filename
        data = image.read_bytes()
        if image.is_symlink() or sha(data) != item['哈希']:
            raise ValueError(f'学生实图与本稿正式图文不符：{filename}')
        visible[filename] = data
    path = student / names[0]
    data = path.read_bytes()
    if path.is_symlink() or data != text:
        raise ValueError('学生正文与本稿正式图文不符')
    visible[names[0]] = data
    if '独审首读顺序' not in record and '独审派工版本' in report:
        raise ValueError('当前批次缺少独审首读顺序，请通过 工具/送审准备.py 重新出包')
    if names != record.get('独审首读顺序', names) or any(sha(v) != record['冷读输入'].get(k)
                                          for k, v in visible.items()):
        raise ValueError('批次的首读清单与本稿正式图文不符')
    inputs = {k: sha(v) for k, v in visible.items()}
    expected = {**binding, **identity, '输入SHA256': inputs}
    ticket_path = home / '首读登记.json'
    if a.阶段 == '首读':
        if a.顺读件 or a.写稿身份 or a.绑定冷读:
            raise ValueError('首读阶段不接受教师材料或后卷')
        reserve_reviewer(gate, folder, home, identity)
        home.mkdir(parents=True, exist_ok=True)
        if not ticket_path.exists():
            with TemporaryDirectory(dir=home) as tmp:
                source = Path(tmp) / '登记.json'
                source.write_bytes(encode({**expected, '派工号': uuid.uuid4().hex}))
                try:
                    submit(source, ticket_path)
                except ValueError:
                    if not ticket_path.is_file():
                        raise
    ticket = load(ticket_path)
    if not ticket.get('派工号') or {k: ticket.get(k) for k in expected} != expected:
        raise ValueError('首次登记与本稿、可见文件或审者身份不一致')
    if a.阶段 == '首读':
        publish(home / '首读材料', visible)
        return {'交付目录': str(home / '首读材料'), '仅交付': names, '本人顺读件绑定': ticket,
                '指令': '只交正文和各图。请本人将上述绑定字段逐项放在回执顶层，另写实际顺序（非空文字或逐步文字列表）及首个障碍（文字，无则填无）。'}
    if not a.顺读件 or not a.写稿身份:
        raise ValueError('后卷须提交本人顺读件及本稿写稿身份')
    first_folder = home / '首读材料'
    if not first_folder.is_dir():
        raise ValueError('首读材料未成功发布')
    publish(first_folder, visible)
    # 固定本次读取的字节，校验和独占留存针对同一原件。
    first = a.顺读件.read_bytes()
    reading = json.loads(first)
    if not isinstance(reading, dict) or any(reading.get(k) != v for k, v in ticket.items()):
        raise ValueError('本人首读件与登记不符：错稿错人或输入已变')
    order = reading.get('实际顺序')
    steps = order if isinstance(order, list) else [order]
    if not steps or not all(isinstance(step, str) and step.strip() for step in steps):
        raise ValueError('实际顺序须为非空文字或逐步文字列表')
    obstacle = reading.get('首个障碍')
    if not isinstance(obstacle, str) or not obstacle.strip():
        raise ValueError('首个障碍须写明具体文字，无则填“无”')
    with TemporaryDirectory(dir=home) as tmp:
        source = Path(tmp) / '首读件.json'
        source.write_bytes(first)
        submit(source, home / '本人首次顺读件.json')
    blank = (folder / '空白回执.json').read_bytes()
    if json.loads(blank) != template:
        raise ValueError('空白回执与本稿不符')
    author_bytes = a.写稿身份.read_bytes()
    author = json.loads(author_bytes)
    allowed = {'写稿人', '写稿会话', '草稿哈希', '图文指纹', '写稿端'}
    if not isinstance(author, dict):
        raise ValueError('写稿身份须为 JSON 对象')
    extra = author.keys() - allowed
    if extra:
        raise ValueError('写稿身份含未授权字段：' + '、'.join(sorted(extra)))
    if '写稿端' in author and author['写稿端'] != actor[1]:
        raise ValueError('写稿端与正式包不一致')
    people = [author.get('写稿人'), author.get('写稿会话')]
    if any(not isinstance(n,str) or not gate.reviewer_name_key(n) for n in people) or any(
            author.get(k) != binding[k] for k in ('草稿哈希','图文指纹')) or (
            {gate.reviewer_name_key(n) for n in people} & {gate.reviewer_name_key(n) for n in identity.values()}):
        raise ValueError('写稿身份未绑定本稿或与审者相同')
    files = {'正式审查包.txt': preamble.encode() + section[0], '空白回执.json': blank,
             '写稿身份.json': author_bytes}
    if scope is not None:
        files['课堂投放.json'] = encode(scope)
    if gate.COLD_READ_REQUIREMENT in template['逐项']:
        if not a.绑定冷读:
            raise ValueError('本稿后卷缺绑定冷读')
        with TemporaryDirectory(dir=home) as tmp:
            c = Path(tmp) / '绑定冷读.json'
            data = a.绑定冷读.read_bytes()
            c.write_bytes(data)
            cold = json.loads(data)
            forbidden = extra_review_fields(cold)
            if forbidden:
                raise ValueError('绑定冷读含其他审稿材料字段：' + '、'.join(sorted(forbidden)))
            check_cold(c, student, binding['草稿哈希'])
            errors = gate.cold_read_problems(cold, binding['草稿哈希'], people[1], identity['审查会话'],
                                             [people[0], identity['审查者稳定号']])
            if cold.get('输入SHA256') != record['冷读输入']:
                raise ValueError('冷读原件的输入与冻结批次不一致')
            if errors or cold.get('图文指纹') != binding['图文指纹']:
                raise ValueError('冷读未过、错稿或身份重合')
            files['绑定冷读.json'] = data
    elif a.绑定冷读:
        raise ValueError('本稿无冷读条目，不交额外判词')
    publish(home / '后卷', files)
    return {'交付目录': str(home / '后卷'), **identity, '稿件': name, '仅交付': list(files),
            '指令': '仅交同一审者。本人首读原件已封存。仅交付清单中的本版绑定冷读可用于核验冷读条目，严禁查阅他人的正式回执或前轮判词。本稿正式包指定的规则原件、备课母本、稿及首读原图按本稿范围另供查阅。' + FORMAL_REVIEW_ACTION}
