"""一次生成正式审查包、学生冷读材料、空白回执和教师侧派工。不会登记学生作答或发送课条。"""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
import json
import os
import re
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory
import time
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import 发送闸门 as gate
from 合并审查包 import organize_sources, read_source
from 独审派工 import encode, publish, student_display
from 审查回执底稿 import current_packet_problems
from 主控指令 import delivery_scope, draft_scope, handoffs, source_refs, validate_handoffs


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def phone_segments(parts, footer, folder):
    folder.mkdir()
    display_parts = list(parts)
    if footer and display_parts and display_parts[-1][0] == '文字':
        display_parts[-1] = ('文字', display_parts[-1][1] + '\n\n' + footer)
    elif footer:
        display_parts.append(('文字', footer))
    segments = []
    for index, (kind, content) in enumerate(display_parts, 1):
        if kind != '文字':
            continue
        formulas = []

        def reserve(match):
            display, expression, _ = gate.math_spans(match.group())[0]
            formulas.append({'display': display, 'tex': expression})
            return f'MATHSLOT{len(formulas) - 1}END'

        text = gate.MATH_RE.sub(reserve, content)
        segments.append({'text': text, 'formulas': formulas, 'path': str(folder / f'{index}.png')})
    return segments


def check_fixed(day, selected, requirements, actor):
    directory = gate.PREP_DIR / f'第{day:02d}天'
    drafts = gate.prepared_drafts(directory)
    if not selected.issubset({path.resolve() for path, _, _ in drafts}):
        raise ValueError('固定稿必须是当前取稿入口选中的版本')
    plan = gate.preparation_plan(day)
    state = gate.preparation_simulation(plan, drafts, requirements)
    modes = {entry['事件']: entry['模式'] for entry in plan['事件']}
    errors = []
    pending = set(selected)
    for i, (path, header, body) in enumerate(drafts):
        if header.get('预写') == '是':
            state['阶段'] = '已交待核'
        last = (state.get('位置') or {}).get('事件')
        if last != header.get('事件') and modes.get(last) == '收口':
            state['事件已完成'][last] = True
        if path.resolve() in pending:
            result, *_ = gate.gate_one(path, state, package=True, simulate=True,
                                       expect_next=gate.material_next_labels(plan, drafts, i),
                                       actor=actor, review=False)
            errors.extend(f'{path.name} [{code}] {msg}' for code, msg in result.errors)
            pending.remove(path.resolve())
            if not pending:
                break
        alternate = (i + 1 < len(drafts) and gate.draft_slot(header)[2] == '首稿'
                     and gate.draft_slot(header) == gate.draft_slot(drafts[i + 1][1]))
        if not alternate:
            gate.advance(state, header, body)
            if gate.separate_summary(state, header['类型']):
                state.pop('待发小结', None)
    if errors:
        raise ValueError('\n'.join(errors))



STEP_HEADING = re.compile(r'^[ \t]*(?:#{1,6}[ \t]*)?第[一二三四五六七八九十\d]+步', re.M)
EXAM_CONTEXT = r'(?:考场|答卷)(?![^。！？；.!?;\n]*(?:不必|不要|不可|不应|不用|无需|不能|不宜|无须))'
EXAM_CHAIN = re.compile(EXAM_CONTEXT + r'[^。！？；.!?;\n]*?(?:写(?:成|作|为)?|连成|合成)[^。！？；.!?;\n]*?连等')
CHAIN_OF_STEPS = re.compile(
    EXAM_CONTEXT + r'[^。！？；.!?;\n]*?(?:把|将)(?:这些|这[两几二2]|上述|以上|前[面述])'
    r'[^。！？；.!?;\n]{0,16}?(?:步|次(?:计算|运算|乘法|变形))'
    r'[^。！？；.!?;\n]{0,16}?(?:写|连|合|成)[^。！？；.!?;\n]{0,16}?连等'
)


