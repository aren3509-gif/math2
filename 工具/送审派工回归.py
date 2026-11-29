"""持第3天正常备课权运行 python3 -B 工具/送审派工回归.py。"""
from argparse import ArgumentParser, Namespace
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from unittest.mock import patch

import 送审准备 as preparation
from 第3天续课路径回归 import snapshot_json
from 主控指令 import show as show_instruction


ROOT = Path(__file__).resolve().parents[1]
FIXED = ROOT / '发送闸门/备课/第03天'
EVIDENCE = (ROOT / '系统原件/方案/系统维护/整理记录'
            / '20261129-课堂送审准备与相邻段自验/第17条送审依据')
PAIR = [FIXED / '修订/12-D03-concept-03-6-讲解.md',
        FIXED / '修订/13-D03-concept-03-7-讲解.md']
QUESTION = FIXED / '16-D03-question-01-1-净题.md'
CASE_FAILURES = (
    ('混入同批第二稿', '独审', 1),
    ('错用第二稿空卷', '独审', 1),
    ('缺本稿空卷', '独审', 1),
    ('缺本稿第一分件', '独审', 1),
    ('分件顺序颠倒', '独审', 1),
    ('缺本版冷读原件', '独审', 1),
    ('第二稿错用第一稿空卷', '独审', 2),
    ('单稿改为无界路径', '独审', 1),
    ('主控混入额外材料', '主控', 1),
    ('作者混入额外材料', '作者', 1),
)


def options(output, drafts):
    return Namespace(输出=output, 稿=[(path, EVIDENCE / '已学词.txt', EVIDENCE / '学生原话.txt')
                                          for path in drafts], 封存=True, 验手机=False)


def inject(case, visible):
    match case:
        case '混入同批第二稿':
            visible.insert(1, '正式合阅/02/01.txt')
        case '错用第二稿空卷':
            visible[visible.index('1/空白回执.json')] = '2/空白回执.json'
        case '缺本稿空卷':
            visible.remove('1/空白回执.json')
        case '缺本稿第一分件':
            visible.pop(1)
        case '分件顺序颠倒':
            visible[1], visible[2] = visible[2], visible[1]
        case '缺本版冷读原件':
            visible.remove('本版已过冷读原件')
        case '第二稿错用第一稿空卷':
            visible[visible.index('2/空白回执.json')] = '1/空白回执.json'
        case '单稿改为无界路径':
            visible[0] = '../../正式审查包.txt'
        case '主控混入额外材料' | '作者混入额外材料':
            visible.append('/非授权资料')
        case _:
            raise AssertionError(f'未知案例：{case}')


def load(path):
    return json.loads(path.read_bytes())


