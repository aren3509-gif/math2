"""运行入口反例：仅内存配置与模拟事实，不写真实学习账或配置。"""
import copy
import importlib.abc
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
BATCH = Path(__file__).parent


def load(rel, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run():
    helper = load('方案/课堂执行/RF7完整复练.py', 'rf7_execution_test_helper')
    s2 = load('资料/教学备课母本/N1训练与补救/S2训练执行.py', 'rf7_execution_test_s2')
    actual_read = helper.read
    idx = actual_read(helper.INDEX)
    ledger = actual_read('方案/覆盖与容量/逐日执行事件.json')
    ids = ['D17-retest-03', 'D16-retest-01', 'D21-retest-01', 'D24-retest-02']
    sources = ['D09-question-02', 'D15-question-02', 'D19-question-02', 'D07-question-03']
    minutes = [20, 20, 18, 25]
    configured = all(any(r['eventId'] == eid and r.get('RF7FullPractice') for r in idx['retests']) for eid in ids)
    if configured:
        ids = [r['eventId'] for r in idx['retests'] if r.get('RF7FullPractice')]
    # 允许配置施工期先在内存检验执行逻辑；真实配置落地后本脚本自动使用它。
    if not configured:
        for eid, source_id, cost in zip(ids, sources, minutes):
            row = next(r for r in idx['retests'] if r['eventId'] == eid)
            event = next(e for e in ledger['events'] if e['id'] == eid)
            row['minutes'] = event['minutes'] = cost
            row['parts'][0]['fullOriginalRange'] = True
            paths = {row['cleanDelivery'], row['teacherAnswer'], row['parts'][0]['cleanQuestion'], row['parts'][0]['answer']}
            row['RF7FullPractice'] = {'sourceEventId': source_id, 'requiredOutputs': ['模拟完整输出一', '模拟完整输出二'],
                                     'completeMinutesEstimate': cost, 'estimateIncludesFeedback': True,
                                     'prerequisiteEventIds': [],
                                     'sourceBindings': [{'path': p, 'sha256': helper.source(p)['sha256']} for p in paths]}
    helper.read = lambda rel: copy.deepcopy(idx if rel == helper.INDEX else ledger if rel == '方案/覆盖与容量/逐日执行事件.json' else actual_read(rel))
    s2.EVENTS = {e['id']: e for e in ledger['events']}
    s2.RF7_RETESTS = {r['eventId']: r['RF7FullPractice'] for r in idx['retests'] if r.get('RF7FullPractice')}
    actual_s2_read = s2.read
    s2.read = lambda p: copy.deepcopy(idx) if Path(p).resolve() == (ROOT / helper.INDEX).resolve() else actual_s2_read(p)
    s2.rf7_execution = lambda: helper
    helper.runtime = lambda: s2
    n1 = load('方案/课堂执行/N1发送负载核验.py', 'rf7_execution_test_n1')
    results = []

    def check(label, call, rejected=False):
        try:
            answer = call()
            passed = not rejected and answer is not False
            detail = None
        except (ValueError, AssertionError, KeyError) as ex:
            passed = rejected
            detail = str(ex)
        results.append({'case': label, 'passed': passed, 'expectedRejection': rejected, 'detail': detail})

    actual_gate = helper.ready_gate
    check('真实当前状态未正式开课或未验收时拒发', lambda: helper.take(ids[0], 17, {}, s2), True)
    helper.ready_gate = lambda: 'RF7-memory-test-only'

    def journal_for(eid):
        event = s2.EVENTS[eid]
        day = event['day']
        records = []
        for src in s2.EVENTS.values():
            if src['day'] >= day or src['kind'] not in ('question', 'concept', 'bridge'):
                continue
            outputs = s2.CURRENT_RANGE_OUTPUTS.get(src.get('rangeIds', [''])[0], '模拟概念完整动作')
            outputs = outputs if isinstance(outputs, list) else [outputs]
            records.append(dict(eventId=src['id'], rangeId=src.get('rangeIds', [''])[0], actualDay=src['day'],
                actualMinutes=src['minutes'], timingBasis='timer', evidenceRef='SIMULATED-ONLY-' + src['id'],
                studentOriginalWorkRef='SIMULATED-ONLY-WORK', feedbackEvidenceRef='SIMULATED-ONLY-FEEDBACK',
                completedWholeRange=True, feedbackCompleted=True, wholeRangeCorrect=True,
                allRequiredOutputsChecked=True, allOriginalRequirementsAccountedFor=True,
                helpThisAttempt=True, allAttemptHelpAccountedFor=True, helpEvidenceRef='SIMULATED-ONLY-HELP',
                outputJudgements=[dict(requiredOutput=o, status='correct', studentExcerpt='SIMULATED-ONLY', reason='模拟判断，不是学生事实') for o in outputs]))
        prep = s2.EVENTS[s2.COMMON_PREPARATION]
        records.append(dict(eventId=prep['id'], actualDay=1, actualMinutes=prep['minutes'], evidenceRef='SIMULATED-ONLY-PREP',
                            feedbackEvidenceRef='SIMULATED-ONLY-FEEDBACK', completedWholeRange=True,
                            feedbackCompleted=True, allRequiredOutputsChecked=True))
        j = {'claims': [], 'actualCompletions': records, 'baselineUsage': {}, 'submissionHistory': [],
                'dayReadiness': {str(d): dict(windowMinutes=300, evidenceRef='SIMULATED-ONLY-WINDOW',
                    higherPriorityNeedsChecked=True, baselineTasksOnTrack=True, noBlockingDebt=True,
                    requiredPaperRepairComplete=True, requiredPaperRepairEvidenceRef='SIMULATED-ONLY-REPAIR') for d in range(1, 31)}}
        if day in s2.PAPER_DAYS:
            j['paperMainUsage'] = {}
            for item_id in s2.PAPER_MAIN[day] + [f'D{day:02d}-buffer-02']:
                item = s2.EVENTS[item_id]
                rec = dict(eventId=item_id, actualDay=day, actualMinutes=item['minutes'], evidenceRef='SIMULATED-ONLY-MAIN',
                           feedbackEvidenceRef='SIMULATED-ONLY-FEEDBACK', completedWholeRange=True, feedbackCompleted=True)
                if item['kind'] == 'paper':
                    rec.update(continuousIndependent=True, independentMinutes=180, interruptions=[],
                               continuousEvidenceRef='SIMULATED-ONLY-TIMER', submitted=True, submissionEvidenceRef='SIMULATED-ONLY-PAPER')
                j['paperMainUsage'][item_id] = rec
            paper_id = next(e['id'] for e in s2.EVENTS.values() if e['day'] == day and e['kind'] == 'paper')
            j['dayReadiness'][str(day)]['requiredPaperRepairReview'] = dict(sourcePaperEventId=paper_id,
                reviewEvidenceRef='SIMULATED-ONLY-REPAIR-REVIEW', submissionEvidenceRef='SIMULATED-ONLY-PAPER',
                requiredItems=[], noRequiredRepairNeeded=True)
        return j

    for eid in ids:
        row, cfg, event, _ = helper.specification(eid)
        j = journal_for(eid)
        check(eid + '备课不授发送', lambda eid=eid: helper.prepare(eid)['authorizesSending'] is False)
        # 概念分段的真实证据本测试不伪造；这里只放行未改概念门，专测RF7与真实原问契约。
        original_concept = s2.concept_completion_checked
        s2.concept_completion_checked = lambda e, r, strict=False: helper.validate_record(e, r, strict) if s2.rf7_full_retest(e) else True
        check(eid + '固定足额完整净题可取', lambda eid=eid, j=j: bool(helper.take(eid, event['day'], j, s2)['studentPayload']['text']))
        short = copy.deepcopy(j)
        short['dayReadiness'][str(event['day'])]['windowMinutes'] = 260 if event['day'] in s2.PAPER_DAYS else 170
        check(eid + '实际窗口不足拒发完整复练', lambda j=short: helper.take(eid, event['day'], j, s2), True)
        if event['day'] in s2.PAPER_DAYS:
            pool_id = s2.PAPER_POOLS[event['day']]
            exact = copy.deepcopy(j)
            minimum = s2.BASE[event['day']] - s2.FIXED[pool_id]['minutes']
            exact['dayReadiness'][str(event['day'])]['windowMinutes'] = minimum
            check(eid + '卷后恰好含全部固定位置可取', lambda j=exact: bool(helper.take(eid, event['day'], j, s2)))
            exact['dayReadiness'][str(event['day'])]['windowMinutes'] = minimum - 1
            check(eid + '卷后短一分钟不挤其他固定任务', lambda j=exact: helper.take(eid, event['day'], j, s2), True)
        payload = helper.take(eid, event['day'], j, s2)['studentPayload']
        check(eid + '最终发送相同来源与真实账可核', lambda p=payload, j=j: helper.validate_payload(p, j, s2))
        # 仅为已隔离的模拟事实替换RF7实时读取，N1其余实际核验路径原样运行。
        original_spec = n1.importlib.util.spec_from_file_location
        class ValidatorLoader(importlib.abc.Loader):
            def create_module(self, spec):
                return None
            def exec_module(self, mod):
                mod.validate_payload = lambda p: helper.validate_payload(p, j, s2)
        def patched_spec(name, path, *args, **kwargs):
            if name == 'n1_rf7_final_send':
                return importlib.util.spec_from_loader(name, ValidatorLoader())
            return original_spec(name, path, *args, **kwargs)
        n1.importlib.util.spec_from_file_location = patched_spec
        if configured:
            check(eid + 'N1真实发送入口正常负载通过', lambda: n1.inspect(payload)['pass'])
            stripped = {k: v for k, v in payload.items() if k not in ('retestEventId', 'retestActivationEvidence', 'retestCleanSHA256', 'rf7FullPractice')}
            check(eid + 'N1删全部复练绑定不能绕过', lambda: not n1.inspect(stripped)['pass'])
            check(eid + 'N1删绑定并添加中性文字仍拒发', lambda: not n1.inspect({
                **stripped, 'text': '请独立作答。\n' + stripped['text'] + '\n请提交完整作答。'})['pass'])
        n1.importlib.util.spec_from_file_location = original_spec
        changed = copy.deepcopy(payload); changed['text'] += '\n本题用专属方法'
        check(eid + '净题被追加提示拒发', lambda p=changed, j=j: helper.validate_payload(p, j, s2), True)
        changed_j = copy.deepcopy(j); changed_j['dayReadiness'][str(event['day'])]['evidenceRef'] = 'SIMULATED-NEW'
        check(eid + '真实上下文改变拒旧负载', lambda p=payload, j=changed_j: helper.validate_payload(p, j, s2), True)
        extra = copy.deepcopy(payload); extra['request'] = '额外的专属提示'
        check(eid + '额外夹教师提示字段拒发', lambda p=extra, j=j: helper.validate_payload(p, j, s2), True)
        slower = copy.deepcopy(j)
        slower['dayReadiness'][str(event['day'])]['currentFullPracticeEstimates'] = {
            eid: {'minutes': event['minutes'] + 1, 'includesFeedback': True, 'evidenceRef': 'SIMULATED-ONLY-SLOWER'}}
        check(eid + '教师当前完整估计更长拒缩时派题', lambda j=slower: helper.take(eid, event['day'], j, s2), True)
        bad_estimate = copy.deepcopy(slower)
        bad_estimate['dayReadiness'][str(event['day'])]['currentFullPracticeEstimates'][eid].pop('evidenceRef')
        check(eid + '当前估计缺依据拒发', lambda j=bad_estimate: helper.take(eid, event['day'], j, s2), True)
        same_day = copy.deepcopy(j); src = copy.deepcopy(next(r for r in j['actualCompletions'] if r['eventId'] == cfg['sourceEventId'])); src['actualDay'] = event['day']; same_day['submissionHistory'].append(src)
        check(eid + '同日新帮助不能授隔日保持', lambda eid=eid, j=same_day: helper.take(eid, event['day'], j, s2), True)
        record = dict(eventId=eid, rangeId=event['rangeIds'][0], actualDay=event['day'], actualMinutes=event['minutes'],
            timingBasis='timer', evidenceRef='SIMULATED-ONLY-SUBMISSION', studentOriginalWorkRef='SIMULATED-ONLY-FULL-WORK',
            feedbackEvidenceRef='SIMULATED-ONLY-FEEDBACK', completedWholeRange=True, feedbackCompleted=True,
            wholeRangeCorrect=True, allRequiredOutputsChecked=True, allAttemptHelpAccountedFor=True, helpThisAttempt=False,
            rf7SourceDigest=helper.digest(cfg['sourceBindings']),
            requiredOutputsFromSource=cfg['requiredOutputs'],
            outputJudgements=[dict(requiredOutput=o, status='correct', studentExcerpt='SIMULATED-ONLY', reason='模拟教师判断') for o in cfg['requiredOutputs']])
        check(eid + '完整记录进入同一S2原位账', lambda rec=record, j=j: bool(s2.record_baseline(j, rec)['baselineUsage'][eid]['rf7FullPractice']))
        check(eid + '真实资格齐的完整无助作答可记本次保持', lambda rec=record, j=j: s2.record_baseline(j, rec)['baselineUsage'][eid]['retentionPassed'])
        missing_source = copy.deepcopy(record); missing_source.pop('rf7SourceDigest')
        check(eid + '记录删当前来源绑定拒通过', lambda rec=missing_source, j=j: s2.record_baseline(j, rec), True)
        missing = copy.deepcopy(record); missing['outputJudgements'].pop()
        check(eid + '只填完成且漏输出不通过', lambda rec=missing, j=j: s2.record_baseline(j, rec), True)
        unclear = copy.deepcopy(record); unclear['outputJudgements'][0]['status'] = 'unclear'
        check(eid + '模糊输出不能授完整正确', lambda rec=unclear, j=j: s2.record_baseline(j, rec), True)
        helped = copy.deepcopy(record); helped.update(helpThisAttempt=True, helpEvidenceRef='SIMULATED-ONLY-HELP')
        check(eid + '受助完整保事实不授独立', lambda rec=helped, j=j: not s2.record_baseline(j, rec)['baselineUsage'][eid]['retentionPassed'])
        partial = copy.deepcopy(record); partial.update(completedWholeRange=False, feedbackCompleted=False, wholeRangeCorrect=False,
            remainingOutputs=cfg['requiredOutputs'], remainingMinutesEstimate=8, actualMinutes=event['minutes'] - 2)
        for judgement in partial['outputJudgements']:
            judgement.update(status='missing', studentExcerpt='')
        partial_j = s2.record_baseline(j, partial)
        pool = s2.PAPER_POOLS[event['day']] if event['day'] in s2.PAPER_DAYS else next(
            e['id'] for e in s2.EVENTS.values() if e['day'] == event['day'] and e['kind'] == 'repair')
        check(eid + '净剩8不能只锁1', lambda j=partial_j: s2.reserve_resume(eid, event['day'], pool, 1, j, 'SIMULATED-ONLY-RESUME'), True)
        continued = s2.reserve_resume(eid, event['day'], pool, 8, partial_j, 'SIMULATED-ONLY-RESUME')
        claim = continued['claims'][-1]
        check(eid + '净剩8足额同日资源可锁', lambda: claim['minutes'] == 8)
        check(eid + '续做净题保原任务不授新独立', lambda: helper.resume_view(eid, claim['claimId'], continued, s2)['notNewIndependentAttempt'])
        interrupted = dict(partial, actualMinutes=8, claimId=claim['claimId'], taskId=eid)
        spent_j = s2.record_result(continued, interrupted)
        check(eid + '已花完原锁不能重复领净剩', lambda: helper.resume_view(eid, claim['claimId'], spent_j, s2), True)
        if s2.remaining(pool, spent_j) < 8:
            check(eid + '同池真实余量不足拒再锁', lambda: s2.reserve_resume(eid, event['day'], pool, 8, spent_j, 'SIMULATED-RELOCK'), True)
        else:
            relocked = s2.reserve_resume(eid, event['day'], pool, 8, spent_j, 'SIMULATED-RELOCK')
            check(eid + '真有余量新锁同一次续做', lambda: relocked['claims'][-2]['status'] == 'partial_closed'
                  and s2.used(pool, relocked) == 16
                  and helper.resume_view(eid, relocked['claims'][-1]['claimId'], relocked, s2)['notNewIndependentAttempt'])
        final = dict(record, actualMinutes=8, claimId=claim['claimId'], taskId=eid)
        done = s2.record_result(continued, final)
        check(eid + '续做完仍无新独立身份', lambda: done['submissionHistory'][-1]['retentionPassed'] is False)
        check(eid + '总时长为原位加续做而无重复结算', lambda: done['submissionHistory'][-1]['totalAttemptMinutes'] == partial['actualMinutes'] + 8)
        overrun = dict(record, actualMinutes=event['minutes'] + 2)
        accounted = s2.record_baseline(j, overrun)
        settlements = [c for c in accounted['claims'] if c.get('accountingOnly')]
        check(eid + '完整原位超时2原日唯一池结算', lambda: len(settlements) == 1 and settlements[0]['resourceId'] == pool and settlements[0]['actualMinutes'] == 2)
        check(eid + '结算不是第二次学习分钟', lambda: s2.baseline_time_summary(eid, accounted)['totalActualMinutes'] == event['minutes'] + 2)
        check(eid + '重复记录不重复扣超时', lambda: len([c for c in s2.record_baseline(accounted, overrun)['claims'] if c.get('accountingOnly')]) == 1)
        if event['day'] in s2.PAPER_DAYS:
            not_recovered = copy.deepcopy(j); not_recovered['paperMainUsage'].pop(f'D{event["day"]:02d}-buffer-02')
            check(eid + '纸卷恢复未完拒完整复练', lambda j=not_recovered: helper.take(eid, event['day'], j, s2), True)
        if cfg.get('legacyTaskId'):
            check(eid + '旧T4默认身份已归固定去重', lambda: cfg['legacyTaskId'] in s2.rf7_fixed_legacy_tasks())
            check(eid + '旧T4优先保持量不再扣第二次', lambda: s2.priority_hold(pool, j) == 0)
            legacy_evidence = {'tasks': {cfg['legacyTaskId']: dict(evidenceRef='SIMULATED-ONLY-LEGACY',
                formalComplete=True, allPrerequisitesActuallyReady=True, needsFullWithdrawalCheck=True,
                fullEstimateIncludesFeedback=True, lastTaughtDay=1, lastHelpDay=1, actualCompleteMinutesEstimate=1)}}
            check(eid + 'select不再派旧固定包或解析其为共享资源', lambda: s2.select(event['day'], legacy_evidence, j) is None)
        s2.concept_completion_checked = original_concept
    classroom = load('方案/课堂执行/T1课堂任务.py', 'rf7_paper_day_question_test')
    public_id = 'D20-question-02'
    public_scope = s2.EVENTS[public_id]['rangeIds'][0]
    prepare_public = lambda: classroom.prepare(public_id, public_scope)
    check('D27实际未开课不给公开原问学生负载', lambda: prepare_public()['studentPayload'] is None)
    bare = {'questionIds': [public_scope.rsplit('-', 1)[0]], 'phase': 'independent',
            'text': prepare_public()['question']['text'], 'attachments': []}
    check('D27绕过备课入口直接发公开题仍被拒', lambda: not n1.inspect(bare)['pass'])
    read_classroom = classroom.read
    public_journal = journal_for(public_id)
    simulated_state = read_classroom('学习记录/系统状态.json')
    simulated_state['formalTeachingStarted'] = True
    simulated_state['activeMaintenance']['overallAccepted'] = True
    def simulated_read(rel):
        if rel == '学习记录/系统状态.json':
            return simulated_state
        if rel.endswith('S2实际占用账.json'):
            return public_journal
        return read_classroom(rel)
    classroom.read = simulated_read
    check('D27真实主块休整和容量齐可取公开原问', lambda: bool(prepare_public()['studentPayload']))
    opening = public_journal['paperMainUsage'].pop('D27-opening-01')
    check('D27只有卷与休整但整个主块未完成不给题', lambda: prepare_public()['studentPayload'] is None)
    public_journal['paperMainUsage']['D27-opening-01'] = opening
    public_journal['dayReadiness']['27']['windowMinutes'] = 278
    check('D27主块后窗口少一分钟不给公开原问', lambda: prepare_public()['studentPayload'] is None)
    helper.ready_gate = actual_gate
    result = {'passed': all(x['passed'] for x in results), 'cases': results, 'count': len(results),
              'configuration': 'current RF7 actual files' if configured else 'RF7 in-memory candidate only; not schedule acceptance',
              'writesRealJournal': False, 'simulatedEvidenceOnly': True}
    (BATCH / '执行入口反例结果.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
    return result


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(0 if run()['passed'] else 1)