def check_chain_notice(header, body):
    """Q21 初筛能从明文证实是同一条连等的跨步讲解。"""
    if header.get('类型') not in ('讲解', '重讲') or not header.get('原题'):
        return
    # 原正文顺序与待发图文一致。图保留占位，图片替代字、公式和隐藏注释不作提示。
    visible = gate.plain_text(re.sub(r'<!--.*?(?:-->|\Z)', '', body, flags=re.S))
    prefix = []
    for section, _, content in gate.sections(visible):
        if section in ('段首', '题目', '思路'):
            prefix.append(content)
        if section != '步骤':
            continue
        headings = list(STEP_HEADING.finditer(content))
        # 只有后文说把前面几步写成同一条连等，才能区别于多个各自成立的任务。
        if len(headings) < 2 or not CHAIN_OF_STEPS.search(content, headings[0].end()):
            continue
        if not EXAM_CHAIN.search('\n'.join([*prefix, content[:headings[0].start()]])):
            raise ValueError('[Q21/T049] 正文已把同一条考场连等拆成多步讲。请在第一步标题前先说明考场连等写法。')


def prepare(args):
    start = time.monotonic()
    inputs = [(Path(name).resolve(), Path(terms).read_bytes(), Path(feedback).read_bytes())
              for name, terms, feedback in args.稿]
    if any(not terms.strip() or not feedback.strip() for _, terms, feedback in inputs):
        raise ValueError('已学词和原反馈必须提供实际原文')
    output = args.输出.resolve()
    if output.is_relative_to(ROOT) or output.exists():
        raise ValueError('输出须为仓库以外的新目录')
    if len({p for p, _, _ in inputs}) < len(inputs) or (not args.封存 and len(inputs) != 1):
        raise ValueError('同稿只能提供一次；当场稿按真实触发一次核一条')
    paths = [str(p.relative_to(ROOT)) for p, _, _ in inputs]
    header, _ = gate.parse_draft(inputs[0][0].read_text(encoding='utf-8'))
    day = int(header['天'])
    owner = gate.teaching_authority(allow_preparation=args.封存, day=day)
    state = gate.load_session(day) or {'天': day}
    if args.封存:
        check_fixed(day, {p for p, _, _ in inputs}, state.get('新要求', []), owner['端'])
    scopes = {}
    for path, _, _ in inputs:
        header, body = gate.parse_draft(path.read_text(encoding='utf-8'))
        try:
            check_chain_notice(header, body)
            scopes[path] = delivery_scope(gate, path, header, body, state, args.封存)
        except ValueError as error:
            raise ValueError(f'{path.name}：{error}') from error
    checked = time.monotonic()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / '送审'
        stage.mkdir()
        packet = stage / '正式审查包.txt'
        try:
            with packet.open('w', encoding='utf-8') as stream, redirect_stdout(stream):
                gate.cmd_packet(argparse.Namespace(草稿=paths, 封存=args.封存))
        except SystemExit as error:
            details = packet.read_text(encoding='utf-8').strip()
            raise ValueError('\n'.join(filter(None, (details, str(error))))) from error
        source = read_source(packet, None)
        sections = source[2]
        if [draft for draft, _ in sections] != paths:
            raise ValueError('正式包与所选草稿的顺序不同')
        official = time.monotonic()
        records = []
        task_paths = {}
        bound_images = {}
        previews = []
        reading_by_draft = {}
        if len(inputs) > 1:
            reading_folder = stage / '正式合阅'
            manifest = organize_sources([output / packet.name], [source], reading_folder)
            preamble = manifest['原包索引'][0]['顺序'][:1] if source[1] else []
            reading_by_draft = {
                entry['草稿']: [str((reading_folder / name).relative_to(stage))
                                for name in [*preamble, *entry['顺序']]]
                for entry in manifest['各稿']
            }
        for i, ((p, terms, feedback), (_, section)) in enumerate(zip(inputs, sections), 1):
            template = section[1]
            h, body = gate.parse_draft(p.read_text(encoding='utf-8'))
            parts = gate.prepare_delivery(body, state, render=False, actor=owner['端'])
            for kind, content in parts:
                if kind == '文字' and any(ch in '¼½¾⅐⅑⅒⅓⅔⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞↉' for ch in content):
                    raise ValueError(f'{p.name}：学生文字含单字斜排分数，请改为横线分式')
            delivery = gate.delivery_record(parts)
            if gate.delivery_digest(delivery) != template['图文指纹']:
                raise ValueError(f'{p.name} 图文已变，请重新出包')
            folder = stage / str(i)
            student = folder / '学生冷读'
            student.mkdir(parents=True)
            (student / '学生原话.txt').write_bytes(feedback)
            (student / '已学词.txt').write_bytes(terms)
            for (kind, content), binding in zip(parts, delivery, strict=True):
                if kind == '文字':
                    continue
                asset = gate.delivery_asset(content)
                to = student / asset.name
                data = asset.read_bytes()
                if digest(data) != binding['哈希']:
                    raise ValueError(f'准备期间图片已变：{asset.name}')
                previous = bound_images.setdefault(asset, binding['哈希'])
                if previous != binding['哈希']:
                    raise ValueError(f'不同稿引用的同一图片发生变化：{asset.name}')
                if to.exists() and to.read_bytes() != data:
                    raise ValueError(f'同名图片字节不同：{asset.name}')
                to.write_bytes(data)
            text, order, footer = student_display(gate, parts, state, h, args.封存)
            if args.验手机:
                previews.extend(phone_segments(parts, footer, folder / '排版预览'))
            (student / '待发图文.md').write_bytes(text)
            write_json(folder / '空白回执.json', template)
            record = {'稿件': str(p.relative_to(ROOT)), '草稿哈希': template['草稿哈希'],
                      '版本': template['规则版本'], '图文指纹': template['图文指纹'],
                      '冷读输入': {f.name: digest(f.read_bytes()) for f in sorted(student.iterdir())}}
            record['独审首读顺序'] = order
            record['课堂投放'] = scopes[p]
            records.append(record)
            review_ids = tuple(template['逐项'])
            cold_id = gate.COLD_READ_REQUIREMENT
            draft_name = record['稿件']
            reading_files = tuple(reading_by_draft[draft_name]) if len(inputs) > 1 else None
            review_files = [*(reading_files or (packet.name,)), f'{folder.name}/空白回执.json']
            if cold_id in review_ids:
                review_files.append('本版已过冷读原件')
            expected_inputs = {
                '主控': [draft_name, packet.name, '批次.json'],
                '作者': [draft_name, *deepcopy(source_refs(gate, h))],
                '独审': review_files,
            }
            tasks = handoffs(gate, path=p, header=h, body=body, metadata=deepcopy(record),
                             student_files=tuple(record['冷读输入']), packet_name=packet.name,
                             review_ids=review_ids, fixed=args.封存, item_folder=folder.name,
                             reading_manifest=reading_files)
            try:
                validate_handoffs(tasks, review_ids=review_ids, cold_id=cold_id, binding=record,
                                  scope=draft_scope(gate, p, h, args.封存))
                for role, allowed in expected_inputs.items():
                    if tasks[role]['可见输入'] != allowed:
                        raise ValueError(f'{role}派工的可见输入与本稿授权材料或顺序不一致')
            except ValueError as error:
                raise ValueError(f'{p.name}：{error}') from error
            if cold_id in review_ids:
                tasks['冷读']['交付JSON'] = {
                    '审查者': '本人稳定代号',
                    '审查会话': '本次真实且稳定的独立冷读会话标识',
                    '逐句': '字符串列表。按顺序写出学生此时要做什么、能否看懂，至少三条不同的具体记录',
                    '必须改': '字符串列表。没有必改才填 []',
                    '结论': '只填“过”或“不过”。过须无必改，不过须列出必改',
                    '输入SHA256': record['冷读输入'],
                }
                tasks['主控']['冷读交前核对'] = {
                    '命令': shlex.join(['python3', '-B', '工具/首次收取审查回执.py', '--冷读交前核对',
                                         '自写冷读回执.json', str(output / folder.name / student.name)]),
                    '使用': '将自写冷读回执.json 换成本人实际草卷。通过只表示格式与输入绑定可留存，不等于过冷读。',
                    '主控绑定复核': '原样留存首件。绑定副本核本稿草稿哈希、前轮冷读者及本次作者和独审身份。',
                    '可选本稿哈希校验': f"草卷已填写草稿哈希时，可加 --草稿哈希 {record['草稿哈希']}。",
                }
            # 独审后卷的输入已按正式包核过。首次派工只发布学生可见文件。
            review = tasks['独审']
            review['可见输入'] = [f'{i}/学生冷读/{name}' for name in record['独审首读顺序']]
            review['目标'] = '本人先按学生视角顺读正文和实际图片'
            review['后卷执行动作'] = review['执行动作']
            review['执行动作'] = ['逐图定位，记本人真实阅读次序、首个理解障碍（无则写无）。']
            review['交付物'] = '绑定本人稳定号、会话及本稿输入哈希的首次顺读件'
            review['权限边界'] = '只交首读命令列出的正文及实际图片。后卷须由同一审者在首读件留存后领取。'
            review['通过条件'] = '本人实读后原样留存顺读件，含实际顺序、首个障碍及本次图文与身份绑定。'
            review['退回处理'] = '保留首次原件并报告实际卡点；复审依正式流程换人。'
            if args.封存:
                tasks['主控']['作者返修合单'] = shlex.join([
                    'python3', '-B', '工具/送审准备.py', '返修', str(output), '--稿序', str(i),
                    '--首次原件', '第一份正式首次原件.json', '第二份正式首次原件.json',
                ])
            tasks['主控']['独审两阶段'] = {
                '入口': shlex.join(['python3','-B','工具/送审准备.py','独审派工','首读',str(output),'--稿序',str(i)]),
                '首读': '为每名审者分别加 --审查者稳定号 和 --审查会话，交付命令列出的材料。勿附教师身份、冷读回执、逐项或整个批次。',
                '后卷': '同一命令将首读改为后卷，补 --顺读件、--写稿身份，有冷读条目时补 --绑定冷读。留存后交本人，重试使用原件。',
                '边界': '主控保管可信正式包、核定审者真实会话并逐文件交付。程序核稿和发件，共享盘的实际读取权限由平台控制。'}
            task_folder = folder / '派工'
            task_folder.mkdir()
            draft_task_paths = {}
            for role, task in tasks.items():
                task_file = task_folder / f'{role}.json'
                write_json(task_file, task)
                draft_task_paths[role] = str(task_file.relative_to(stage))
            task_paths[record['稿件']] = draft_task_paths
        if previews:
            render = subprocess.run(['node', str(gate.GATE / '手机呈现.cjs')],
                                    input=json.dumps({'segments': previews}, ensure_ascii=False),
                                    capture_output=True, text=True, cwd=ROOT, timeout=90)
            if render.returncode:
                raise ValueError('手机排版未通过：' + render.stderr.strip())
            if any(not Path(part['path']).is_file() for part in previews):
                raise ValueError('排版预览缺少截图')
        if (gate.load_session(day) or {'天': day}) != state:
            raise ValueError('准备期间课堂状态有变化，请按新状态出包')
        for (p, _, _), rec in zip(inputs, records, strict=True):
            raw = p.read_text(encoding='utf-8')
            if digest(raw.encode()) != rec['草稿哈希']:
                raise ValueError(f'{p.name} 准备期间发生变化')
            current_header, _ = gate.parse_draft(raw)
            if gate.rules_version(state.get('新要求'), current_header['类型']) != rec['版本']:
                raise ValueError(f'{p.name} 准备期间适用规则有变化')
        if any(digest(p.read_bytes()) != expected for p, expected in bound_images.items()):
            raise ValueError('准备期间图文来源发生变化，请重新出包')
        report = {'独审派工版本': 2, '固定稿': args.封存, '正式包SHA256': digest(source[0]), '输入': records, '派工': task_paths,
                  '只计程序秒': {'读取与预检': round(checked-start,4), '正式出包': round(official-checked,4),
                            '整理及校验': round(time.monotonic()-official,4)}}
        if previews:
            report['手机排版'] = {'宽度': [320, 360, 390, 430], '已验正文段': len(previews),
                                '独立预览截图': [str(Path(part['path']).relative_to(stage)) for part in previews]}
        write_json(stage / '批次.json', report)
        stage.rename(output)
    return report