def verify_cold_scope(work):
    gate = preparation.gate
    terms, feedback = EVIDENCE / '已学词.txt', EVIDENCE / '学生原话.txt'
    original_feedback = feedback.read_bytes()
    assert '重新输出第17条'.encode() in original_feedback
    fixed = FIXED / '修订/17-D03-question-01-1-讲解.md'
    candidate = gate.SESSION_DIR / '草稿/第03天/45-D03-concept-03-5-第17条待口令候选.md'
    raw = candidate.read_text()
    draft_head, delimiter, body = raw.partition('\n---\n')
    assert delimiter and '学生原话：' not in draft_head

    def verify(draft, expected, teaching_fixed):
        output = work / ('固定17号' if teaching_fixed else '课堂第17条')
        report = preparation.prepare(Namespace(输出=output, 稿=[(draft, terms, feedback)],
                                                封存=teaching_fixed, 验手机=False))
        record = report['输入'][0]
        cold = load(output / report['派工'][record['稿件']]['冷读'])
        assert cold['本稿范围'] == expected
        assert expected['课题'] in cold['目标']
        action = cold['执行动作'][0]
        assert '与本稿对应的具体卡点及同类讲解问题' in action
        assert ('按课堂原号重发第17条' in action) == (not teaching_fixed)
        assert ('备课文件序号17只定位备课文件' in action) == teaching_fixed
        students = output / '1/学生冷读'
        assert (students / feedback.name).read_bytes() == original_feedback
        assert cold['交付JSON']['输入SHA256'][feedback.name] == preparation.digest(original_feedback)
        assert sorted(cold['可见输入']) == sorted(p.name for p in students.iterdir() if p.is_file())
        assert set(cold['可见输入']) == {terms.name, feedback.name, *record['独审首读顺序']}
        draft_header, _ = gate.parse_draft(draft.read_text())
        assert {'接手答案', '核算', '学生原话'}.isdisjoint(cold['本稿范围'])
        if '接手答案' in draft_header:
            assert json.dumps(draft_header['接手答案'], ensure_ascii=False) not in json.dumps(cold, ensure_ascii=False)
        visible = (students / '待发图文.md').read_text()
        assert ('✅ 第3天·第17条' in visible) == (not teaching_fixed)

        captured = StringIO()
        with redirect_stdout(captured):
            show_instruction(gate, Namespace(稿=str(draft), 天=3, 环节='冷读', json=True))
        guidance = json.loads(captured.getvalue())['当前指令']
        assert guidance['本稿范围'] == expected
        assert guidance['目标'] == cold['目标'] and guidance['执行动作'] == ' '.join(cold['执行动作'])
        print(f'冷读范围通过 {output.name} {expected["事件"]} 第{expected["段"]}段《{expected["课题"]}》。原反馈字节和输入哈希相同。')

    verify(fixed, {'天': '3', '事件': 'D03-question-01', '段': '1', '类型': '讲解', '用途': '课前固定稿',
                   '课题': '用秩判断矩阵等价', '原题标识': ['M2-2016-Q14-WHOLE'], '备课文件序号': '17'}, True)
    state = deepcopy(snapshot_json('发送闸门/会话/第03天.json'))
    task = snapshot_json('系统原件/学习记录/系统状态.json')['currentTask']
    scope = {'事件': 'D03-concept-03', '段': 5, '原条': 17}
    state['开课记录'] = [{'原号续课': scope}]
    # 使用历史真实停点及原候选稿，只在临时稿中复现用户当时明确的原号请求。
    with TemporaryDirectory(prefix='重发范围-', dir=candidate.parent) as folder:
        draft = Path(folder) / candidate.name
        draft.write_text(draft_head + '\n学生原话：重新输出第17条' + delimiter + body)
        with patch.object(gate, 'load_session', return_value=state), \
             patch.object(gate, 'current_session', return_value=state), \
             patch.object(gate, 'system_task', return_value=task), \
             patch.object(gate, 'head_json', snapshot_json):
            verify(draft, {'天': '3', '事件': 'D03-concept-03', '段': '5', '类型': '重讲',
                           '用途': '当场课堂稿', '课题': '构造伴随并求逆', '原题标识': [], '课堂原条号': '17'}, False)

    output = work / '旧稿范围拒发' / '发布目标'
    original_handoffs = preparation.handoffs

    def reuse_old_card(gate, **kwargs):
        tasks = original_handoffs(gate, **kwargs)
        if kwargs['item_folder'] == '2':
            staged_first, = output.parent.glob('*/送审/1/派工/冷读.json')
            old_card = load(staged_first)
            tasks['冷读'].update({key: old_card[key] for key in ('本稿范围', '目标', '执行动作')})
        return tasks

    with patch.object(preparation, 'handoffs', reuse_old_card):
        try:
            preparation.prepare(options(output, [PAIR[0], fixed]))
        except ValueError as error:
            assert str(error) == f'{fixed.name}：冷读派工范围、目标或动作与当前稿件不一致'
        else:
            raise AssertionError('沿用上一稿范围的派工卡被发布')
    assert not output.exists() and not list(output.parent.iterdir())
    assert feedback.read_bytes() == original_feedback
    print('同批第二稿沿用首稿冷读范围、目标和动作，发布前被拦截；整批未发布，原反馈字节保持一致。')


