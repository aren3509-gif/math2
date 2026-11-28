"""按当前保存停点核查剩余固定稿；不登记开课、学生原答、课堂放行或授权。"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 发送闸门 as gate


def remaining(drafts, plan, state):
    position = state.get('位置') or {}
    event = position.get('事件') or state.get('恢复事件')
    entries = [row['事件'] for row in plan['事件']]
    if not event:
        return {p for p, _, _ in drafts}
    if event not in entries:
        raise SystemExit('保存停点不在当前日表。')
    order = entries.index(event)
    segment = position.get('段', 0)
    selected = set()
    for path, header, _ in drafts:
        where, number, role = gate.draft_slot(header)
        if where not in entries:
            continue  # 上层结构检查单独报告非日表材料。
        if entries.index(where) > order or (where == event and number > segment):
            selected.add(path)
        elif where == event and number == segment:
            if role == '答卷' and state.get('阶段') in ('已交待核', '待提交', '待重做') and not state.get('待发小结'):
                selected.add(path)
            elif role == '续讲' and state.get('阶段') != '段完':
                selected.add(path)
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--actor', required=True, choices=('GPT', 'Claude'))
    args = parser.parse_args()
    state = gate.current_session()
    if not state or not state.get('已开课'):
        raise SystemExit('需有已保存的课堂停点。')
    day = state['天']
    directory = gate.PREP_DIR / f'第{day:02d}天'
    drafts = gate.prepared_drafts(directory)
    plan = gate.preparation_plan(day)
    issues = gate.validate_day_materials(plan, drafts) + gate.session_integrity(state)
    selected = remaining(drafts, plan, state)
    # 从日表开头顺读，向后传递术语与前置状态；仅将当前停点之后的稿件纳入结论。
    results = gate.verify_prepared_drafts(plan, drafts, state.get('新要求', []), args.actor)
    passed = 0
    for (path, _, _), (result, _) in zip(drafts, results, strict=True):
        if path in selected:
            gate.print_result(path.relative_to(directory), result)
            passed += result.ok
    for item in issues:
        print('对账或结构问题：', item)
    print(f'第{day}天固定稿通过 {passed}/{len(selected)}，对账与结构问题 {len(issues)} 项。')
    print('接手报告、指定原号重发、即时反馈、小结及收口在实际触发时另审。')
    return int(bool(issues) or passed != len(selected))


if __name__ == '__main__':
    sys.exit(main())
