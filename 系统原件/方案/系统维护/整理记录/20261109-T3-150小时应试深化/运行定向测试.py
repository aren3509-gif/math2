"""仅内存执行T3来源、完整保持、混合迁移与单池反例；不写任何真实学习账。"""
from pathlib import Path
import copy, hashlib, importlib.util, json, sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'AGENTS.md').is_file())
spec=importlib.util.spec_from_file_location('t2fixtures',HERE.parent/'20261109-T2-训练均衡与可靠执行/定向运行测试.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
m=old.m
BANK={t['taskId']:t for t in m.read(m.OUT/'T1专项训练/任务索引.json')['tasks']}
checks=[]

def reject(fn):return old.rejected(fn)

def ready():
    j=old.prepared(25)
    for d in (27,28):
        extra=old.prepared(d)
        j['dayReadiness'].update(extra['dayReadiness'])
        j.setdefault('paperMainUsage',{}).update(extra['paperMainUsage'])
    for tid in ('T2-D','T2-E','T3-J','T3-K'):
        for dep in BANK[tid]['prerequisites']:old.prior(j,dep)
    return j

def request(tid,mode='first',source=None,aid=None,j=None):
    r=dict(evidenceRef='TEST_ONLY/本轮实际训练需要',trainingNeed='TEST_ONLY/当前完整缺口',
        actualCompleteMinutesEstimate=BANK[tid]['plannedMinutes'],fullEstimateIncludesFeedback=True,
        practiceMode=mode,exposureHistoryChecked=True,seenCanonicalBefore=False)
    if aid:r['attemptId']=aid
    if source:
        st,sa=source;hd,hr=m.practice_help(j,st,sa)
        r.update(sourceTaskId=st,sourceAttemptId=sa,lastHelpDay=hd,helpEvidenceRef=hr)
    return r

def finish(j,tid,day,aid=None,**overrides):
    r=dict(taskId=tid,actualDay=day,actualMinutes=BANK[tid]['plannedMinutes'],
        evidenceRef='TEST_ONLY/原答/'+str(aid or tid),studentOriginalWorkRef='TEST_ONLY/学生完整原答',
        completedWholeRange=True,feedbackCompleted=True,feedbackEvidenceRef='TEST_ONLY/反馈/'+str(aid or tid),
        allOriginalRequirementsAccountedFor=True,allAttemptHelpAccountedFor=True,
        helpThisAttempt=False,wholeRangeIndependent=True,wholeRangeCorrect=True,
        outputJudgements=[dict(requiredOutput=o,status='correct',studentExcerpt='TEST_ONLY/逐项原答节录',reason='TEST_ONLY/教师逐项核对')
            for o in BANK[tid]['requiredOutputs']])
    if aid:r['attemptId']=aid
    r.update(overrides)
    return m.record_result(j,r)

def first_done():
    j=ready()
    for tid in ('T2-D','T2-E'):
        j=m.reserve_practice(tid,25,j,request(tid));m.practice_view(tid,j)
        j=finish(j,tid,25)
    return j

def retained():
    j=first_done()
    for tid in ('T2-D','T2-E'):
        aid=tid+'-D27'
        j=m.reserve_practice(tid,27,j,request(tid,'retention',(tid,tid),aid,j))
        reject(lambda:m.practice_view(tid,j))
        assert m.practice_view(tid,j,aid)['studentPayload']['selfComposedAttemptId']==aid
        reject(lambda:finish(j,tid,27))
        j=finish(j,tid,27,aid)
        assert j['submissionHistory'][-1]['retentionPassed'] is True
    return j

def test_three_day_whole_cycle():
    j=retained()
    for tid,src in (('T3-J','T2-D'),('T3-K','T2-E')):
        r=request(tid,'transfer',(src,src+'-D27'),tid+'-D28',j)
        j=m.reserve_practice(tid,28,j,r)
        payload=m.practice_view(tid,j,tid+'-D28')['studentPayload']
        assert payload['questionIds']==[] and payload['phase']=='independent'
        j=finish(j,tid,28,tid+'-D28')
        assert j['submissionHistory'][-1]['transferPassed'] is True
    assert len(j['claims'])==6
    assert len({c['canonicalQuestionId'] for c in j['claims']})==4
    assert all(m.used(m.PAPER_POOLS[d],j)==50 for d in (25,27,28))
    assert not m.check_journal(j)

def test_ambiguous_and_wrong_identity():
    j=first_done();r=request('T2-D','retention',('T2-D','T2-D'),'D27-new',j)
    j=m.reserve_practice('T2-D',27,j,r)
    reject(lambda:finish(j,'T2-D',27))
    reject(lambda:finish(j,'T2-D',27,'T2-D'))
    reject(lambda:finish(j,'T2-D',27,'D27-new',canonicalQuestionId='T2-E'))
    reject(lambda:finish(j,'T2-D',27,'D27-new',claimId='另一个claim'))
    reject(lambda:finish(j,'T2-D',25,'D27-new'))
    reject(lambda:finish(j,'T2-D',27,'D27-new',sourceTaskId='T2-E'))
    n=finish(j,'T2-D',27,'D27-new')
    reject(lambda:finish(n,'T2-D',27,'D27-new'))
    reject(lambda:m.reserve_practice('T2-E',25,n,request('T2-E','retention',('T2-E','T2-E'),'backdated',n)))

def test_cross_day_help_and_unfinished():
    j=first_done();r=request('T2-D','retention',('T2-D','T2-D'),'retention',j)
    reject(lambda:m.reserve_practice('T2-D',25,j,r))
    reject(lambda:m.reserve_practice('T2-D',27,j,dict(r,lastHelpDay=24)))
    reject(lambda:m.reserve_practice('T2-D',27,j,dict(r,sourceAttemptId='missing')))
    n=m.reserve_practice('T2-D',27,j,r)
    changed=copy.deepcopy(n)
    changed['submissionHistory'].append(dict(changed['submissionHistory'][0],actualDay=27,lastHelpDay=27,
        helpEvidenceRef='TEST_ONLY/预留后真实重讲',feedbackEvidenceRef='TEST_ONLY/最新反馈'))
    reject(lambda:m.practice_view('T2-D',changed,'retention'))
    incomplete=ready();incomplete=m.reserve_practice('T2-D',25,incomplete,request('T2-D'))
    incomplete=m.record_result(incomplete,dict(taskId='T2-D',actualDay=25,actualMinutes=10,evidenceRef='TEST_ONLY/仅一小问',
        completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['其他全部原问']))
    reject(lambda:m.reserve_practice('T2-D',27,incomplete,r))
    assert m.practice_view('T2-D',incomplete)['notNewIndependentAttempt']

def test_assisted_and_partial_are_not_independent():
    j=ready();j=m.reserve_practice('T2-D',25,j,request('T2-D'))
    j=finish(j,'T2-D',25,helpThisAttempt=True,lastHelpDay=25,helpEvidenceRef='TEST_ONLY/具体帮助',wholeRangeIndependent=False)
    assert not j['submissionHistory'][-1]['firstIndependentPassed']
    r=request('T2-D','retention',('T2-D','T2-D'),'helped-retention',j)
    j=m.reserve_practice('T2-D',27,j,r)
    j=finish(j,'T2-D',27,'helped-retention',helpThisAttempt=True,lastHelpDay=27,
        helpEvidenceRef='TEST_ONLY/本次再提示',wholeRangeIndependent=False)
    assert not j['submissionHistory'][-1]['retentionPassed']
    reject(lambda:m.reserve_practice('T3-J',28,j,request('T3-J','transfer',('T2-D','helped-retention'),'J',j)))

def test_transfer_source_and_exposure():
    fresh=ready()
    reject(lambda:m.reserve_practice('T3-J',28,fresh,request('T3-J')))
    reject(lambda:m.reserve_practice('T3-K',28,fresh,request('T3-K')))
    j=retained()
    r=request('T3-J','transfer',('T2-E','T2-E-D27'),'J',j)
    reject(lambda:m.reserve_practice('T3-J',28,j,r))
    r=request('T3-J','transfer',('T2-D','T2-D-D27'),'J',j)
    reject(lambda:m.reserve_practice('T3-J',28,j,dict(r,seenCanonicalBefore=True)))
    reject(lambda:m.reserve_practice('T2-D',28,j,request('T2-D','transfer',('T2-D','T2-D-D27'),'fake-new',j)))
    n=m.reserve_practice('T3-J',28,j,r)
    n=finish(n,'T3-J',28,'J',outputJudgements=[])
    assert not n['submissionHistory'][-1]['transferPassed']

def test_wrong_source_needs_real_same_attempt_correction():
    j=ready();j=m.reserve_practice('T2-D',25,j,request('T2-D'))
    wrong=[dict(requiredOutput=o,status='incorrect',studentExcerpt='TEST_ONLY/原错误过程',reason='TEST_ONLY/具体错误依据')
        for o in BANK['T2-D']['requiredOutputs']]
    j=finish(j,'T2-D',25,wholeRangeCorrect=False,outputJudgements=wrong)
    original=copy.deepcopy(j['submissionHistory'][0]);original_claim=copy.deepcopy(j['claims'][0])
    reject(lambda:m.reserve_practice('T2-D',27,j,request('T2-D','retention',('T2-D','T2-D'),'invalid-retention',j)))
    reject(lambda:finish(j,'T2-D',25)) # 已交错答不能直接覆写为正确。
    reject(lambda:m.reserve_resume('T2-D',25,m.PAPER_POOLS[25],25,j,'TEST_ONLY/实际整包订正25'))
    j['dayReadiness']['25']['noBlockingDebt']=False
    n=m.reserve_resume('T2-D',25,m.PAPER_POOLS[25],20,j,'TEST_ONLY/具体错误输出与整包订正含反馈20')
    c=n['claims'][-1]
    assert c['correctionOnly'] and c['attemptId']=='T2-D' and c['claimId']!=original_claim['claimId']
    assert c['remainingOutputs']==BANK['T2-D']['requiredOutputs']
    assert m.practice_view('T2-D',n,'T2-D')['studentPayload']['phase']=='resume'
    reject(lambda:finish(n,'T2-D',25,'T2-D',actualMinutes=20)) # 订正不能写成全题新的独立。
    n=finish(n,'T2-D',25,'T2-D',actualMinutes=20,wholeRangeIndependent=False,
        helpThisAttempt=True,lastHelpDay=25,helpEvidenceRef='TEST_ONLY/真实补救帮助')
    assert n['submissionHistory'][0]==original and n['claims'][0]==original_claim
    final=n['submissionHistory'][-1]
    assert final['totalAttemptMinutes']==46 and not final['firstIndependentPassed']
    n['dayReadiness']['25']['noBlockingDebt']=True
    n=m.reserve_practice('T2-D',27,n,request('T2-D','retention',('T2-D','T2-D'),'valid-retention',n))
    assert n['claims'][-1]['minutes']==46
    n=finish(n,'T2-D',27,'valid-retention',actualMinutes=46)
    assert n['submissionHistory'][-1]['retentionPassed']
    # 部分错误只接回错误输出，其他已正确原答仍保留引用。
    p=ready();p=m.reserve_practice('T2-E',25,p,request('T2-E'))
    subset=copy.deepcopy(wrong[:0])
    for i,o in enumerate(BANK['T2-E']['requiredOutputs']):
        subset.append(dict(requiredOutput=o,status='incorrect' if i==0 else 'correct',studentExcerpt='TEST_ONLY/原过程',reason='TEST_ONLY/逐项核对'))
    p=finish(p,'T2-E',25,wholeRangeCorrect=False,outputJudgements=subset)
    p=m.reserve_resume('T2-E',25,m.PAPER_POOLS[25],10,p,'TEST_ONLY/一项错误的补正与全题合核')
    assert p['claims'][-1]['remainingOutputs']==[BANK['T2-E']['requiredOutputs'][0]]

def test_resume_preserves_attempt_and_spent_time():
    j=ready();j=m.reserve_practice('T2-D',25,j,request('T2-D'))
    old_claim=j['claims'][-1]['claimId']
    j=m.record_result(j,dict(taskId='T2-D',actualDay=25,actualMinutes=10,evidenceRef='TEST_ONLY/原问仅做到部分',
        completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['TEST_ONLY/其他原问及反馈']))
    j=m.reserve_resume('T2-D',27,m.PAPER_POOLS[27],26,j,'TEST_ONLY/真实净剩返回')
    assert j['claims'][-1]['attemptId']=='T2-D' and j['claims'][-1]['claimId']!=old_claim
    payload=m.practice_view('T2-D',j,'T2-D')['studentPayload']
    assert payload['phase']=='resume'
    # 跨日新claim即便尚未计时，仍只能续同一原答，不能重置为独立。
    reject(lambda:finish(j,'T2-D',27,'T2-D'))
    j=finish(j,'T2-D',27,'T2-D',wholeRangeIndependent=False)
    r=j['submissionHistory'][-1]
    assert r['totalAttemptMinutes']==36 and not r['firstIndependentPassed']
    n=m.reserve_practice('T2-D',28,j,request('T2-D','retention',('T2-D','T2-D'),'D28-retention',j))
    assert n['claims'][-1]['minutes']==36

def test_estimate_overrun_and_required_priority():
    j=retained();r=request('T3-J','transfer',('T2-D','T2-D-D27'),'J',j)
    reject(lambda:m.reserve_practice('T3-J',28,j,dict(r,actualCompleteMinutesEstimate=51)))
    p=copy.deepcopy(j);p['dayReadiness']['28']['requiredPaperRepairComplete']=False
    reject(lambda:m.reserve_practice('T3-J',28,p,r))
    n=m.reserve_practice('T3-J',28,j,r)
    n=m.reserve_practice('T3-K',28,n,request('T3-K','transfer',('T2-E','T2-E-D27'),'K',n))
    n=finish(n,'T3-J',28,'J',actualMinutes=30)
    assert m.check_journal(n) and m.remaining(m.PAPER_POOLS[28],n)==-4
    reject(lambda:m.practice_view('T3-K',n,'K'))
    p=first_done();p['submissionHistory'][0].update(actualMinutes=40,totalAttemptMinutes=40)
    p=m.reserve_practice('T2-D',27,p,request('T2-D','retention',('T2-D','T2-D'),'slow',p))
    assert p['claims'][-1]['minutes']==40
    reject(lambda:m.reserve_practice('T2-E',27,p,request('T2-E','retention',('T2-E','T2-E'),'no-room',p)))

def test_latest_actual_source_and_same_day_partial():
    j=retained()
    identity=request('T3-K','transfer',('T2-E','T2-E-D27'),'K-pending',j)
    j=m.reserve_practice('T3-K',28,j,identity)
    j=m.reserve_practice('T2-E',28,j,request('T2-E','retention',('T2-E','T2-E-D27'),'later-E',j))
    # 仅新预留不代表发生新帮助或失败，已有通过来源此时仍有效。
    assert m.practice_view('T3-K',j,'K-pending')['studentPayload']['phase']=='independent'
    j=m.record_result(j,dict(taskId='T2-E',attemptId='later-E',actualDay=28,actualMinutes=5,
        evidenceRef='TEST_ONLY/后来真实部分提交',completedWholeRange=False,feedbackCompleted=False,
        remainingOutputs=['TEST_ONLY/后来attempt的未交原问']))
    reject(lambda:m.validate_practice_source(BANK['T3-K'],28,j,identity))
    reject(lambda:m.practice_view('T3-K',j,'K-pending'))
    p=ready();p=m.reserve_practice('T2-D',25,p,request('T2-D'))
    p=m.record_result(p,dict(taskId='T2-D',actualDay=25,actualMinutes=10,evidenceRef='TEST_ONLY/明确停笔部分提交',
        completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['TEST_ONLY/其他原问']))
    assert m.practice_view('T2-D',p)['studentPayload']['phase']=='resume'
    reject(lambda:finish(p,'T2-D',25))
    p=finish(p,'T2-D',25,wholeRangeIndependent=False)
    assert not p['submissionHistory'][-1]['firstIndependentPassed']
    # 多张照片在同一次完整提交由同一studentOriginalWorkRef引用；未记partial，不误伤正常独立。
    p=ready();p=m.reserve_practice('T2-D',25,p,request('T2-D'))
    p=finish(p,'T2-D',25,studentOriginalWorkRef='TEST_ONLY/一次完整提交含照片1及照片2',
        outputJudgements=[dict(requiredOutput=o,status='correct',studentExcerpt='TEST_ONLY/正确异解原过程',reason='TEST_ONLY/逐项数学核对成立')
            for o in BANK['T2-D']['requiredOutputs']])
    assert p['submissionHistory'][-1]['firstIndependentPassed']

def test_explicit_self_composed_debt_until_same_attempt_rebuilt():
    j=ready()
    for dep in BANK['T1-A']['prerequisites']:old.prior(j,dep)
    j=m.reserve_practice('T2-E',25,j,request('T2-E'))
    wrong=[dict(requiredOutput=o,status='unclear',studentExcerpt='TEST_ONLY/原答不清',reason='TEST_ONLY/须真实纠正')
        for o in BANK['T2-E']['requiredOutputs']]
    j=finish(j,'T2-E',25,wholeRangeCorrect=False,outputJudgements=wrong)
    assert j['dayReadiness']['25']['noBlockingDebt'] and m.unresolved_started_debt(25,j)
    reject(lambda:m.reserve_practice('T1-A',25,j,request('T1-A')))
    n=m.reserve_resume('T2-E',25,m.PAPER_POOLS[25],10,j,'TEST_ONLY/必要订正10')
    # 缺字段的旧式提交不推断为新错，但也不能抹掉此前明确错/不清。
    n=m.record_result(n,dict(taskId='T2-E',actualDay=25,actualMinutes=10,
        evidenceRef='TEST_ONLY/本次仅保存提交事实',completedWholeRange=True,feedbackCompleted=True))
    assert m.unresolved_started_debt(25,n)
    n=m.reserve_resume('T2-E',25,m.PAPER_POOLS[25],5,n,'TEST_ONLY/真正正确重建与反馈5')
    n=finish(n,'T2-E',25,actualMinutes=5,wholeRangeIndependent=False)
    assert not m.unresolved_started_debt(25,n)
    assert n['submissionHistory'][-1]['totalAttemptMinutes']==39
    # 旧式完整记录缺wholeRangeCorrect等字段时只记未知，不自动诊断错误。
    p=ready();p=m.reserve_practice('T2-E',25,p,request('T2-E'))
    p=m.record_result(p,dict(taskId='T2-E',actualDay=25,actualMinutes=24,
        evidenceRef='TEST_ONLY/旧式完整未知对错',completedWholeRange=True,feedbackCompleted=True))
    assert not m.unresolved_started_debt(25,p)

def test_original_t2_regressions():
    for fn in (old.test_windows,old.test_real_gate,old.test_overrun,old.test_same_day_resume,
        old.test_required_priority,old.test_training_identity,old.test_practice,old.test_interrupted_paper_identity,
        old.test_delivery_rechecks_and_partial_recovery,old.test_common_preparation_five_hour,old.test_no_real_write):fn()

if __name__=='__main__':
    watched=[m.JOURNAL,m.EVIDENCE,ROOT/'学习记录/系统状态.json']
    before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in watched}
    for fn in (test_three_day_whole_cycle,test_ambiguous_and_wrong_identity,test_cross_day_help_and_unfinished,
        test_assisted_and_partial_are_not_independent,test_transfer_source_and_exposure,
        test_wrong_source_needs_real_same_attempt_correction,test_resume_preserves_attempt_and_spent_time,
        test_estimate_overrun_and_required_priority,test_latest_actual_source_and_same_day_partial,
        test_explicit_self_composed_debt_until_same_attempt_rebuilt,test_original_t2_regressions):
        fn();checks.append(fn.__name__)
    assert before=={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in watched}
    print(json.dumps(dict(passed=True,groups=len(checks),checks=checks,realJournalsUnchanged=True,
        scope='T3运行定向内存测试，不是学习事实或全批总验收'),ensure_ascii=False,indent=2))
