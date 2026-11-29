"""从闸门生成的单稿审查包提取空白回执。用法：审查回执底稿.py 审查包文件 > 临时底稿.json。"""
import argparse
from collections import Counter
import hashlib
import json
import re
import sys
from pathlib import Path


def make_template(packet):
    starts = re.findall(r'^## 草稿 (.+)$', packet, re.M)
    if len(starts) != 1:
        raise ValueError('请提供一份草稿的完整审查包')
    draft = Path(__file__).resolve().parents[1] / starts[0]
    content = packet.split('## 草稿 ' + starts[0] + '\n', 1)[1]
    digest = hashlib.sha256(draft.read_text(encoding='utf-8').encode('utf-8')).hexdigest()
    if not content.startswith('草稿哈希：' + digest + '\n'):
        raise ValueError('草稿已变化，请重新取审查包')
    version = re.search(r'^审查版本：(\d+)；规则版本：(\w+)$', content, re.M)
    delivery = re.search(r'^图文指纹：([0-9a-f]{64})$', content, re.M)
    items, points = content.split('\n逐项（每项都要答）：\n', 1)[1].split('\n逐处（每处都要核）：\n', 1)
    points, exam = ('\n' + points).split('\n考核（考核池长度 ', 1)
    def fields(section, names, *, allow_empty=False):
        if allow_empty and not section.strip():
            return {}
        matches = list(re.finditer(r'^- ([^：\n]+)：', section, re.M))
        if not matches or len({m[1] for m in matches}) != len(matches):
            raise ValueError('缺少检查点或编号重复，请核对完整审查包')
        result = {}
        for i, match in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(section)
            block = section[match.end():end]
            keys = list(names)
            if '\n    核对实际材料；回答另写“依据位置”' in block:
                keys += ['依据位置', '说明']
            if '\n    按手机宽度打开实图' in block:
                keys += ['图中起点', '图中动作', '图中结果']
            if '\n    只读到此句。判过写“原句”' in block:
                keys += ['原句', '读者复述']
            if '\n    另填“含义依据”' in block:
                keys.append('含义依据')
            result[match[1]] = dict.fromkeys(keys, '')
        return result
    if not version or not delivery:
        raise ValueError('审查版本或图文指纹缺失')
    exams = re.findall(r'^- (K\d+)：\n<<<\n.*?\n>>>', exam, re.M | re.S)
    if exams != ['K1', 'K2']:
        raise ValueError('两段考核不完整')
    return {'审查版本': int(version[1]), '规则版本': version[2], '草稿哈希': digest,
            '图文指纹': delivery[1], **dict.fromkeys(
                ('写稿人', '写稿端', '写稿会话', '审查者', '审查者稳定号', '审查端', '审查会话'), ''),
            '逐项': fields(items, ['结论', '引用']), '逐处': fields(points, ['结论', '依据'], allow_empty=True),
            **({'考核引文版本': 2} if '考核引文版本填2' in exam.splitlines()[0] else {}),
            '考核池长度': int(exam.split('，', 1)[0]), '考核': {key: {'结论': '', '说明': ''} for key in exams},
            '发现的问题': []}


HANDOFF_PREFIX = '备课交接·'


def handoff_number_problem(items, expected, origin, day):
    actual = [key for key in items if key.startswith(HANDOFF_PREFIX)]
    if actual != [expected]:
        found = '、'.join(actual) if actual else '缺失'
        return f'第{day}天{origin}的备课交接编号为{found}，应为 {expected}。请用当前交接依据重新出包。'
    return ''


def current_packet_problems(template, gate, draft, header, review=None):
    problems = []
    if template.get('考核引文版本') != 2:
        problems.append('本次新提交须用当前审查包，并照包填写考核引文版本')
    if template['考核池长度'] != len(gate.frozen_pool()):
        problems.append('本次新提交须用当前考核池的正式审查包')
    path = draft.resolve()
    if not path.is_relative_to(gate.PREP_DIR):
        return problems
    day = int(header['天'])
    if not path.is_relative_to(gate.PREP_DIR / f'第{day:02d}天'):
        problems.append('固定稿课次与备课目录不一致，请重新出包')
    elif day >= 3:
        expected = HANDOFF_PREFIX + gate.preparation_handoff(day)[0][:16]
        packet_issue = handoff_number_problem(template['逐项'], expected, '审查包', day)
        if packet_issue:
            problems.append(packet_issue)
        elif review is not None:
            review_issue = handoff_number_problem(review['逐项'], expected, '自写回执', day)
            if review_issue:
                problems.append(review_issue)
    return problems