def verify_positive(output, drafts):
    report = preparation.prepare(options(output, drafts))
    packet = output / '正式审查包.txt'
    assert preparation.digest(packet.read_bytes()) == report['正式包SHA256']
    draft_names = [str(path.relative_to(ROOT)) for path in drafts]
    assert list(report['派工']) == draft_names
    if len(drafts) > 1:
        manifest = load(output / '正式合阅/清单.json')
        sections = {row['草稿']: row['顺序'] for row in manifest['各稿']}
        preamble = manifest['原包索引'][0]['顺序'][0]
        assert (output / '正式合阅/02/01.txt').is_file()
        assert '02/01.txt' not in sections[draft_names[0]]
    for index, name in enumerate(draft_names, 1):
        roles = report['派工'][name]
        expected_roles = {'主控', '作者', '独审', '冷读'} if len(drafts) > 1 else {'主控', '作者', '独审'}
        assert set(roles) == expected_roles
        review = load(output / roles['独审'])['可见输入']
        expected = [f'{index}/学生冷读/{file}' for file in report['输入'][index-1]['独审首读顺序']]
        assert review == expected and all((output / file).is_file() for file in expected)
        verify_two_stage(output, index, report['输入'][index-1], '冷读' in roles)


def verify_delivery_scope(work):
    gate = preparation.gate
    net = QUESTION
    lecture = FIXED / '修订/17-D03-question-01-1-讲解.md'
    answer = FIXED / '修订/18-D03-question-01-1-核答.md'
    output = work / '首次路线'
    report = preparation.prepare(options(output, [answer, lecture]))
    data = [record['课堂投放'] for record in report['输入']]
    assert '接规范答卷' in data[0]['本稿前'] and '现行题源首稿为讲解' in data[0]['本稿前']
    assert '条件备课独审' in data[0]['本稿前'] and '当前不可向学生起用' in data[0]['本稿发送']
    assert '规范答卷、小总结、段尾' in data[0]['本稿发送']
    assert '另发' in data[1]['本稿发送'] and '放行针对原答的核答后' in data[1]['继续时机']
    for index, record in enumerate(report['输入'], 1):
        cold = load(output / report['派工'][record['稿件']]['冷读'])
        review = load(output / report['派工'][record['稿件']]['独审'])
        main = load(output / report['派工'][record['稿件']]['主控'])
        author = load(output / report['派工'][record['稿件']]['作者'])
        assert cold['课堂投放'] == review['课堂投放'] == data[index - 1]
        if record['稿件'].endswith(lecture.name):
            recap = author['旧知首用核对']
            assert {'矩阵等价', '秩'} <= {row['词'] for row in recap['本稿命中']}
            assert '遮住后文' in recap['核法']
        assert '同版两份意见' in ' '.join(main['执行动作'])
        assert '自查图前图后及重复，只改所需' in ' '.join(author['执行动作'])
        assert '原句或图格、问题、具体改法和验收' in ' '.join(review['后卷执行动作'])
        folder = output / str(index) / '学生冷读'
        visible = (folder / '待发图文.md').read_text()
        assert ('【小总结】' in visible) == (index == 1)
        assert ('【段尾】' in visible) == (index == 1)
        for name in ('已学词.txt', '学生原话.txt'):
            assert (folder / name).read_bytes() == (EVIDENCE / name).read_bytes()
    print('正常备课出包说明18号暂不可向学生起用；17号带接手讲解先等提交，小结段尾另发。')

    prepared = gate.prepared_drafts(FIXED)
    plan = gate.preparation_plan(3)
    saved = gate.load_session(3)
    requirements = saved['新要求']
    event = 'D03-question-01'
    entry = next(row for row in plan['事件'] if row['事件'] == event)
    assert '净题' in entry['固定段'][0]['首稿']
    assert not any(row.get('事件') == event and row.get('类型') == '净题' for row in gate.session_releases(saved))
    boundary = dict(gate.preparation_simulation(plan, prepared, requirements), 恢复事件=event)
    for wording in ('', '先讲一遍', '我想先独立做这道题'):
        assert gate.prepared_question_type(entry, wording) == '讲解'
        assert gate.continuation_fixed_material(boundary, wording)[1] == lecture
        print(f'当前T1题源实测，测试参数{wording!r}的正常首稿均为17号讲解。')
    try:
        gate.continuation_fixed_material(saved)
    except SystemExit as error:
        assert '待真实提交' in str(error), error
    else:
        raise AssertionError('当前真实停点仍待提交却取到了新稿')
    print('当前实际停点待真实提交，已保存历史无本题净题放行。独立净题路线暂无可验证的合法起用凭据。')

    lead = FIXED / '08-D03-concept-03-4-讲解.md'
    targeted = gate.SESSION_DIR / '草稿/第03天/15-D03-concept-03-4-补交核答.md'
    lead_header, lead_body = gate.parse_draft(lead.read_text())
    actual = gate.preparation_simulation(plan, prepared, requirements)
    prior = FIXED / '修订/04-D03-concept-03-1-讲解.md'
    gate.advance(actual, *gate.parse_draft(prior.read_text()))
    gate.advance(actual, lead_header, lead_body)
    target_header, target_body = gate.parse_draft(targeted.read_text())
    assert actual['待发小结']['段'] == 4
    scoped = preparation.delivery_scope(gate, targeted, target_header, target_body, actual, False)
    assert '接手作答' in scoped['本稿前'] and '小总结' not in scoped['本稿发送']
    assert '核答完成后等' in scoped['继续时机']
    result, *_ = gate.gate_one(targeted, actual, actor='GPT', review=False)
    assert result.ok, result.errors
    assert gate.prepare_delivery(target_body, actual, render=False, actor='GPT')
    targeted_output = work / '针对原答'
    opts = options(targeted_output, [targeted])
    opts.封存 = False
    freeze = gate.freeze_review_draft
    with (patch.object(gate, 'load_session', return_value=actual),
          patch.object(gate, 'current_session', return_value=actual),
          patch.object(gate, 'freeze_review_draft', side_effect=lambda path, raw: freeze(work / Path(path).name, raw)),
          patch.object(gate, 'system_task', return_value={})):
        targeted_batch = preparation.prepare(opts)
    assert targeted_batch['输入'][0]['课堂投放'] == scoped
    gate.advance(actual, target_header, target_body)
    assert actual['阶段'] == '段完' and actual['待发小结']['段'] == 4
    print('实际稿头与正常闸门验证接手后的定向核答：规范答卷随核答，小结持续待发。')

    reference_output = work / '教师参考'
    reference = next(path for path, _, _ in prepared if path.name.startswith('32-'))
    reference_batch = preparation.prepare(options(reference_output, [reference]))
    record = reference_batch['输入'][0]
    route = record['课堂投放']
    assert '可在备课中独审' in route['本稿前'] and '无学生投放' in route['本稿发送']
    assert route == load(reference_output / reference_batch['派工'][record['稿件']]['独审'])['课堂投放']
    verify_two_stage(reference_output, 1, record, needs_cold='冷读' in reference_batch['派工'][record['稿件']])
    reference_numbers = set()
    for path, header, body in prepared:
        route = preparation.delivery_scope(gate, path, header, body, {'新要求': requirements}, True)
        if '无学生投放' in route['本稿发送']:
            assert header.get('预写') == '是'
            reference_numbers.add(int(path.name.split('-', 1)[0]))
    assert {32, 40, 50} <= reference_numbers and 18 not in reference_numbers
    print(f'正常出包并完成32号教师参考稿的两阶段备课独审夹具；{len(prepared)}份范围扫描无误，教师参考为{sorted(reference_numbers)}。')

    rejected = work / '错选前序'
    with patch.object(gate, 'prepared_drafts', return_value=[row for row in prepared if row[0] != net]):
        try:
            preparation.prepare(options(rejected, [answer]))
        except ValueError as error:
            assert '没有正常选择器可取的独立净题前序' in str(error)
        else:
            raise AssertionError('只剩带接手讲解前序的18号仍被派工')
    assert not rejected.exists()
    print('故障注入移除18号日表登记的净题备课稿，正常派工拒绝。')


