"""核对第3天三份预写答卷与两份辨信号核答的发送路线。只读取指定检出，结果写标准输出。"""
import argparse
import contextlib
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import sys


CASES = (
    (50, 'D06-concept-02', 5, 49, None),
    (56, 'D06-question-03', 1, 55, 54),
    (59, 'D09-question-07', 1, 58, 57),
)
SIGNALS = ((61, 1, 60, 'F004'), (63, 2, 62, 'F007'))
REQUIREMENTS = ('RQ-d91e79fbb2364459', 'RQ-3097aa43520e4e00')
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC | os.O_EXCL


def deny_side_effects(event, arguments):
    if event == 'open' and arguments[2] & WRITE_FLAGS:
        raise PermissionError('复验禁止打开任何文件进行写入')
    prohibited = {'os.remove', 'os.rmdir', 'os.rename', 'os.mkdir', 'os.link', 'os.symlink',
                  'os.chmod', 'os.chown', 'os.truncate', 'os.utime', 'os.setxattr',
                  'os.removexattr', 'os.fork', 'os.forkpty', 'os.exec', 'os.posix_spawn',
                  'os.system', 'fcntl.flock', 'fcntl.lockf'}
    if event in prohibited or event.startswith(('socket.', 'subprocess.')):
        raise PermissionError(f'复验禁止外部副作用：{event}')


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def rejected(action, expected):
    try:
        action()
    except SystemExit as exc:
        require(expected in str(exc), f'拒绝原因已变：{exc}')
        return str(exc)
    raise SystemExit(f'未按预期拦截：{expected}')


def numbered(drafts, number):
    matches = [draft for draft in drafts if draft[0].name.startswith(f'{number:02d}-')]
    require(len(matches) == 1, f'无法唯一定位第{number}稿')
    return matches[0]


def read_t1_cards(runtime, row):
    keys = ('rangeId', 'teachingRoute', 'mayDeliverFormalLesson', 'formalTeachingStarted',
            'formalPrerequisiteEventIds', 'missingFormalPrerequisites', 'sourceFingerprint')
    with runtime.loader():
        t1 = runtime.module(runtime.TOOLS['t1'], 'summary_route_verification')
        cards = [t1.prepare(row['事件'], pid) for pid in row['原题']]
    return [{key: card.get(key) for key in keys} for card in cards]


def verify_case(gate, runtime, repo, plan, drafts, requirements, case):
    number, event, segment, lecture, clean = case
    path, header, body = numbered(drafts, number)
    row = next(item for item in plan['事件'] if item['事件'] == event)
    require(gate.draft_slot(header) == (event, segment, '答卷') and header.get('预写') == '是',
            f'第{number}稿身份已变')
    subset = [draft for draft in drafts if draft[1]['事件'] == event]
    defects = gate.validate_day_materials(dict(plan, 事件=[row]), subset)
    require(not defects, f'第{number}稿所在事件的备课结构异常：{defects}')
    sections = gate.sections(body)
    labels = ('规范答卷', '小总结', '段尾')
    require(all(gate.has_section(sections, label) for label in labels), f'第{number}稿结构已变')
    cards = read_t1_cards(runtime, row)
    state = {'天': 3, '已开课': True, '恢复事件': event, '新要求': requirements,
             '本次已讲': [], '放行': []}
    if segment > 1:
        state.update({'位置': {'事件': event, '段': segment - 1}, '阶段': '段完'})
    expected = numbered(drafts, lecture)
    for choice in ('', '先讲一遍'):
        chosen = gate.next_prepared_material(plan, drafts, state, user_choice=choice)
        require(chosen[0] == expected[0], f'第{number}稿前置选路已变：{chosen[0].name}')
    gate.advance(state, expected[1], expected[2])
    require(state.get('阶段') == '待提交' and state.get('待发小结', {}).get('事件') == event,
            f'第{number}稿的带接手阶段未正确登记')
    context = {'全日流程': True, 'package': True, 'events': gate.day_events(3)}
    wait_response = rejected(lambda: gate.next_prepared_material(plan, drafts, state), '待真实提交')
    after_feedback = dict(state, 阶段='段完')
    wait_continue = rejected(lambda: gate.next_prepared_material(plan, drafts, after_feedback), '收到继续')
    blocked = gate.check_progress('核答', header, sections, 3, event, segment,
                                  dict(state, 阶段='已交待核'), context)
    require(any('不能提前总结' in message for _, message in blocked), f'第{number}稿未拦截合发')

    summary = {key: header[key] for key in ('天', '事件', '段', '下一段')}
    summary.update({'用途': '续发小结', '学生提问': ['继续'], '类型': '答疑'})
    summary_sections = [section for section in sections if section[0] in ('小总结', '段尾')]
    early = gate.check_progress('答疑', summary, summary_sections, 3, event, segment, state, context)
    later = gate.check_progress('答疑', summary, summary_sections, 3, event, segment, after_feedback, context)
    require(early and not later, f'第{number}稿独发小结的阶段条件已变')

    outcome = {'稿号': number, '事件': event, '段': segment, '现行答卷': str(path.relative_to(repo)),
               'SHA256': hashlib.sha256(path.read_bytes()).hexdigest(),
               '现行所选讲解': expected[0].name, 'T1原题卡前置': cards,
               '提交前': wait_response, '提前合发拦截': dict(blocked),
               '核答后': wait_continue, '独发小结进度检查': '已核答并有继续时允许，待提交时拒绝'}
    clean_drafts = [draft for draft in subset if gate.draft_slot(draft[1]) == (event, segment, '首稿')
                    and draft[1]['类型'] == '净题']
    require(len(clean_drafts) == int(clean is not None), f'第{number}稿的净题备选已变')
    if clean is None:
        outcome['备选'] = '现行结构无独立净题，预写稿作为教师参考'
        return outcome

    independent = dict(state, 阶段=None)
    independent.pop('待发小结')
    clean_draft = numbered(drafts, clean)
    gate.advance(independent, clean_draft[1], clean_draft[2])
    require('待发小结' not in independent, f'第{number}稿的净题错误登记待发小结')
    independent['阶段'] = '已交待核'
    require(not gate.check_progress('核答', header, sections, 3, event, segment, independent, context),
            f'第{number}稿在独立净题的假定状态中不再允许合发')
    outcome['备选'] = clean_draft[0].name
    outcome['独立净题后缺真实凭据拦截'] = rejected(
        lambda: gate.next_prepared_material(plan, drafts, independent), '尚无已过闸的真实提交核答')
    return outcome


