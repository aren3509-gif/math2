"""一次生成正式审查包、学生冷读材料、空白回执和教师侧派工。不会登记学生作答或发送课条。"""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
import json
import os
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
from 独审派工 import student_display
from 主控指令 import draft_scope, handoffs, source_refs, validate_handoffs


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
            review['执行动作'] = ['逐图定位，记本人真实阅读次序、首个理解障碍（无则写无）。']
            review['交付物'] = '绑定本人稳定号、会话及本稿输入哈希的首次顺读件'
            review['权限边界'] = '只交首读命令列出的正文及实际图片。后卷须由同一审者在首读件留存后领取。'
            review['通过条件'] = '本人实读后原样留存顺读件，含实际顺序、首个障碍及本次图文与身份绑定。'
            review['退回处理'] = '保留首次原件并报告实际卡点；复审依正式流程换人。'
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
        report = {'独审派工版本': 1, '固定稿': args.封存, '正式包SHA256': digest(source[0]), '输入': records, '派工': task_paths,
                  '只计程序秒': {'读取与预检': round(checked-start,4), '正式出包': round(official-checked,4),
                            '整理及校验': round(time.monotonic()-official,4)}}
        if previews:
            report['手机排版'] = {'宽度': [320, 360, 390, 430], '已验正文段': len(previews),
                                '独立预览截图': [str(Path(part['path']).relative_to(stage)) for part in previews]}
        write_json(stage / '批次.json', report)
        stage.rename(output)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, epilog='两阶段领件：工具/送审准备.py 独审派工 --help')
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