def verify_net_delivery_scope(work):
    gate = preparation.gate
    prepared = gate.prepared_drafts(FIXED)
    plan = gate.preparation_plan(3)
    state = gate.load_session(3)
    conditional_net = {16, 19, 22, 25, 42, 54, 57}
    conditional_answers = {18, 21, 24, 27, 44, 56, 59}
    net_only = 2
    numbers = lambda p: int(p.name.split('-', 1)[0])
    selected = {numbers(p): (p, h) for p, h, _ in prepared
                if numbers(p) in conditional_net | conditional_answers | {net_only, 17}}
    assert len(selected) == 16
    output = work / '七组净题与规范答卷'
    report = preparation.prepare(options(output, [p for p, _ in selected.values()]))
    entries = {entry['事件']: entry for entry in plan['事件']}
    for index, record in enumerate(report['输入'], 1):
        path = ROOT / record['稿件']
        number = numbers(path)
        h = selected[number][1]
        scope = record['课堂投放']
        cards = report['派工'][record['稿件']]
        assert {'主控', '作者', '独审'} <= cards.keys()
        assert all(load(output / card)['课堂投放'] == scope for card in cards.values()), number
        if number in conditional_net | {net_only}:
            boundary = dict(gate.preparation_simulation(plan, prepared, state['新要求']), 恢复事件=h['事件'])
            for request in ('', '先讲一遍', '请先给净题') if number in conditional_net else ('',):
                selected_path = gate.continuation_fixed_material(boundary, request)[1]
                if number in conditional_net:
                    assert gate.prepared_question_type(entries[h['事件']], request) == '讲解'
                    assert selected_path != path and '讲解' in selected_path.name
                else:
                    assert selected_path == path
            assert '只发题面和作答要求' in scope['本稿发送'] and '等学生实际提交' in scope['继续时机']
            assert '继续' not in scope['继续时机'] and '段尾' not in scope['继续时机']
            assert ('当前不可向学生起用' in scope['本稿发送']) == (number in conditional_net)
            visible = (output / str(index) / '学生冷读/待发图文.md').read_text()
            assert not any(tag in visible for tag in ('【段尾】', '【小总结】', '【规范答卷】'))
        elif number in conditional_answers:
            assert '条件备课' in scope['本稿前']
            assert '当前不可向学生起用' in scope['本稿发送'] and '规范答卷、小总结、段尾' in scope['本稿发送']
            assert '实际作答' in scope['本稿前'] and '接规范答卷' in scope['本稿前']
        else:
            assert '小总结与段尾另发' in scope['本稿发送'] and '等作答' in scope['继续时机']
    print('正常出包和角色卡核对通过：7份条件净题、7份对应预写答卷、17号讲解及02号唯一首稿净题。')


