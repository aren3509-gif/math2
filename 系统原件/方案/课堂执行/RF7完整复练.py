"""从现行复验索引取完整任务；备课不授发送，实际记录仍归S2唯一账。

仅检查身份、来源、逐项证据和容量，不能证明原答真实或数学正确。
"""
from pathlib import Path
import argparse
import copy
import hashlib
import importlib.util
import json
import math

ROOT = Path(__file__).resolve().parents[2]
INDEX = '资料/教学备课母本/N1训练与补救/训练执行索引.json'
JOURNAL = '资料/教学备课母本/N1训练与补救/S2实际占用账.json'


def read(rel):
    return json.loads((ROOT / rel).read_text(encoding='utf-8-sig'))


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def source(rel):
    p = (ROOT / rel).resolve()
    if not p.is_relative_to(ROOT.resolve()) or not p.is_file():
        raise ValueError('完整复练来源缺失或越界：' + str(rel))
    return {'path': rel, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
            'text': p.read_text(encoding='utf-8-sig')}


def module(rel, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    result.ROOT = ROOT
    return result


def runtime():
    return module('资料/教学备课母本/N1训练与补救/S2训练执行.py', 'rf7_s2_runtime')


def positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def specification(event_id):
    matches = [r for r in read(INDEX)['retests'] if r['eventId'] == event_id]
    if len(matches) != 1 or not isinstance(matches[0].get('RF7FullPractice'), dict):
        raise ValueError('不是当前已配置的RF7完整复练事件')
    row = matches[0]
    cfg = row['RF7FullPractice']
    events = {e['id']: e for e in read('方案/覆盖与容量/逐日执行事件.json')['events']}
    event = events.get(event_id, {})
    if (event.get('kind') != 'retest' or row['day'] != event.get('day')
            or row['minutes'] != event.get('minutes') or len(row.get('parts', [])) != 1
            or row['rangeIds'] != event.get('rangeIds') or not row['parts'][0].get('fullOriginalRange')):
        raise ValueError('完整复练索引与实际事件或完整范围不符')
    outputs = cfg.get('requiredOutputs')
    if not isinstance(outputs, list) or not outputs or any(not isinstance(x, str) or not x.strip() for x in outputs) or len(set(outputs)) != len(outputs):
        raise ValueError('完整输出必须逐项唯一列明')
    if not positive(cfg.get('completeMinutesEstimate')) or cfg.get('estimateIncludesFeedback') is not True:
        raise ValueError('完整任务缺含反馈的足额估计')
    source_event = events.get(cfg.get('sourceEventId'), {})
    if (source_event.get('kind') != 'question' or row['rangeIds'][0] not in source_event.get('rangeIds', [])
            or source_event['day'] >= event['day']):
        raise ValueError('首教原问与当前复练不符或无跨日位置')
    bound = cfg.get('sourceBindings', [])
    required = {row['cleanDelivery'], row['teacherAnswer'], row['parts'][0]['cleanQuestion'], row['parts'][0]['answer']}
    if not required.issubset({s.get('path') for s in bound}):
        raise ValueError('完整净题、核答与原来源未全部绑定')
    for binding in bound:
        if source(binding['path'])['sha256'] != binding['sha256']:
            raise ValueError('完整复练源已改变，先复核：' + binding['path'])
    return row, cfg, event, events


def prepare(event_id):
    row, cfg, event, events = specification(event_id)
    route = row.get('N1FailureRouting')
    if not isinstance(route, dict) or not route:
        raise ValueError('完整复练缺当前补救路线')
    for slot in route.get('primary', []):
        if events.get(slot['eventId'], {}).get('minutes') != slot['capacityMinutes']:
            raise ValueError('完整复练补救槽与当前事件容量不符')
    return {'event': event, 'configuration': cfg, 'rf7SourceDigest': digest(cfg['sourceBindings']),
            'failureRouting': route,
            'cleanDelivery': source(row['cleanDelivery']),
            'teacherAnswer': source(row['teacherAnswer']), 'teacherOnly': True,
            'preparationOnly': True, 'authorizesSending': False,
            'limit': '实际核读完整原题、同序核答及全部输出；prepare不产生正式教学或学习证据。'}


def ready_gate():
    state = read('学习记录/系统状态.json')
    if state.get('formalTeachingStarted') is not True:
        raise ValueError('正式未开课，不发完整复练')
    active = state.get('activeMaintenance', {})
    if not active.get('overallAccepted') or active.get('remainingWork') or active.get('knownOpenPreparationDefects'):
        raise ValueError('当前维护尚未接受')
    check = module('方案/系统维护/当前叙述核验.py', 'rf7_ready_check').check(ROOT, ready=True)
    if not check['passed']:
        raise ValueError('当前同批准备回执或源字节失效：' + str(check['errors']))
    return active['batch']


def relevant_records(journal, cfg, event, engine):
    range_id = event['rangeIds'][0]
    ids = {cfg['sourceEventId'], event['id']}
    # 同范围局部复验也是实际接触，不能靠换事件ID忽略最近帮助。
    ids.update(e['id'] for e in engine.EVENTS.values() if range_id in e.get('rangeIds', []))
    rows = []
    for eid in ids:
        rows.extend(engine.event_records(journal, eid))
    rows.extend(r for r in journal.get('submissionHistory', []) if r.get('rangeId') == range_id
                and not engine.is_baseline_settlement(r) and type(r.get('actualDay')) is int)
    return rows


def recent_records_valid(rows, journal, engine, day):
    if not rows or any(r.get('actualDay', day) >= day for r in rows):
        return False
    for r in rows:
        actual = r.get('actualDay')
        if ('feedbackDay' in r and r['feedbackDay'] != actual) or ('lastHelpDay' in r
                and (type(r['lastHelpDay']) is not int or not 1 <= r['lastHelpDay'] <= actual)):
            return False
    # 同一日的错误若已在同一事件中真实订正，不把旧错误永久冻结成未解决。
    latest = max(r['actualDay'] for r in rows)
    ids = {r.get('eventId') for r in rows if r['actualDay'] == latest and r.get('eventId')}
    return not any(engine.event_unresolved(journal, eid, day - 1) for eid in ids)


def take(event_id, day, journal=None, engine=None):
    batch = ready_gate()
    row, cfg, event, _ = specification(event_id)
    j = read(JOURNAL) if journal is None else journal
    s2 = runtime() if engine is None else engine
    if type(day) is not int or day != event['day']:
        raise ValueError('固定完整复练只在其真实日执行，跨日净剩须走S2续做')
    if day in s2.PAPER_DAYS and (not s2.paper_optional_ready(day, j)
            or not s2.paper_record_complete(j, f'D{day:02d}-buffer-02')):
        raise ValueError('纸卷固定复练先保真实240主块、恢复及必要缺口处理')
    readiness = j.get('dayReadiness', {}).get(str(day), {})
    window = readiness.get('windowMinutes')
    if (not readiness.get('evidenceRef') or readiness.get('higherPriorityNeedsChecked') is not True
            or not positive(window) or window > s2.MAX[day] or s2.check_journal(j)):
        raise ValueError('本日实际窗口、必要缺口或资源账尚未核清')
    branch = s2.current_short_window(day, j)
    if day in s2.PAPER_DAYS:
        pool = s2.PAPER_POOLS[day]
        if s2.paper_post_main_budget(day, j, hold_fixed=True) < s2.used(pool, j):
            raise ValueError('整卷、休整和当日已占用后无足额固定复练窗口')
    elif window < s2.baseline(day, j) and (branch is None or event_id not in branch.get('includedInstructionEventIds', [])):
        raise ValueError('本日短窗未选入完整复练，不能压缩原问')
    deps = list(dict.fromkeys([cfg['sourceEventId']] + cfg.get('prerequisiteEventIds', [])
                            + event.get('knowledgePrerequisiteEventIds', []) + event.get('budgetDependsOnEventIds', [])))
    for dep in deps:
        if not s2.complete(j, dep):
            raise ValueError('完整复练真实前置未完成：' + dep)
    source_rows = s2.event_records(j, cfg['sourceEventId'])
    if not source_rows or not s2.event_correctly_rebuilt(source_rows[-1]):
        raise ValueError('首教尚无完整正确原答和反馈依据')
    rows = relevant_records(j, cfg, event, s2)
    if not recent_records_valid(rows, j, s2, day):
        raise ValueError('最近同范围接触未跨日、帮助日期不清或原答仍有错漏，先补最早断点')
    if event_id in j.get('baselineUsage', {}) or any(c.get('originEventId', c.get('taskId')) == event_id for c in s2.active(j)):
        raise ValueError('本事件已经开始/占槽，不重发新独立尝试；按实际原答续做')
    last = source_rows[-1]
    if last.get('allAttemptHelpAccountedFor') is not True or not isinstance(last.get('helpThisAttempt'), bool):
        raise ValueError('首教帮助史尚未核清')
    current_estimates = readiness.get('currentFullPracticeEstimates', {})
    if not isinstance(current_estimates, dict):
        raise ValueError('教师当前完整估计须按事件登记')
    current_estimate = current_estimates.get(event_id)
    if current_estimate is not None and (not isinstance(current_estimate, dict)
            or not positive(current_estimate.get('minutes')) or not current_estimate.get('evidenceRef')
            or current_estimate.get('includesFeedback') is not True):
        raise ValueError('教师当前完整估计缺正分钟、依据或反馈成本')
    full_retest_ids = {r['eventId'] for r in read(INDEX)['retests'] if any(
        p.get('rangeId') == event['rangeIds'][0] and p.get('fullOriginalRange') is True for p in r.get('parts', []))}
    comparable = [r.get('totalAttemptMinutes', r['actualMinutes']) for r in rows
                  if r.get('completedWholeRange') is True and r.get('feedbackCompleted') is True
                  and positive(r.get('totalAttemptMinutes', r.get('actualMinutes')))
                  and (r.get('rf7FullPractice') or r.get('t4Retention') or r.get('ordinaryRetention')
                       or r.get('eventId') in full_retest_ids)]
    estimate = max([cfg['completeMinutesEstimate']] + comparable
                   + ([current_estimate['minutes']] if current_estimate else []))
    if estimate > event['minutes']:
        raise ValueError('当前完整估计超过固定槽，须先落实足额补救/重排，不能缩时发半题')
    clean = source(row['cleanDelivery'])
    token = digest({'event': event, 'configuration': cfg, 'journal': j, 'batch': batch, 'day': day})
    payload = {'phase': 'independent', 'questionIds': [event['rangeIds'][0].rsplit('-', 1)[0]],
               'text': clean['text'], 'attachments': [], 'retestEventId': event_id,
               'retestActivationEvidence': last['evidenceRef'], 'retestCleanSHA256': clean['sha256'],
               'rf7FullPractice': {'eventId': event_id, 'actualDay': day, 'authorizationDigest': token}}
    return {'studentPayload': payload, 'teacherOnly': True, 'requiredOutputs': cfg['requiredOutputs'],
            'rf7SourceDigest': digest(cfg['sourceBindings']),
            'fixedEventMinutes': event['minutes'], 'completeMinutesEstimate': estimate,
            'notNewTrueQuestion': True, 'notLearningEvidence': True}


def resume_view(event_id, claim_id, journal=None, engine=None):
    batch = ready_gate()
    row, cfg, event, _ = specification(event_id)
    j = read(JOURNAL) if journal is None else journal
    s2 = runtime() if engine is None else engine
    claims = [c for c in s2.active(j) if c.get('originEventId', c.get('taskId')) == event_id
              and c.get('claimId') == claim_id and c.get('purpose') == 'baseline-resume'
              and c.get('status') in ('reserved', 'in_progress')]
    if len(claims) != 1 or s2.check_journal(j):
        raise ValueError('完整复练续做缺唯一真实完整资源段或容量已变')
    c = claims[0]
    rows = s2.event_records(j, event_id)
    if not rows or not c.get('remainingOutputs') or not positive(c.get('remainingMinutesEstimate')):
        raise ValueError('续做没有实际原答、具体未交输出及完整净剩估计')
    unused = c['minutes'] - c.get('actualMinutes', 0)
    if unused < c['remainingMinutesEstimate'] or s2.remaining(c['resourceId'], j) < 0:
        raise ValueError('续做没有覆盖最近完整净剩及反馈')
    day = s2.resource_day(c['resourceId'])
    if day in s2.PAPER_DAYS and (not s2.paper_submitted(day, j)
            or not s2.paper_record_complete(j, f'D{day:02d}-buffer-02')):
        raise ValueError('纸卷日净剩先保真实交卷及恢复')
    clean = source(row['cleanDelivery'])
    token = digest({'event': event, 'configuration': cfg, 'journal': j, 'batch': batch, 'claimId': claim_id})
    payload = {'phase': 'resume', 'questionIds': [event['rangeIds'][0].rsplit('-', 1)[0]],
               'text': clean['text'], 'attachments': [], 'retestEventId': event_id,
               'retestActivationEvidence': c.get('resumeEvidenceRef'), 'retestCleanSHA256': clean['sha256'],
               'rf7FullPractice': {'eventId': event_id, 'actualDay': day, 'claimId': claim_id, 'authorizationDigest': token}}
    return {'studentPayload': payload, 'continuationOnly': True, 'notNewIndependentAttempt': True,
            'remainingOutputs': c['remainingOutputs'], 'lastEstablishedStep': c.get('lastEstablishedStep', ''),
            'teacherOnly': True}


def validate_payload(payload, journal=None, engine=None):
    event_id = payload.get('retestEventId')
    binding = payload.get('rf7FullPractice')
    if not isinstance(binding, dict) or binding.get('eventId') != event_id:
        raise ValueError('完整复练负载缺当前事件授权')
    current = (resume_view(event_id, binding.get('claimId'), journal, engine) if payload.get('phase') == 'resume'
               else take(event_id, binding.get('actualDay'), journal, engine))['studentPayload']
    if payload != current:
        raise ValueError('完整复练净题/授权/来源或真实资源已变化，重新取题')
    return True


def validate_record(event_id, record, strict=False):
    try:
        row, cfg, event, _ = specification(event_id)
        if record.get('rangeId', event['rangeIds'][0]) != event['rangeIds'][0]:
            raise ValueError('记录原问身份不符')
        if record.get('requiredOutputsFromSource') != cfg['requiredOutputs']:
            raise ValueError('记录未绑定当前完整输出')
        if record.get('rf7SourceDigest') != digest(cfg['sourceBindings']):
            raise ValueError('完整复练记录未绑定当前已核来源；源变化不能复用旧通过')
        judgements = record.get('outputJudgements')
        if (not isinstance(judgements, list) or len(judgements) != len(cfg['requiredOutputs'])
                or {x.get('requiredOutput') for x in judgements if isinstance(x, dict)} != set(cfg['requiredOutputs'])
                or any(not isinstance(x, dict) or x.get('status') not in ('correct', 'incorrect', 'missing', 'unclear')
                       or not x.get('reason') or (x.get('status') != 'missing' and not x.get('studentExcerpt')) for x in judgements)):
            raise ValueError('必须逐项保留原答片段、数学判断及理由；漏项和不清不能授完整正确')
        for key in ('studentOriginalWorkRef', 'evidenceRef'):
            if not isinstance(record.get(key), str) or not record[key].strip():
                raise ValueError('缺真实原答或提交凭据')
        if record.get('allAttemptHelpAccountedFor') is not True or not isinstance(record.get('helpThisAttempt'), bool):
            raise ValueError('全部帮助身份未核清')
        if record['helpThisAttempt'] is True and not record.get('helpEvidenceRef'):
            raise ValueError('受助须保留具体帮助凭据')
        if record['helpThisAttempt'] is False and (record.get('helpEvidenceRef') or record.get('lastHelpDay') is not None):
            raise ValueError('无新帮助与所填帮助凭据矛盾')
        correct = all(x['status'] == 'correct' for x in judgements)
        if record.get('wholeRangeCorrect') is not correct:
            raise ValueError('完整正确标记与逐项判断矛盾')
        whole = record.get('completedWholeRange') is True and record.get('feedbackCompleted') is True
        if whole and (not record.get('feedbackEvidenceRef') or record.get('allRequiredOutputsChecked') is not True
                      or any(x['status'] in ('missing', 'unclear') for x in judgements)):
            raise ValueError('尚未交齐/辨清或反馈未完成，不能记完整结束')
        if not whole and (not record.get('remainingOutputs') or not positive(record.get('remainingMinutesEstimate'))):
            raise ValueError('未完须保存具体输出及含反馈的完整净剩估计')
        if not positive(record.get('actualMinutes')) or record.get('timingBasis') not in ('timer', 'learner_report'):
            raise ValueError('实际计时须来自计时或学生自报')
        return True
    except (KeyError, TypeError, ValueError, OSError):
        if strict:
            raise
        return False


def normalize_record(event_id, record, journal, continuation=False):
    validate_record(event_id, record, strict=True)
    r = copy.deepcopy(record)
    previous = [x for x in journal.get('baselineUsageHistory', []) + journal.get('submissionHistory', [])
                if x.get('eventId') == event_id]
    if event_id in journal.get('baselineUsage', {}):
        previous.append(journal['baselineUsage'][event_id])
    if any(x.get('helpThisAttempt') is True for x in previous) and r['helpThisAttempt'] is False:
        raise ValueError('同次尝试已有帮助，不能在累计/续做中清除')
    whole = r.get('completedWholeRange') is True and r.get('feedbackCompleted') is True
    independent = bool(whole and r['wholeRangeCorrect'] and not r['helpThisAttempt'] and not continuation
                       and not any(x.get('continuedAttempt') or x.get('wholeRangeCorrect') is False for x in previous))
    # 完整正确是一项原答事实；独立保持还需真实首教、前问、最近接触及帮助史。
    # 实际原答仍保留，未满足资格时只撤能力结论，不伪造未发生或拒收事实。
    if independent:
        _, cfg, event, _ = specification(event_id)
        s2 = runtime()
        deps = [cfg['sourceEventId']] + cfg.get('prerequisiteEventIds', []) + event.get('knowledgePrerequisiteEventIds', [])
        src = s2.event_records(journal, cfg['sourceEventId'])
        touches = [x for x in relevant_records(journal, cfg, event, s2) if x.get('eventId') != event_id]
        independent = bool(all(s2.complete(journal, dep) for dep in deps) and src
                           and s2.event_correctly_rebuilt(src[-1]) and src[-1].get('allAttemptHelpAccountedFor') is True
                           and isinstance(src[-1].get('helpThisAttempt'), bool)
                           and r.get('actualDay') == event['day']
                           and recent_records_valid(touches, journal, s2, r['actualDay']))
    r.update(rf7FullPractice=True, wholeRangeIndependent=independent, retentionPassed=independent,
             completeRetentionPassed=independent, transferPassed=False, firstIndependentPassed=False,
             notNewTrueQuestion=True, notRangeMasteryEvidence=False)
    if continuation:
        r['continuedAttempt'] = True
    return r


def review(event_id, record, journal=None, engine=None):
    j = read(JOURNAL) if journal is None else journal
    s2 = runtime() if engine is None else engine
    r = dict(record, eventId=event_id)
    if r.get('claimId'):
        return s2.record_result(j, dict(r, taskId=event_id))
    return s2.record_baseline(j, r)


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['prepare', 'take', 'resume-view', 'review'])
    parser.add_argument('--event', required=True)
    parser.add_argument('--day', type=int)
    parser.add_argument('--record')
    parser.add_argument('--claim')
    args = parser.parse_args()
    if args.mode == 'prepare':
        result = prepare(args.event)
    elif args.mode == 'take':
        result = take(args.event, args.day)
    elif args.mode == 'resume-view':
        result = resume_view(args.event, args.claim)
    else:
        ready_gate()
        record = json.loads(Path(args.record).read_text(encoding='utf-8-sig'))
        result = runtime().transact(lambda j: review(args.event, record, j))
    print(json.dumps(result, ensure_ascii=False, indent=2))