def repair_location(location, body, blocks, images, failed):
    """Only return anchors that can be checked against this version's delivery."""
    body = gate.norm(body)
    text = gate.norm(location)
    quoted = [gate.norm(quote).rstrip('。.,，;；') for quote in re.findall(r'[“「]([^”」]+)[”」]', location)]
    quoted = [re.split(r'…|\.{2,}', quote, 1)[0] for quote in quoted]
    if any(len(quote) < 4 or quote not in body for quote in quoted):
        return ()
    anchors = list(quoted)
    if text and text in body:
        anchors.append(text)
    for number in re.findall(r'第(\d+)处', location):
        index = int(number) - 1
        if not 0 <= index < len(blocks):
            return ()
        anchors.append(gate.norm(blocks[index][2]))
    for number in re.findall(r'图(\d+)', location):
        index = int(number) - 1
        if not 0 <= index < len(images):
            return ()
        anchors.append(images[index])
    anchors.extend(image for image in images if image in location)
    anchors.extend(gate.norm(item['位置']) for item in failed
                   if item['位置已核'] and item['编号'] in location)
    return tuple(anchors)


def repair_covers(item, anchors):
    location = gate.norm(item['位置'] or '').rstrip('。.,，;；')
    fragments = [
        gate.norm(quote).rstrip('。.,，;；')
        for value in (item['原判'].get('说明'), item['原判'].get('依据'))
        if isinstance(value, str)
        for quote in re.findall(r'[“「]([^”」]+)[”」]', value)
    ]
    return any(len(part) >= 8 and any(part in anchor or anchor in part for anchor in anchors if len(anchor) >= 8)
               for part in [location, *fragments])


