"""T4限定独审：纯内存正反例；不写正式状态，不依赖实施方测试结论。"""
from pathlib import Path
import copy
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
B = '资料/教学备课母本/N1训练与补救/'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(root=ROOT):
    root = Path(root).resolve()
    protected = [B+'S2实际占用账.json', B+'S2训练实证.json',
                 '学习记录/系统状态.json', '学习记录/学习事件记录.md']
    sha = lambda rel: hashlib.sha256((root/rel).read_bytes()).hexdigest()
    before = {p: sha(p) for p in protected}
    s = load('astra_t4_runtime', root/(B+'S2训练执行.py'))
    t1 = load('astra_t4_t1', root/'方案/课堂执行/T1课堂任务.py')
    n1 = load('astra_t4_n1', root/'方案/课堂执行/N1发送负载核验.py')
    checks = []

    def check(name, assertion):
        try:
            result = assertion() if callable(assertion) else assertion
            checks.append(dict(name=name, passed=bool(result)))
        except Exception as exc:
            checks.append(dict(name=name, passed=False, error=type(exc).__name__+': '+str(exc)))

    def refuses(call):
        try:
            call()
        except (ValueError, AssertionError, KeyError):
            return True
        return False

    def fixture(day, task_ids):
        j = dict(claims=[], actualCompletions=[], submissionHistory=[], partialWork=[],
                 displacements=[], paperMainUsage={}, baselineUsage={}, dayReadiness={})
        for d in range(1, 31):
            j['dayReadiness'][str(d)] = dict(windowMinutes=300, evidenceRef=f'independent-ready-{d}',
                baselineTasksOnTrack=True, noBlockingDebt=True, higherPriorityNeedsChecked=True,
                requiredPaperRepairComplete=True, requiredPaperRepairEvidenceRef=f'independent-paper-clear-{d}')
        for event in s.LEDGER['events']:
            if event['day'] >= day or event['kind'] == 'paper':
                continue
            j['actualCompletions'].append(dict(eventId=event['id'], actualDay=event['day'],
                actualMinutes=event['minutes'], completedWholeRange=True, feedbackCompleted=True,
                evidenceRef='actual-'+event['id'], studentOriginalWorkRef='original-'+event['id'],
                feedbackEvidenceRef='feedback-'+event['id'], wholeRangeCorrect=True,
                allOriginalRequirementsAccountedFor=True, allRequiredOutputsChecked=True,
                allAttemptHelpAccountedFor=True, helpThisAttempt=False))
        if day in s.PAPER_POOLS:
            for eid in s.PAPER_MAIN[day]+[f'D{day:02d}-buffer-02']:
                event = s.EVENTS[eid]
                r = dict(eventId=eid, actualDay=day, actualMinutes=event['minutes'],
                    completedWholeRange=True, feedbackCompleted=True, evidenceRef='actual-'+eid,
                    feedbackEvidenceRef='feedback-'+eid)
                if event['kind'] == 'paper':
                    r.update(continuousIndependent=True, independentMinutes=180, interruptions=[],
                        continuousEvidenceRef='actual-continuous-'+eid, submitted=True,
                        submissionEvidenceRef='submitted-'+eid)
                j['paperMainUsage'][eid] = r
            paper = next(x for x in s.LEDGER['events'] if x['day']==day and x['kind']=='paper')
            j['dayReadiness'][str(day)]['requiredPaperRepairReview'] = dict(sourcePaperEventId=paper['id'],
                submissionEvidenceRef='submitted-'+paper['id'], reviewEvidenceRef='actual-review',
                requiredItems=[], noRequiredRepairNeeded=True)
        evidence = {'tasks': {}}
        for tid in task_ids:
            task = s.T4_TASKS[tid]
            source = next(x for x in j['actualCompletions'] if x['eventId']==task['taughtSourceEventId'])
            source.update(rangeId=task['rangeId'], outputJudgements=[dict(requiredOutput=o, status='correct',
                studentExcerpt='独立夹具的对应原答', reason='独立夹具逐式依据')
                for o in s.retention_package(task)['requiredOutputs']])
            evidence['tasks'][tid] = dict(evidenceRef='actual-need-'+tid, formalComplete=True,
                allPrerequisitesActuallyReady=True, needsFullWithdrawalCheck=True,
                fullEstimateIncludesFeedback=True, lastTaughtDay=source['actualDay'],
                lastHelpDay=source['actualDay'], helpEvidenceRef=source['feedbackEvidenceRef'],
                sourceEvidenceRef=source['evidenceRef'], actualCompleteMinutesEstimate=task['plannedMinutes'])
        return j, evidence

    def record(claim, correct=True):
        task = s.T4_TASKS[claim['taskId']]
        return dict(taskId=claim['taskId'], claimId=claim['claimId'], actualDay=s.resource_day(claim['resourceId']),
            actualMinutes=claim['minutes'], evidenceRef='actual-answer-'+claim['claimId'],
            studentOriginalWorkRef='original-'+claim['claimId'], feedbackEvidenceRef='feedback-'+claim['claimId'],
            completedWholeRange=True, feedbackCompleted=True, allAttemptHelpAccountedFor=True,
            helpThisAttempt=False, allOriginalRequirementsAccountedFor=True,
            wholeRangeCorrect=correct, wholeRangeIndependent=not claim.get('continuedAttempt', False),
            outputJudgements=[dict(requiredOutput=o, status='correct' if correct else 'incorrect',
                studentExcerpt='独立夹具原答片段', reason='逐式核算或明确指出断点')
                for o in s.retention_package(task)['requiredOutputs']])

    def inspect_with_journal(payload, journal):
        original_read = Path.read_text
        target = (root/(B+'S2实际占用账.json')).resolve()
        def intercepted(path, *args, **kwargs):
            if path.resolve() == target:
                return json.dumps(journal, ensure_ascii=False)
            return original_read(path, *args, **kwargs)
        with patch.object(Path, 'read_text', intercepted):
            return n1.inspect(payload)

    def t1_record(card):
        outputs = card['requiredOutputs'] if isinstance(card['requiredOutputs'], list) else [card['requiredOutputs']]
        return dict(eventId=card['eventId'], rangeId=card['rangeId'], sourceFingerprint=card['sourceFingerprint'],
            submissionEvidenceRef='actual-submission', studentOriginalWork='实际完整原答夹具',
            requiredOutputsFromSource=card['requiredOutputs'],
            outputJudgements=[dict(requiredOutput=o, status='correct', studentExcerpt='对应原答', reason='逐式核对') for o in outputs],
            allOriginalRequirementsAccountedFor=True, mathematicalReviewEvidence='独立核算夹具',
            wholeRangeCorrect=True, wholeRangeIndependent=True, helpThisAttempt=False, allAttemptHelpAccountedFor=True)

    ordinary = t1.prepare('D06-question-02', 'M2-2017-Q13-WHOLE')
    rr = t1_record(ordinary)
    check('旧题整句所求合法批改可用', lambda: t1.review(rr)['passed'])
    chars = copy.deepcopy(rr)
    chars['outputJudgements'] = [dict(requiredOutput=o, status='correct', studentExcerpt='伪片段', reason='字符伪批改') for o in ordinary['requiredOutputs']]
    check('旧题字符级伪批改拒绝', lambda: not t1.review(chars)['passed'])
    for tid, task in s.T4_TASKS.items():
        card = t1.prepare(task['taughtSourceEventId'], task['rangeId'])
        rr = t1_record(card)
        check(tid+'首教全部所求可批改', lambda rr=rr: t1.review(rr)['passed'])
        missed = copy.deepcopy(rr); missed['outputJudgements'].pop()
        check(tid+'首教漏一项拒绝', lambda missed=missed: not t1.review(missed)['passed'])
        duplicate = copy.deepcopy(rr); duplicate['outputJudgements'][-1] = duplicate['outputJudgements'][0]
        check(tid+'首教重复项代替末项拒绝', lambda duplicate=duplicate: not t1.review(duplicate)['passed'])
        if tid in ('S2-F07','S2-A17'):
            pj,pe=fixture(task['t4PriorityDay'],[tid])
            pj=s.reserve_selection(task['t4PriorityDay'],pe,pj)
            visible=s.retention_view(tid,pj)['studentPayload']
            check(tid+'实际学生负载明确只做第Ⅱ问且保留完整净题',
                '第Ⅱ问（第2问）' in visible['request'] and visible['text']==s.student_text(task)
                and all(x not in visible['request'] for x in ('a=4','k=3','g=','G=')))

    j, e = fixture(25, ['S2-F07']); j = s.reserve_selection(25, e, j)
    claim = j['claims'][0]; payload = s.retention_view('S2-F07', j)['studentPayload']
    check('N1真实预留的完整净负载可用', lambda: inspect_with_journal(payload, j)['pass'])
    check('N1同一负载在实际空账拒绝', lambda: not n1.inspect(payload)['pass'])
    for key in ('s2TaskId', 's2ClaimId', 's2EvidenceFingerprint'):
        invalid = copy.deepcopy(payload); invalid.pop(key)
        check('N1缺少'+key+'拒绝', lambda invalid=invalid: not inspect_with_journal(invalid, j)['pass'])
    for key, value in [('s2ClaimId', 'old-claim'), ('s2EvidenceFingerprint', 'old-source'),
                       ('request', '先构造特征向量再求Q'), ('phase', 'feedback')]:
        invalid = dict(payload, **{key: value})
        check('N1篡改'+key+'拒绝', lambda invalid=invalid: not inspect_with_journal(invalid, j)['pass'])
    later = copy.deepcopy(j); src = copy.deepcopy(s.retention_records(s.T4_TASKS['S2-F07'], later)[-1][1])
    src.update(actualDay=25, evidenceRef='later-help', helpThisAttempt=True, lastHelpDay=25, helpEvidenceRef='new-help')
    later['submissionHistory'].append(src)
    check('预留后同日新帮助使旧发送失效', lambda: refuses(lambda: s.retention_view('S2-F07', later)))
    rr = record(claim); rr['allOriginalRequirementsAccountedFor'] = False
    debt = s.record_result(j, rr)
    check('明确漏核保存为真实阻断且不授保持', lambda: s.unresolved_started_debt(25, debt) and not debt['submissionHistory'][-1]['completeRetentionPassed'])
    partial = record(claim); partial.update(completedWholeRange=False, feedbackCompleted=False,
        remainingOutputs=['尚未交Q'], wholeRangeIndependent=False, actualMinutes=5)
    unfinished = s.record_result(j, partial)
    check('自己的已开始未完任务允许按原槽续做', lambda: s.retention_view('S2-F07', unfinished)['continuationOnly'] is True)
    release = dict(t4RepairReserveReleased=True, t4RepairReserveReleaseEvidenceRef='stale-release',
        requiredTasksAndFeedbackComplete=True, dayEndEvidenceRef='stale-end')
    unfinished['dayReadiness']['25'].update(release)
    check('未完attempt阻止旧日末标志解除20保底', lambda: s.paper_guard_hold(s.PAPER_POOLS[25], unfinished)==20)
    completed = s.record_result(j, record(claim)); completed['dayReadiness']['25'].update(release)
    check('完整正确反馈无债时可依法解除保底', lambda: s.paper_guard_hold(s.PAPER_POOLS[25], completed)==0)
    for tid, eid, day in [('S2-F07', 'D09-question-08', 25), ('S2-A17', 'D18-question-01', 28)]:
        pj, pe = fixture(day, [tid])
        prior = next(x for x in pj['actualCompletions'] if x['eventId']==eid)
        wrong = copy.deepcopy(prior); wrong.update(actualDay=day-1, evidenceRef='later-wrong-parent', wholeRangeCorrect=False)
        pj['submissionHistory'].append(wrong)
        check(tid+'较新错前问覆盖旧complete', lambda pj=pj, pe=pe, day=day: s.select(day, pe, pj) is None)

    wrong_j = s.record_result(j, record(claim, False))
    correction = s.reserve_resume('S2-F07', 25, s.PAPER_POOLS[25], 6, wrong_j, '真实净剩6分钟')
    good_correction = s.record_result(correction, record(correction['claims'][-1]))
    check('同题订正保留旧错实耗且不授新完整保持', lambda: good_correction['submissionHistory'][0]==wrong_j['submissionHistory'][0]
        and good_correction['submissionHistory'][-1]['totalAttemptMinutes']==29
        and not good_correction['submissionHistory'][-1]['completeRetentionPassed'])
    new_debt = copy.deepcopy(correction)
    new_debt['dayReadiness']['25'].update(noBlockingDebt=False, requiredPaperRepairComplete=False)
    new_debt['dayReadiness']['25']['requiredPaperRepairReview'].update(requiredItems=[dict(rangeId='实际新卷面缺口', repairCompleted=False)], noRequiredRepairNeeded=False)
    check('订正预留后新卷面必要债使最终发送暂停', lambda: refuses(lambda: s.retention_view('S2-F07', new_debt)))

    def second_attempt_total():
        jj = s.record_result(j, record(claim)); ee = copy.deepcopy(e)
        source = jj['submissionHistory'][-1]
        ee['tasks']['S2-F07'].update(lastHelpDay=25, helpEvidenceRef=source['feedbackEvidenceRef'], sourceEvidenceRef=source['evidenceRef'])
        # D30真实71池仅作有余额的反例情景，不是本批默认承诺。
        jj = s.reserve_selection(30, ee, jj)
        second = jj['claims'][-1]
        jj = s.record_result(jj, record(second, False))
        jj = s.reserve_resume('S2-F07', 30, second['resourceId'], 6, jj, '第二attempt真实订正6')
        jj = s.record_result(jj, record(jj['claims'][-1]))
        return jj['submissionHistory'][-1]['totalAttemptMinutes'] == 29
    check('第二次保持的订正实耗不混入第一次23分钟', second_attempt_total)

    for day, window, scheduled, deferred in [(1,180,155,145), (1,240,240,60),
                                               (2,180,165,135), (2,240,225,75)]:
        sj, _ = fixture(day, [])
        sj['dayReadiness'][str(day)]['windowMinutes'] = window
        view = s.day_view(day, sj)
        branch = view.get('shortWindowBranch') or {}
        check(f'D{day}真实{window}短窗列完整截止与具体后移',
            view.get('baselineWindowDeficitMinutes')==300-window
            and branch.get('scheduledMinutes')==scheduled and branch.get('deferredMinutes')==deferred
            and sum(s.EVENTS[eid]['minutes'] for eid in branch.get('deferredEventIds', []))==deferred
            and bool(view.get('shortWindowBoundary')))
        check(f'D{day}真实{window}短窗不授额外容量',
            s.maximum(f'S2-D{day:02d}-headroom',sj)==0
            and all(s.available_for_training(eid,sj)==0 for eid in s.FIXED if s.FIXED[eid]['day']==day))
    d6, de = fixture(6, ['S2-M04'])
    selected = s.select(6, de, d6)
    check('D6优先包17与原30余额唯一计算', selected['taskId']=='S2-M04' and selected['minutes']==17
        and s.available_for_training('S2-D06-headroom',d6)==13)
    d6 = s.reserve_selection(6, de, d6)
    check('D6保持占后13且不释放未做前移链D23', s.remaining('S2-D06-headroom',d6)==13
        and s.maximum('S2-D23-headroom',d6)==0 and refuses(lambda:s.reserve_forward(6,d6)))

    concept = load('astra_t4_concepts', root/'方案/课堂执行/T3概念课堂.py')
    matrix = concept.prepare('D01-concept-03',1,teacher_prepare=True)
    check('多源矩阵首段有对象与接手且无整矩阵核答', len(matrix['sources'])==3
        and '两个矩阵紧挨着写' in matrix['studentPayload']['text']
        and '写出A的第2、3行' in matrix['studentPayload']['text']
        and '(2,-1,1)' not in matrix['studentPayload']['text']
        and matrix['formalMayDeliver'] is False)
    check('矩阵后段缺真实前段证据时拒绝', lambda: refuses(lambda:concept.prepare('D01-concept-03',2)))
    ctx={'stageEvidence':[dict(eventId='D01-concept-03',stage=1,sourceFingerprint=matrix['sourceFingerprint'],
        stageCompleted=True,submissionEvidenceRef='actual-matrix-handoff',feedbackEvidenceRef='actual-matrix-feedback')]}
    stage2=concept.prepare('D01-concept-03',2,ctx)
    check('矩阵后段真实前段绑定后仅返回特殊矩阵接手', 'H(t)' in stage2['studentPayload']['text']
        and stage2['currentStageSource'].endswith('线代-D01-特殊矩阵.md') and stage2['formalMayDeliver'] is False)
    stale=copy.deepcopy(ctx);stale['stageEvidence'][0]['sourceFingerprint']='old-source'
    check('多源旧阶段指纹不能沿用', lambda: refuses(lambda:concept.prepare('D01-concept-03',2,stale)))
    original_concept_read=concept.read
    def wrong_additional(rel):
        value=original_concept_read(rel)
        if rel==concept.MAPPING:
            value=copy.deepcopy(value)
            next(x for x in value['events'] if x['eventId']=='D01-concept-03')['additionalSources'][0]['sha256']='wrong'
        return value
    with patch.object(concept,'read',wrong_additional):
        check('多源任一附加来源指纹变化即拒绝',lambda:refuses(lambda:concept.prepare('D01-concept-03',1,teacher_prepare=True)))

    for rel,args in [('方案/课堂执行/T3概念课堂.py',['--prepare','--event','D02-concept-02','--stage','1']),
                     ('方案/课堂执行/T1课堂任务.py',['prepare','--event','D09-question-09','--range','M2-2025-Q22-P02'])]:
        env=dict(os.environ,PYTHONIOENCODING='gbk',PYTHONUTF8='0')
        proc=subprocess.run([sys.executable,'-B',str(root/rel),*args],cwd=root,env=env,capture_output=True)
        check(Path(rel).name+'普通命令在GBK环境仍完整输出UTF8数学',
              lambda proc=proc: proc.returncode==0 and json.loads(proc.stdout.decode('utf-8'))['teacherOnly'] is True)

    check('学习状态及真实账字节不变', lambda: {p: sha(p) for p in protected}==before)
    return dict(passed=all(x['passed'] for x in checks), checks=checks,
                count=len(checks), failed=[x for x in checks if not x['passed']],
                onlyMemoryFixtures=True, learningRecordWritten=False)


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
    result = run()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result['passed'] else 1)
