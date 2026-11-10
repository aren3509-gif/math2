"""RF7 changed-scope verification; does not write learner facts or imply mastery."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

BATCH = Path(__file__).parent.name
REL = Path('方案/系统维护/整理记录') / BATCH
ROOT = Path(__file__).resolve().parents[4]


def verify(root=ROOT):
    root = Path(root)
    def read(rel):
        return json.loads((root / rel).read_text(encoding='utf-8-sig'))
    def sha(rel):
        return hashlib.sha256((root / rel).read_bytes()).hexdigest()
    errors = []
    checks = []
    def check(label, value):
        checks.append({'check': label, 'passed': bool(value)})
        if not value:
            errors.append(label)
    ledger = read('方案/覆盖与容量/逐日执行事件.json')
    before = read(REL / '修改前/方案/覆盖与容量/逐日执行事件.json')
    state = read('学习记录/系统状态.json')
    old_state = read(REL / '修改前/学习记录/系统状态.json')
    active = state['activeMaintenance']
    check('本批仅直接更新，当前回执唯一且不冒称恢复',
          active.get('acceptanceMode') == 'direct_update_no_restore_user_requested'
          and active.get('restorationRequired') is False
          and active.get('finalAcceptanceReceipt') == (REL / '最终更新验收结果.json').as_posix()
          and 'finalRestoreReceipt' not in active)
    events = {e['id']: e for e in ledger['events']}
    old_events = {e['id']: e for e in before['events']}
    check('原446事件身份全部保留且无重复', len(events) == len(ledger['events']) and set(old_events) <= set(events))
    check('全部原问及原整卷所求范围和分钟保留', all(
        events[eid].get('rangeIds', []) == e.get('rangeIds', []) and events[eid]['minutes'] == e['minutes']
        for eid, e in old_events.items() if e['kind'] in ('question', 'paper')))
    check('必要概念与休息、补救分钟全部保留', all(
        events[eid]['minutes'] == e['minutes'] and events[eid]['kind'] == e['kind']
        for eid, e in old_events.items() if e['kind'] in ('concept', 'repair', 'buffer')))
    check('原35复验身份及原范围不被新增事件覆盖', all(
        events[eid]['kind'] == 'retest' and events[eid].get('rangeIds', []) == e.get('rangeIds', [])
        and events[eid]['minutes'] >= e['minutes']
        for eid, e in old_events.items() if e['kind'] == 'retest'))
    check('三套整卷及180独立窗口保留', [(events[eid]['day'], events[eid]['minutes'])
        for eid, e in old_events.items() if e['kind'] == 'paper'] == [(e['day'], 180)
        for e in old_events.values() if e['kind'] == 'paper'])
    totals = {d: sum(e['minutes'] for e in events.values() if e['day'] == d) for d in range(1, 31)}
    check('30天逐日均不超过300且总窗不超9000', all(0 < v <= 300 for v in totals.values()) and sum(totals.values()) <= 9000)
    for event in events.values():
        for dep in set(event.get('knowledgePrerequisiteEventIds', []) + event.get('budgetDependsOnEventIds', [])):
            check('前置拓扑:' + event['id'] + ':' + dep,
                  dep in events and (events[dep]['day'], events[dep]['order']) < (event['day'], event['order']))
    training = read('资料/教学备课母本/N1训练与补救/训练执行索引.json')
    retests = {x['eventId']: x for x in training['retests']}
    fixed = {eid: x for eid, x in retests.items() if x.get('RF7FullPractice')}
    check('十二项重点完整复练接入同一现行索引', len(fixed) == 12)
    expected_new = {'D17-retest-04': ('M2-2016-Q19-WHOLE', 30),
                    'D20-retest-02': ('M2-2017-Q20-WHOLE', 20),
                    'D24-retest-03': ('M2-2019-Q15-WHOLE', 20)}
    check('三新增使用唯一新身份且完整估时不缩减', all(
        eid not in old_events and eid in fixed and fixed[eid]['rangeIds'] == [rid]
        and events[eid]['minutes'] == minutes for eid, (rid, minutes) in expected_new.items()))
    for eid, task in fixed.items():
        cfg = task['RF7FullPractice']
        check('固定复练整包有当前足额位置:' + eid,
              eid in events and events[eid]['kind'] == 'retest' and task['minutes'] == events[eid]['minutes']
              and cfg['completeMinutesEstimate'] <= events[eid]['minutes'] and cfg['estimateIncludesFeedback'] is True)
        check('完整范围未冒充整父题:' + eid,
              len(task['parts']) == 1 and task['parts'][0]['fullOriginalRange'] is True
              and task['parts'][0]['entireParent'] == task['parts'][0]['rangeId'].endswith('-WHOLE'))
        check('全部输出非空且逐项唯一:' + eid, bool(cfg['requiredOutputs']) and len(set(cfg['requiredOutputs'])) == len(cfg['requiredOutputs']))
        for binding in cfg['sourceBindings']:
            check('当前源绑定:' + eid + ':' + binding['path'], (root / binding['path']).is_file() and sha(binding['path']) == binding['sha256'])
        for key in ('cleanDelivery', 'teacherAnswer'):
            check('可直接取用:' + eid + ':' + key, (root / task[key]).is_file())
        src = events.get(cfg['sourceEventId'], {})
        check('真实首教来源在复练前:' + eid, bool(src) and (src['day'], src['order']) < (events[eid]['day'], events[eid]['order']))
    old_training = read(REL / '修改前/资料/教学备课母本/N1训练与补救/训练执行索引.json')
    originals = {(p['rangeId']) for t in old_training['retests'] for p in t['parts'] if p.get('fullOriginalRange')}
    current = {(p['rangeId']) for t in training['retests'] for p in t['parts'] if p.get('fullOriginalRange')}
    check('原12完整复验范围全部保留', len(originals) == 12 and originals <= current)
    check('当前24不同完整范围未虚增整父题数', len(current) == 24)
    check('正式开课仍未授权，正式日0日期空', state['formalTeachingStarted'] is False and state.get('formalTeachingStartDate') is None
          and state['activeMaintenance']['formalStartAuthorized'] is False)
    for key in ('sessionEvidence', 'teachingInteractionEvents', 'currentEvidenceLimits', 'learner', 'protection'):
        check('原学习事实保留:' + key, state.get(key) == old_state.get(key))
    for path in ('学习记录/学习事件记录.md', '学习记录/阶段学习小结.md', '学习记录/个人学习档案.md'):
        check('原答、帮助与试课史字节保留:' + path, (root / path).read_bytes() == (root / REL / '修改前' / path).read_bytes())
    journal_path = '资料/教学备课母本/N1训练与补救/S2实际占用账.json'
    journal_proof = read(REL / '真实占用账未变核验.json')
    check('真实占用账与上一轮已接受归档及本批回读相同', journal_proof['sameBytesAsPreviousAcceptedArchive'] is True
          and sha(journal_path) == journal_proof['sha256']
          and (root / journal_path).read_bytes() == (root / REL / '修改前' / journal_path).read_bytes())
    spec = importlib.util.spec_from_file_location('rf7_current_prepare', root / '方案/课堂执行/RF7完整复练.py')
    execution = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(execution)
    for eid in fixed:
        try:
            prepared = execution.prepare(eid)
            check('实际完整取包:' + eid, prepared['event']['id'] == eid and prepared['teacherOnly'] is True
                  and prepared['cleanDelivery']['text'] and prepared['teacherAnswer']['text']
                  and prepared['authorizesSending'] is False)
        except (ValueError, KeyError, OSError) as exc:
            check('实际完整取包:' + eid, False)
            errors.append(str(exc))
        try:
            execution.take(eid, events[eid]['day'])
            check('未开课实际拒发:' + eid, False)
        except ValueError as exc:
            check('未开课实际拒发:' + eid, '正式未开课' in str(exc))
    for name, rel in [('narrative', '方案/系统维护/当前叙述核验.py'), ('versions', '方案/系统维护/当前版本核验.py')]:
        spec = importlib.util.spec_from_file_location('rf7_' + name, root / rel)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.check(root)
        check('当前关联核验:' + name, result['passed'])
        errors.extend(result.get('errors', []))
    return {'batch': BATCH, 'passed': not errors, 'errors': errors, 'checks': checks,
            'eventCount': len(events), 'totalMinutes': sum(totals.values()), 'dailyMinutes': totals,
            'fixedFullPracticeCount': len(fixed), 'distinctFullRetestRanges': len(current),
            'notLearningEvidence': True, 'formalTeachingStarted': False}


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = verify(args.root)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'checks'}, ensure_ascii=False))
    raise SystemExit(0 if result['passed'] else 1)