def revision_batch(args):
    batch = args.批次目录.resolve()
    if batch.is_relative_to(ROOT):
        raise ValueError('请使用仓外教师送审批次')
    if not args.首次原件 or len(args.首次原件) == 1:
        return {'状态': '待齐同版两份正式首次原件'}
    if len(args.首次原件) != 2:
        raise ValueError('须提供正好两份正式首次原件')
    report = json.loads((batch / '批次.json').read_bytes())
    if not report['固定稿'] or not 1 <= args.稿序 <= len(report['输入']):
        raise ValueError('返修合单使用固定稿批次内的实际稿序')
    record = report['输入'][args.稿序 - 1]
    packet, _, sections = read_source(batch / '正式审查包.txt', report['正式包SHA256'])
    name, (_, template, *_) = sections[args.稿序 - 1]
    path = (ROOT / name).resolve()
    if not path.is_relative_to(gate.PREP_DIR) or name != record['稿件']:
        raise ValueError('批次中的原稿路径不一致')
    binding = {key: template[key] for key in ('草稿哈希', '图文指纹', '规则版本', '审查版本')}
    if any(record[key] != binding[other] for key, other in
           [('草稿哈希', '草稿哈希'), ('图文指纹', '图文指纹'), ('版本', '规则版本')]):
        raise ValueError('正式包与批次的同版登记不一致')
    raw = path.read_text(encoding='utf-8')
    if digest(raw.encode()) != binding['草稿哈希']:
        raise ValueError('原稿已变，请用本版正式包从正常入口重新出包')
    header, body = gate.parse_draft(raw)
    day = int(header['天'])
    state = gate.load_session(day) or {'天': day}
    typ = header['类型']
    actor = re.search(r'^本次负责出课端：(GPT|Claude)。', packet.decode(), re.M)
    if not actor or not gate.compatible_version(binding['规则版本'], state.get('新要求'), typ):
        raise ValueError('正式包缺少负责端或适用规则已变化')
    problems = current_packet_problems(template, gate, path, header)
    if problems:
        raise ValueError('；'.join(problems))
    actor = actor[1]
    delivery = gate.delivery_record(gate.prepare_delivery(body, state, render=False, actor=actor))
    if gate.delivery_digest(delivery) != binding['图文指纹']:
        raise ValueError('本版实际图文与正式包指纹不一致')

    payloads = [file.read_bytes() for file in args.首次原件]
    hashes = [digest(payload) for payload in payloads]
    if hashes[0] == hashes[1]:
        raise ValueError('同一原件或字节相同的副本只能收一次')
    reviews = [json.loads(payload) for payload in payloads]
    identities = []
    authors = []
    for review in reviews:
        if not isinstance(review, dict) or review.get('仅回归') or any(
                review.get(key) != value for key, value in binding.items()):
            raise ValueError('回执不属于本版正式稿或不能用作正式首件')
        if any(not isinstance(review.get(key), dict) or review[key].keys() != template[key].keys()
               for key in ('逐项', '逐处', '考核')):
            raise ValueError('正式回执的逐项、逐处或考核编号与本稿正式包不一致')
        for group, verdicts in [('逐项', ('过', '不过', '不适用')), ('逐处', ('过', '不过'))]:
            if any(not isinstance(answer, dict) or answer.get('结论') not in verdicts
                   for answer in review[group].values()):
                raise ValueError(f'正式首卷的{group}结论未填齐')
        if not isinstance(review.get('发现的问题'), list):
            raise ValueError('正式首卷缺少发现的问题清单')
        key = gate.reviewer_name_key
        identity = {key(review.get(field)) for field in ('审查者', '审查者稳定号', '审查会话')}
        author = tuple(key(review.get(field)) for field in ('写稿人', '写稿会话'))
        if '' in identity or '' in author or identity.intersection(author):
            raise ValueError('缺实际身份或写稿人与审查者重叠')
        if review.get('写稿端') != actor or review.get('审查端') != actor:
            raise ValueError('写稿、审查与正式包负责人不是同一端')
        identities.append(identity)
        authors.append(author)
    if identities[0].intersection(identities[1]) or authors[0] != authors[1]:
        raise ValueError('两份回执须来自不同审查者和独立会话，并指向同一写稿身份')
    problems = gate.cross_review_problems(reviews)
    if problems:
        raise ValueError('；'.join(problem for _, problem in problems))

    header['_body'] = body
    ctx = gate.build_ctx(state, header, package=True, actor=actor)
    ctx.update(_body=body, 本稿回执版本=binding['规则版本'])
    sections = gate.sections(body)
    points = dict(gate.checkpoints(body, header, sections, ctx))
    images = [Path(row['文件']).name for row in delivery if row['类型'] == '图']
    blocks = gate.readthrough_blocks(body, state)
    fixes = []
    legacy = {}
    pending = []
    proof = []
    originals = []
    disputes = []
    rejected = []
    unassigned = []
    for review, fingerprint, path_in in sorted(zip(reviews, hashes, args.首次原件, strict=True),
                                               key=lambda row: row[1]):
        prior = {'审查者稳定号': review['审查者稳定号'], '审查会话': review['审查会话'], 'SHA256': fingerprint}
        originals.append(dict(prior, 文件=str(path_in.resolve())))
        errors = gate.validate_review(review, binding['草稿哈希'], body, header, sections, typ, ctx)
        if (review.get('考核引文版本') != template.get('考核引文版本')
                or review.get('考核池长度') != template['考核池长度']):
            proof.append(dict(prior, 原因='正式考核凭据与原包不一致'))
        failed = []
        covered = []
        for group in ('逐项', '逐处'):
            for number, answer in review[group].items():
                if answer.get('结论') != '不过':
                    continue
                note = answer.get('说明')
                if (number == gate.COLD_READ_REQUIREMENT or
                        '依据位置' in template[group][number]):
                    proof.append(dict(prior, 编号=number, 原判=answer))
                    if isinstance(note, str) and note.strip():
                        covered.append(note)
                    continue
                location = points.get(number) if group == '逐处' else answer.get('引用')
                row = {'编号': number, '类别': group, '位置': location, '原判': answer,
                       '位置已核': isinstance(location, str) and bool(location.strip())
                       and (location in body or location in images)}
                failed.append(row)
                rejected.append(dict(prior, **row))
        structured = []
        for problem in review['发现的问题']:
            if not isinstance(problem, dict):
                continue
            if problem.get('级别') in ('建议', '可选'):
                continue
            fields = ('位置', '影响', '最小改法', '复验标准')
            if (problem.get('级别') == '必改' and any(item['位置已核'] for item in failed)
                    and all(isinstance(problem.get(field), str) and problem[field].strip() for field in fields)):
                anchors = repair_location(problem['位置'], body, blocks, images, failed)
                if anchors:
                    row = {'位置': problem['位置'], '影响': problem['影响'],
                           '改法': problem['最小改法'], '复验': problem['复验标准']}
                    structured.append(anchors)
                    if row not in fixes:
                        fixes.append(row)
                    continue
            pending.append(dict(prior, 原判=problem))
        for item in failed:
            note = item['原判'].get('说明')
            if isinstance(note, str) and note.strip():
                covered.append(note)
            if structured:
                if not any(repair_covers(item, anchors) for anchors in structured):
                    unassigned.append(dict(prior, **item))
                continue
            if not item['位置已核'] or not isinstance(note, str) or not note.strip():
                pending.append(dict(prior, **item))
                continue
            row = legacy.setdefault(note, {'位置': [], '改法及原判': note,
                                           '复验': '在修订稿对应位置按同一审查项目复核原问题。'})
            if item['位置'] not in row['位置']:
                row['位置'].append(item['位置'])
        for problem in review['发现的问题']:
            if isinstance(problem, str) and not any(note in problem or problem in note for note in covered):
                pending.append(dict(prior, 原判=problem))
        proof.extend(dict(prior, 原因=problem) for _, problem in errors
                     if ' 审查不过：' not in problem and not problem.startswith('审查记录列有未解决的问题：'))

    for row in legacy.values():
        # 旧式判词可出现在多个检查项。只用两份原卷共有的原文位置合并。
        matches = [fix for fix in fixes if isinstance(fix['位置'], str) and any(
            len(gate.norm(location)) >= 8 and gate.norm(location).rstrip('。.,，;；')
            in gate.norm(fix['位置']) for location in row['位置'])]
        if len(matches) == 1:
            matches[0].setdefault('补充原判', []).append(row['改法及原判'])
        else:
            fixes.append(row)

    for group in ('逐项', '逐处'):
        for number in template[group]:
            conclusions = [review[group][number]['结论'] for review in reviews]
            if conclusions[0] != conclusions[1] and '不过' in conclusions:
                disputes.append({'编号': number, '结论': dict(zip(hashes, conclusions, strict=True))})
    result = {'稿件': name, '同版绑定': binding, '首次原件': originals, '回执侧待核': proof,
              '原判分歧': disputes, '正文退件清册': rejected, '未归并原判': unassigned}
    if pending or unassigned:
        return dict(result, 状态='正文必改位置或归属待核', 待核=pending, 合单草稿=fixes)
    if not fixes:
        return dict(result, 状态='回执侧待核' if proof else '两份均未列正文必改')
    output = batch / str(args.稿序) / '作者返修'
    card = {'责任人': '作者', '稿件': name, '本次绑定': binding, '必改': fixes,
            '主控交付': '核对主控输出的原判分歧，按适用规则裁定后将本单一次交作者。',
            '新版复验': '修订稿与配图按原送审准备入口重新出包，独审仍用原两阶段入口。'}
    if path.read_text(encoding='utf-8') != raw or any(
            digest(file.read_bytes()) != expected
            for file, expected in zip(args.首次原件, hashes, strict=True)):
        raise ValueError('合单期间原稿或原件已变化，请重新核对')
    publish(output, {'返修合单.json': encode(card)})
    return dict(result, 状态='已生成一份作者返修合单，主控核冲突后交付',
                作者返修合单=str(output / '返修合单.json'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, epilog='领件与合单：工具/送审准备.py 独审派工 --help 或 返修 --help')
    if sys.argv[1:2] == ['返修']:
        parser.add_argument('批次目录', type=Path, help='原仓外教师送审批次')
        parser.add_argument('--稿序', required=True, type=int)
        parser.add_argument('--首次原件', type=Path, nargs='*', help='两位原审者已留存的正式首次回执')
        args = parser.parse_args(sys.argv[2:])
        try:
            print(json.dumps(revision_batch(args), ensure_ascii=False, indent=2))
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
            parser.exit(1, f'未生成作者返修合单：{error}\n')
        sys.exit(0)
    if sys.argv[1:2] == ['独审派工']:
        import 独审派工
        独审派工.arguments(parser)
        args = parser.parse_args(sys.argv[2:])
        try:
            print(json.dumps(独审派工.dispatch(gate, args), ensure_ascii=False, indent=2))
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            parser.exit(1, f'未发布派工：{error}\n')
        sys.exit(0)
    parser.add_argument('--稿', nargs=3, action='append', required=True, metavar=('草稿','已学词','原反馈'))
    parser.add_argument('--输出', type=Path, required=True)
    parser.add_argument('--封存', action='store_true', help='走课前材料入口，固定稿未到真实课序时不猜课堂号')
    parser.add_argument('--验手机', action='store_true', help='用同一浏览器核四种宽度；排版截图供写稿人核对')
    args = parser.parse_args()
    args.稿 = [[Path(value).resolve() for value in row] for row in args.稿]
    args.输出 = args.输出.resolve()
    os.chdir(ROOT)
    try:
        result = prepare(args)
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f'未能准备送审材料：{error}\n')
    print('独审分两阶段。请按每稿主控卡的命令，以该审者稳定号和同一真实会话先领首读，再凭本人首件领后卷。')
    print('主控保管可信正式包、核定真实会话并逐文件交付。程序核稿和发件，共享盘读取权限由平台控制。')
    print(f'准备完成，共 {len(result["输入"])} 稿。人工审查与放行按正式闸门办理。')