def check_citations(packet, template, review, *, submission=False):
    """核对自写回执的引用和依据，仅报告位置，不修改回执或判考核。"""
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    import 发送闸门 as gate

    if not isinstance(review, dict) or not all(isinstance(review.get(k), dict) for k in ('逐项', '逐处')):
        raise ValueError('回执须含逐项和逐处对象')
    for key in ('草稿哈希', '图文指纹', '规则版本'):
        if review.get(key) != template[key]:
            raise ValueError(f'回执与审查包的{key}不一致')
    draft = root / re.search(r'^## 草稿 (.+)$', packet, re.M)[1]
    header, body = gate.parse_draft(draft.read_text(encoding='utf-8'))
    ctx = {'terms': gate.terms(), 'rules': gate.rules(), 'state': gate.load_session(int(header['天'])) or {}}
    points = dict(gate.checkpoints(body, header, gate.sections(body), ctx))
    problems = []
    if submission:
        problems = current_packet_problems(template, gate, draft, header, review)
        if problems:
            return problems
        if review.get('考核引文版本') != template.get('考核引文版本'):
            problems.append('回执的考核引文版本须与正式审查包一致')
        size = template['考核池长度']
        if type(review.get('考核池长度')) is not int or review['考核池长度'] != size:
            problems.append('本次新提交须用当前考核池长度，并与正式审查包一致')
        author = review.get('写稿会话')
        reader = review.get('审查会话')
        for field in ('写稿人', '审查者', '审查者稳定号', '审查会话', '写稿会话'):
            if not isinstance(review.get(field), str) or not review[field].strip():
                problems.append(f'{field}缺少真实身份')
        if author and reader and gate.norm(author) == gate.norm(reader):
            problems.append('写稿会话和审查会话须独立')
        if not re.search(r'子代理|独立会话|另一端|独立审查', str(review.get('审查者', ''))):
            problems.append('审查者字段须写明本次实际独立方式')
        if review.get('写稿端') not in ('GPT', 'Claude') or review.get('审查端') != review.get('写稿端'):
            problems.append('写稿端与审查端须填写同一负责端')
        live = dict(ctx, _body=body, package=draft.is_relative_to(gate.PREP_DIR))
        items = gate.review_items(header['类型'], gate.sections(body), live)
        for item in items:
            key = item['编号']
            if key not in template['逐项']:
                continue
            answer = review['逐项'].get(key, {})
            if not isinstance(answer, dict):
                raise ValueError(f'{key} 的回执须为对象')
            verdict = answer.get('结论')
            if verdict not in ('过', '不过', '不适用'):
                problems.append(f'{key}缺少独立结论')
            elif verdict == '过' and item.get('推导'):
                issue = gate.reasoning_problem(answer, gate.readthrough_blocks(body, ctx['state']))
                if issue:
                    problems.append(f'{key}：{issue}')
            elif verdict == '过' and not item.get('顺读') and (item.get('需引用') or key == 'Q32'):
                quote = answer.get('引用', '')
                if not isinstance(quote, str):
                    raise ValueError(f'{key} 的引用须为文字')
                if key == 'Q32':
                    letters = re.sub(r'[\W_]', '', quote)
                    short = min(8, len(re.sub(r'[\W_]', '', body)))
                    matches = bool(letters) and len(letters) >= short and quote.strip() in body
                else:
                    letters = gate.norm(re.sub(r'[【】#]', '', quote))
                    matches = (len(letters) >= 8 and not re.fullmatch(r'\s*[【#].*', quote.strip())
                               and gate.norm(quote) in gate.norm(body))
                if not matches:
                    problems.append(f'{key}须引用本稿原始正文中可定位的文字')
            elif verdict == '不适用':
                if not item.get('可不适用'):
                    problems.append(f'{key}是该稿的必答项')
                elif len(gate.norm(answer.get('说明', ''))) < 8:
                    problems.append(f'{key}须具体说明本稿为何不适用')
    for key, fields in template['逐项'].items():
        answer = review.get('逐项', {}).get(key, {})
        if not isinstance(answer, dict):
            raise ValueError(f'{key} 的回执须为对象')
        if key in gate.READTHROUGH_IDS and answer.get('结论') == '过':
            issue = gate.readthrough_problem(answer, gate.readthrough_blocks(body, ctx['state']))
            if issue:
                problems.append(f'{key}：{issue}')
        if '依据位置' in fields and answer.get('结论') in ('过', '不适用'):
            issue = gate.process_evidence(answer)
            if issue:
                problems.append(f'{key}：{issue}')
    own_points = Counter()
    for key, fields in template['逐处'].items():
        answer = review.get('逐处', {}).get(key, {})
        if not isinstance(answer, dict):
            raise ValueError(f'{key} 的回执须为对象')
        if answer.get('结论') != '过':
            continue
        if key not in points:
            raise ValueError(f'当前稿件或检查项已变动：{key}')
        content = points[key]
        why = answer.get('依据', '')
        if not isinstance(why, str):
            raise ValueError(f'{key} 的依据须为文字')
        issue = gate.evidence_problem(key, why, body)
        if not issue and not key.startswith('术语-'):
            issue = gate.anchor_problem(content, why)
        if not issue and '图中起点' in fields:
            issue = gate.picture_evidence_problem(answer)
        if not issue and '原句' in fields:
            issue = gate.wording_evidence_problem(answer, content)
        if not issue and '含义依据' in fields:
            issue = gate.meaning_basis_problem(answer, content, body)
        if not issue and submission:
            # 与正式闸S25的逐处检验一致。仅核公开正文和自写依据。
            own = gate.norm(re.sub(r'[“「][^”」]*[”」]', '', why))
            for quote in (gate.norm(content), gate.norm(content)[:40], gate.norm(key)):
                own = own.replace(quote, '')
            own = re.sub(r'[0-9０-９]+', '', own)
            if own and not key.startswith('术语-'):
                own_points[own] += 1
            if len(own) < 6:
                issue = '除所引原文外，请写本处的条件、出处或复算'
        if issue:
            problems.append(f'{key}：{issue}')
    if submission:
        if any(count > 2 for count in own_points.values()):
            problems.append('至少三处套用同一句依据，请逐处核对原文并写出各自的条件、出处或复算')
        quotes = [gate.norm(a['引用']) for a in review['逐项'].values()
                  if isinstance(a, dict) and a.get('结论') == '过' and isinstance(a.get('引用'), str) and a['引用']]
        if len(quotes) >= 3 and max(Counter(quotes).values()) * 2 > len(quotes):
            problems.append('过半逐项使用同一处引用，请核对每一项各自由哪段原文支持')
    return problems