def verify_two_stage(output, index, record, needs_cold):
    def run(phase, actor, *extra, failure=None):
        cmd = [sys.executable, '-B', '工具/送审准备.py', '独审派工', phase, str(output), '--稿序', str(index),
               '--审查者稳定号', actor, '--审查会话', '测试会话-' + actor, *map(str, extra)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if failure:
            assert result.returncode != 0 and failure in result.stderr, (cmd, result.stderr)
            return
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    def save(name, obj):
        path = output / name
        path.write_text(json.dumps(obj, ensure_ascii=False))
        return path

    if index == 1 and (output / '2').is_dir():
        batch_file = output / '批次.json'
        original_report = batch_file.read_bytes()
        folder = output / '1/学生冷读'
        other = output / '2/学生冷读'
        changed = load(batch_file)
        del changed['输入'][0]['独审首读顺序']
        try:
            save('批次.json', changed)
            run('首读','甲',failure='当前批次缺少独审首读顺序')
            assert not (output/'1/独审收件').exists()
        finally:
            batch_file.write_bytes(original_report)
        print('当前批次删掉必填顺序，首读拒绝并提示原入口重新出包。')
        for kind, file, replacement in [
                ('正文', '待发图文.md', other/'待发图文.md'),
                ('实图', record['独审首读顺序'][1], next(other.glob('*.png')))]:
            original = (folder/file).read_bytes()
            altered = replacement.read_bytes()
            assert original != altered
            try:
                batch = load(batch_file)
                batch['输入'][0]['冷读输入'][file] = preparation.digest(altered)
                (folder/file).write_bytes(altered)
                save('批次.json',batch)
                run('首读','甲',failure=f'学生{kind}与本稿正式图文不符')
                assert not (output / '1/独审收件').exists()
            finally:
                (folder/file).write_bytes(original)
                batch_file.write_bytes(original_report)
            print(f'首读前联换另一稿{kind}与清单哈希，拒绝且无交付；已恢复原字节。')
    run('后卷', '甲', failure='首读登记')
    run('首读', '甲', '--绑定冷读', '教师件', failure='首读阶段')
    author = save(f'{index}-测试作者.json', {**{k:record[k] for k in ('草稿哈希','图文指纹')},
                                       '写稿人':'测试作者', '写稿会话':'作者测试会话'})
    cold_args = []
    if needs_cold:
        cold = save(f'{index}-测试冷读.json', {**{k:record[k] for k in ('草稿哈希','图文指纹')},
                    '审查者':'测试冷读人','审查会话':'单列冷读会话','输入SHA256':record['冷读输入'],
                    '逐句':['回归夹具的第一处读法','本稿第二处定位记录','本稿最后的运算判词'],
                    '前轮冷读者':[],'必须改':[],'结论':'过'})
        cold_args = ['--绑定冷读', cold]
    for reviewer in ('甲','乙'):
        opening = run('首读',reviewer)
        assert opening == run('首读',reviewer)
        folder = Path(opening['交付目录'])
        assert set(p.name for p in folder.iterdir()) == set(record['独审首读顺序'])
        ticket = opening['本人顺读件绑定']
        order = '测试夹具按正文读图并复算' if reviewer == '甲' else ['先按正文读图', '再复算']
        if index == 1 and reviewer == '乙':
            for invalid in ([], ['先读正文', ' '], {'步骤': '读图'}):
                bad = save('坏顺序.json', {**ticket, '实际顺序': invalid, '首个障碍': '无'})
                run('后卷', reviewer, '--顺读件', bad, '--写稿身份', author, *cold_args, failure='实际顺序须为')
                assert not (folder.parent/'本人首次顺读件.json').exists() and not (folder.parent/'后卷').exists()
        first = save(f'{index}-{reviewer}首读.json', {**ticket, '实际顺序': order, '首个障碍': '无'})
        args = ['--顺读件', first, '--写稿身份', author, *cold_args]
        if reviewer == '乙':
            run('后卷',reviewer,'--顺读件',output/f'{index}-甲首读.json','--写稿身份',author,*cold_args,failure='错稿错人')
        if index == 2:
            run('后卷',reviewer,'--顺读件',output/f'1-{reviewer}首读.json','--写稿身份',author,*cold_args,failure='错稿错人')
        if needs_cold:
            run('后卷',reviewer,*args[:-2],failure='缺绑定冷读')
            assert not (folder.parent/'后卷').exists()
        if reviewer == '甲':
            old_author = author.read_bytes()
            try:
                save(author.name, {**load(author), '写稿端':'Claude'})
                run('后卷',reviewer,*args,failure='写稿端与正式包不一致')
                assert not (folder.parent/'后卷').exists()
            finally:
                author.write_bytes(old_author)
            print('写稿端异于正式负责端，拒绝交付并恢复。')
            try:
                mixed = load(author)
                mixed['前一位审查者的判词'] = {'结论':'模拟其他独审意见'}
                save(author.name,mixed)
                run('后卷',reviewer,*args,failure='写稿身份含未授权字段：前一位审查者的判词')
                assert not (folder.parent/'后卷').exists()
            finally:
                author.write_bytes(old_author)
            if needs_cold:
                old_cold = cold.read_bytes()
                try:
                    mixed = load(cold)
                    mixed['复核附件'] = {'他稿判词':'不得交付的另一稿意见'}
                    save(cold.name,mixed)
                    run('后卷',reviewer,*args,failure='绑定冷读含其他审稿材料字段：他稿判词')
                    assert not (folder.parent/'后卷').exists()
                finally:
                    cold.write_bytes(old_cold)
            print('写稿身份混入先前判词被拒；适用冷读时另验嵌套他稿判词被拒。')
        full = run('后卷',reviewer,*args)
        assert '原句或图格、问题、具体改法和验收' in full['指令']
        if '课堂投放' in record:
            assert '课堂投放.json' not in opening['仅交付']
            assert load(Path(full['交付目录']) / '课堂投放.json') == record['课堂投放']
        assert (Path(full['交付目录'])/'写稿身份.json').read_bytes() == author.read_bytes()
        if needs_cold:
            assert (Path(full['交付目录'])/'绑定冷读.json').read_bytes() == cold.read_bytes()
        packet = (Path(full['交付目录'])/'正式审查包.txt').read_text()
        assert re.findall(r'^## 草稿 (.+)$',packet,re.M) == [record['稿件']]
        assert (folder.parent/'本人首次顺读件.json').read_bytes() == first.read_bytes()
        assert full == run('后卷',reviewer,*args)
        save(first.name, {**load(first), '实际顺序': '更改过的首次记录'})
        run('后卷',reviewer,*args,failure='已有不同的首次提交')
    print(f'第{index}稿两名独审分别完成两阶段；错人、提前、缺件、覆盖首件拦截和重试恢复通过。')



def verify_rejected(output, case, role, index):
    drafts = [QUESTION] if case == '单稿改为无界路径' else PAIR
    real_handoffs = preparation.handoffs

    def corrupt_one_card(gate, **kwargs):
        tasks = real_handoffs(gate, **kwargs)
        if kwargs['item_folder'] == str(index):
            if index == 2:
                # 第一稿的派工已写进批次暂存，第二稿失败后须一并清理。
                assert list(output.parent.glob('*/送审/1/派工/独审.json'))
            inject(case, tasks[role]['可见输入'])
        return tasks

    with patch.object(preparation, 'handoffs', corrupt_one_card):
        try:
            preparation.prepare(options(output, drafts))
        except ValueError as error:
            expected = f'{drafts[index - 1].name}：{role}派工的可见输入与本稿授权材料或顺序不一致'
            assert str(error) == expected, f'{case}：诊断错误：{error}'
        else:
            raise AssertionError(f'{case}：越权派工仍可发布')
    assert not output.exists() and not list(output.parent.iterdir()), f'{case}：留下发布目录或暂存半包'


def verify_handoff(work):
    gate = preparation.gate
    package = work / '正常单净题/正式审查包.txt'
    blank = work / '正常单净题/1/空白回执.json'
    raw = package.read_text()
    expected = '备课交接·' + gate.preparation_handoff(3)[0][:16]
    assert expected in load(blank)['逐项']
    wrong = '备课交接·' + ('0' if expected[-1] != '0' else '1') * 16
    wrong_packet = work / '旧交接号.txt'
    missing_packet = work / '无交接号.txt'
    wrong_packet.write_text(raw.replace(expected, wrong, 1))
    missing_packet.write_text(re.sub(r'^- ' + re.escape(expected) + r'：.*\n', '', raw, count=1, flags=re.M))

    def check(package, *mode):
        return subprocess.run([sys.executable, '-B', '工具/审查回执底稿.py', str(package), *mode],
                              text=True, capture_output=True)

    assert check(package, '--新审底稿').returncode == 0
    for invalid in (wrong_packet, missing_packet):
        assert check(invalid).returncode == 0, '历史原件仍应能读取'
        for mode in (('--新审底稿',), ('--交前核对', str(blank))):
            result = check(invalid, *mode)
            assert result.returncode == 1 and expected in result.stderr and '审查包的备课交接编号' in result.stderr
    for key in (wrong, None):
        review = load(blank)
        row = review['逐项'].pop(expected)
        if key is not None:
            review['逐项'][key] = row
        wrong_review = work / '错交接自写草卷.json'
        wrong_review.write_text(json.dumps(review, ensure_ascii=False))
        result = check(package, '--交前核对', str(wrong_review))
        assert result.returncode == 1 and expected in result.stderr and '自写回执的备课交接编号' in result.stderr
    result = check(package, '--交前核对', str(blank))
    assert result.returncode == 1 and '缺少真实身份' in result.stderr and '备课交接编号' not in result.stderr

    target = f'{gate.DAY3_DEFERRED_BASE}:交接状态.md'
    real_run = subprocess.run
    saved_hash = 'a' * 64
    with patch.object(gate, 'head_json', return_value={'history': [
            {'nextPreparationDay': 4, 'handoffSha256': saved_hash, 'at': '回归释放时间'}]}), \
            patch.object(gate.subprocess, 'run', side_effect=AssertionError('有已存哈希时无需读取文件')):
        assert gate.preparation_handoff(4)[0] == saved_hash
    with patch.object(gate, 'head_json', return_value=None), \
            patch.object(gate.subprocess, 'run', return_value=subprocess.CompletedProcess([], 128, b'', b'')):
        assert re.fullmatch(r'[0-9a-f]{64}', gate.preparation_handoff(3)[0])

    def missing_git_object(command, *args, **kwargs):
        if command == ['git', 'show', target]:
            return subprocess.CompletedProcess(command, 128, b'', b'')
        return real_run(command, *args, **kwargs)

    output = work / '缺历史' / '发布目标'
    with patch.object(gate.subprocess, 'run', missing_git_object):
        try:
            preparation.prepare(options(output, [QUESTION]))
        except ValueError as error:
            assert '第3天' in str(error) and target in str(error) and '重新出包' in str(error)
        else:
            raise AssertionError('缺少指定历史仍能出包')
    assert not output.exists() and not list(output.parent.iterdir())
    verify_positive(output, [QUESTION])
    assert (output / '正式审查包.txt').read_bytes() == package.read_bytes()
    print('备课交接回归通过。缺历史、错号和缺号均拦截，恢复后同稿出包。')


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--冷读范围', action='store_true', help='只验证固定稿与原号重发的冷读范围')
    parser.add_argument('--投放范围', action='store_true', help='只验证独立净题及带接手讲解的投放范围')
    args = parser.parse_args()
    os.chdir(ROOT)
    state_files = (preparation.gate.session_path(3), preparation.gate.SESSION_DIR / '当前.json',
                   preparation.gate.SYS / '学习记录/系统状态.json')
    session_before = [path.read_bytes() for path in state_files]
    temporary_parent = Path(gettempdir()).resolve()
    if temporary_parent.is_relative_to(ROOT):
        temporary_parent = ROOT.parent
    with TemporaryDirectory(prefix='送审派工回归-', dir=temporary_parent) as tmp:
        work = Path(tmp)
        if not args.投放范围:
            verify_cold_scope(work)
        if not args.冷读范围:
            verify_delivery_scope(work)
            verify_net_delivery_scope(work)
        if not args.冷读范围 and not args.投放范围:
            verify_positive(work / '正常双稿', PAIR)
            verify_positive(work / '正常单净题', [QUESTION])
            verify_handoff(work)
            for case, role, index in CASE_FAILURES:
                verify_rejected(work / case / '发布目标', case, role, index)
                print(f'已拒绝 {case}')
    assert not work.exists()
    assert [path.read_bytes() for path in state_files] == session_before, '真实课堂或系统状态发生变化'
    if not args.冷读范围 and not args.投放范围:
        print(f'送审派工回归通过。正常发布 2 例，拦截坏例 {len(CASE_FAILURES)} 例，均已清理。')


if __name__ == '__main__':
    main()