def verify_signal(gate, repo, plan, drafts, requirements, card):
    number, segment, first_number, evidence = card
    event = 'D03-closing-01'
    row = next(item for item in plan['事件'] if item['事件'] == event)
    path, header, body = numbered(drafts, number)
    answer_sections = gate.sections(body)
    first, first_header, first_body = numbered(drafts, first_number)
    policy = row['固定段'][segment - 1]
    slot_drafts = [draft for draft in drafts if gate.draft_slot(draft[1])[:2] == (event, segment)]
    require(row['模式'] == '收口' and policy['首稿'] == ['净题']
            and {draft[1]['类型'] for draft in slot_drafts} == {'净题', '核答'}
            and len(slot_drafts) == 2 and header.get('预写') == '是', f'第{number}稿收口结构已变')
    defects = gate.validate_day_materials(dict(plan, 事件=[row]), [
        draft for draft in drafts if draft[1]['事件'] == event])
    require(not defects, f'第{number}稿所在的辨信号收口结构异常：{defects}')
    require(gate.SIGNAL_REQUEST in first_body and gate.has_section(answer_sections, '核答')
            and not gate.has_section(answer_sections, '规范答卷'), f'第{number}稿辨信号边界已变')
    gate.check_signal_activation(3, policy['原题'][0])
    state = {'天': 3, '已开课': True, '恢复事件': event, '新要求': requirements,
             '本次已讲': [], '放行': []}
    if segment > 1:
        state.update({'位置': {'事件': event, '段': segment - 1}, '阶段': '段完'})
    for choice in ('', '先讲一遍'):
        require(gate.next_prepared_material(plan, drafts, state, user_choice=choice)[0] == first,
                f'第{number}稿应只取净题')
    gate.advance(state, first_header, first_body)
    require(state['阶段'] == '待提交' and '待发小结' not in state, f'第{number}稿错误登记阶段')
    waiting = rejected(lambda: gate.next_prepared_material(plan, drafts, state), '待真实提交')
    context = {'全日流程': True, 'package': True, 'events': gate.day_events(3)}
    premature = gate.check_progress('核答', header, answer_sections, 3, event, segment, state, context)
    require(premature, f'第{number}稿未拦截预写答案提前发：{premature}')
    ready = dict(state, 阶段='已交待核')
    require(not gate.check_progress('核答', header, answer_sections, 3, event, segment, ready, context),
            f'第{number}稿在核答后场景不允许小结合发')
    no_evidence = rejected(lambda: gate.next_prepared_material(plan, drafts, ready), '尚无已过闸的真实提交核答')
    return {'稿号': number, '事件': event, '段': segment, '现行答卷': str(path.relative_to(repo)),
            'SHA256': hashlib.sha256(path.read_bytes()).hexdigest(),
            '首稿': first.name, '原问': policy['原题'][0], '真实旧作答证据': evidence, '信号资格检查': '通过',
            '核答范围': gate.SIGNAL_REQUEST, '提交前': waiting, '无真实反馈凭据': no_evidence,
            '核答后阶段': '无待发小结时允许辨信号预写核答带小结和段尾'}



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('仓库', type=Path, help='现行数学二仓库根目录')
    repo = parser.parse_args().仓库.resolve()
    audit = repo / '发送闸门.py'
    require(audit.is_file(), '指定目录缺发送闸门.py')
    sys.dont_write_bytecode = True
    sys.addaudithook(deny_side_effects)
    sys.path.insert(0, str(repo))
    gate = importlib.import_module('发送闸门')
    runtime = importlib.import_module('phone_runtime')
    require(Path(gate.__file__).resolve() == audit, '导入的发送闸门不是指定检出')
    session = repo / '发送闸门/会话/第03天.json'
    requirements = json.loads(session.read_text(encoding='utf-8'))['新要求']
    ids = {item.get('编号') for item in requirements}
    require(set(REQUIREMENTS) <= ids, '第3天会话缺本次送达路线所依据的既有要求')
    # 等价调用日表只读入口。在本进程内取回同样的视图，使写入防护覆盖入口。
    view = io.StringIO()
    with contextlib.redirect_stdout(view):
        runtime.run('s2', ['view', '--day', '3'])
    gate._S2_CACHE[3] = sorted(json.loads(view.getvalue())['events'], key=lambda e: e['order'])
    plan = gate.preparation_plan(3)
    drafts = gate.prepared_drafts(repo / '发送闸门/备课/第03天')
    results = [verify_case(gate, runtime, repo, plan, drafts, requirements, case) for case in CASES]
    results.extend(verify_signal(gate, repo, plan, drafts, requirements, card) for card in SIGNALS)
    print(json.dumps({'性质': '教师离线路线回归。未发生作答、回复、发送或放行',
                      '规则要求': REQUIREMENTS, '逐稿': results}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