def check_process_citations(packet, review):
    """按已发流程包核对自写回执的公开依据，保留独立审查者的原判。"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import 发送闸门 as gate

    plan, _ = json.JSONDecoder().raw_decode(packet.lstrip())
    if not isinstance(plan, dict) or not isinstance(review, dict) or not isinstance(plan.get('逐项'), list):
        raise ValueError('请提供正式流程审查包和自写回执')
    if not str(plan.get('审查材料', '')).startswith('流程/'):
        raise ValueError('输入材料不是流程审查包')
    for key in ('审查材料', '任务摘要'):
        if not plan.get(key) or review.get(key) != plan[key]:
            raise ValueError(f'流程包与回执的{key}不一致')
    answers = review.get('逐项')
    if not isinstance(answers, dict) or set(answers) != {q['编号'] for q in plan['逐项']}:
        return ['回执逐项编号与流程包不一致']
    problems = []
    for question in plan['逐项']:
        key = question['编号']
        answer = answers[key]
        if not isinstance(answer, dict) or answer.get('结论') not in ('过', '不过', '不适用'):
            problems.append(f'{key} 缺少独立结论')
            continue
        issue = gate.process_evidence(answer)
        if not issue and question.get('时机') == '原件落实' and answer['结论'] != '不过':
            issue = gate.requirement_source_evidence(answer)
        if issue:
            problems.append(f'{key}：{issue}')
    return problems


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('审查包', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--新审底稿', action='store_true', help='派新审前核对当前考核材料，并输出空白回执')
    mode.add_argument('--流程交前核对', type=Path, metavar='自写流程回执', help='只读核对流程包身份、逐项编号及所引文件行号')
    mode.add_argument('--交前核对', type=Path, metavar='自写回执', help='检查身份、逐项填写与引用。只读，不读取自写考核答案、不判整稿')
    mode.add_argument('--核引用', type=Path, metavar='自写回执', help='只读核对原文定位、出处及逐处依据格式；不判考核或整稿')
    args = parser.parse_args()
    try:
        packet = args.审查包.read_text(encoding='utf-8')
        if args.流程交前核对:
            review = json.loads(args.流程交前核对.read_bytes())
            problems = check_process_citations(packet, review)
            if problems:
                parser.exit(1, '\n'.join(problems) + '\n')
            parser.exit(0, '流程包与所引依据核对通过。\n')
        template = make_template(packet)
        if args.新审底稿:
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
            import 发送闸门 as gate
            draft = gate.ROOT / re.search(r'^## 草稿 (.+)$', packet, re.M)[1]
            header, _ = gate.parse_draft(draft.read_text(encoding='utf-8'))
            problems = current_packet_problems(template, gate, draft, header)
            if problems:
                parser.exit(1, '\n'.join(problems) + '\n')
        if args.核引用 or args.交前核对:
            source = args.核引用 or args.交前核对
            review = json.loads(source.read_text(encoding='utf-8'))
            problems = check_citations(packet, template, review, submission=bool(args.交前核对))
            if problems:
                parser.exit(1, '\n'.join(problems) + '\n')
            print('所选填报检查通过。正式结论以首份提交及正常闸门为准。')
        else:
            print(json.dumps(template, ensure_ascii=False, indent=2))
    except (OSError, ValueError, IndexError) as error:
        parser.exit(1, f'无法处理审查材料：{error}\n')
