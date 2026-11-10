"""EV5深审R2及跨日帮助正例；只用纯内存，不写真实学习账。"""
from pathlib import Path
import copy, hashlib, importlib.util, json, sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[4]
HERE=Path(__file__).resolve().parent
B='资料/教学备课母本/N1训练与补救/'


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def run():
    s=module('r2_s2',ROOT/(B+'S2训练执行.py'));audit=module('r2_fixture',HERE/'独立反例.py')
    watched=[B+'S2实际占用账.json',B+'S2训练实证.json','学习记录/系统状态.json','学习记录/学习事件记录.md']
    sha=lambda rel:hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()
    before={p:sha(p) for p in watched};checks=[]
    def check(name,value):
        if not value:raise AssertionError(name)
        checks.append(name)
    def refuses(name,action):
        try:action()
        except (ValueError,AssertionError,KeyError):checks.append(name);return
        raise AssertionError('未拒绝：'+name)
    j,paper=audit.paper_fixture(s);rid=paper['rangeIds'][0]
    idx=s.read(s.OUT/'训练执行索引.json');m=next(m for t in idx['types'] for m in t['sequence'] if m['rangeId']==rid)
    req=dict(taskId='R2-TEST_ONLY-required',sourceEventId=paper['id'],rangeId=rid,remainingOutputs=['本次仅修复原答中遗漏的局部结论'],
        evidenceRef='R2-TEST_ONLY-actual-gap',teacherMaterial=m['answer'],explanationMinutes=2,independentAndFeedbackMinutes=3)
    j=s.reserve_required_paper_repair(25,j,req);c=j['claims'][-1]
    def record(claim,correct=True,**changes):
        r=dict(taskId=claim['taskId'],claimId=claim['claimId'],attemptId=claim['attemptId'],actualDay=s.resource_day(claim['resourceId']),
            actualMinutes=claim['minutes'],evidenceRef='R2-TEST_ONLY-answer-'+claim['claimId'],studentOriginalWorkRef='R2-TEST_ONLY-original',
            completedWholeRange=True,feedbackCompleted=True,wholeRangeCorrect=correct,wholeRangeIndependent=True,
            feedbackEvidenceRef='R2-TEST_ONLY-feedback',allRequiredOutputsChecked=True,allOriginalRequirementsAccountedFor=False,
            outputJudgements=[dict(requiredOutput=o,status='correct' if correct else 'incorrect',studentExcerpt='R2-TEST_ONLY实际原答',reason='R2-TEST_ONLY实际核对') for o in claim['repairRequiredOutputs']],
            retentionPassed=True,transferPassed=True)
        r.update(changes);return r
    def reviewed(journal,record=None):
        out=copy.deepcopy(journal);r=record or out['submissionHistory'][-1]
        out['dayReadiness']['25'].update(requiredPaperRepairComplete=True,requiredPaperRepairEvidenceRef='R2-TEST_ONLY-review',
            requiredPaperRepairReview=dict(sourcePaperEventId=paper['id'],submissionEvidenceRef='深审内存-真实交卷',reviewEvidenceRef='R2-TEST_ONLY-review',
                requiredItems=[dict(rangeId=rid,evidenceRef=r['evidenceRef'],claimTaskId=req['taskId'])]))
        return out
    correct=reviewed(s.record_result(j,record(c)));cr=correct['submissionHistory'][-1]
    check('局部必要修复正确后可清本次债而非整个原问掌握',s.paper_repair_cleared(25,correct) and not s.unresolved_started_debt(25,correct)
        and cr['completedRequestedRepair'] and cr['completionScope']=='required-paper-repair-only' and cr['notRangeMasteryEvidence']
        and not s.parent_range_correct(correct,rid,'R2-TEST_ONLY-no-formal-source',25)
        and not any(cr[k] for k in ('wholeRangeIndependent','retentionPassed','transferPassed')))
    original=next(e['id'] for e in s.EVENTS.values() if e['kind']=='question' and not s.complete(j,e['id']))
    fake_origin=copy.deepcopy(j);fake_origin['claims'][-1]['originEventId']=original
    fake_origin=s.record_result(fake_origin,record(fake_origin['claims'][-1]))
    check('局部修复即使遗留origin指向完整原问也不能授原事件完成',not s.complete(fake_origin,original))
    paper_origin=copy.deepcopy(j);paper_origin['claims'][-1]['originEventId']=paper['id']
    paper_origin['paperMainUsage'][paper['id']]['completedWholeRange']=False
    paper_origin=s.record_result(paper_origin,record(paper_origin['claims'][-1]))
    check('局部修复不能以origin纸卷补足标准180整卷完成',not s.complete(paper_origin,paper['id']))
    wrong=reviewed(s.record_result(j,record(c,False)));wr=copy.deepcopy(wrong['submissionHistory'][-1])
    check('必要补救交全反馈完仍错保原答实耗与债',wr['actualMinutes']==5 and wr['studentOriginalWorkRef']=='R2-TEST_ONLY-original'
        and not wr['wholeRangeCorrect'] and s.used(s.PAPER_POOLS[25],wrong)==5 and s.unresolved_started_debt(25,wrong)
        and not s.paper_repair_cleared(25,wrong) and not s.paper_optional_ready(25,wrong))
    for name,changes in [('判断缺项',dict(outputJudgements=[])),('字迹不清',dict(outputJudgements=[dict(requiredOutput=c['repairRequiredOutputs'][0],status='unknown',reason='待澄清')])),
            ('反馈缺证据',dict(feedbackEvidenceRef='')),('原答缺证据',dict(studentOriginalWorkRef='')),('仅自报全部核对',dict(outputJudgements=[]))]:
        out=reviewed(s.record_result(j,record(c,**changes)))
        check('必要修复'+name+'不能清债',s.unresolved_started_debt(25,out) and not s.paper_repair_cleared(25,out))
    omitted=copy.deepcopy(wrong);omitted['dayReadiness']['25']['requiredPaperRepairReview'].update(requiredItems=[],noRequiredRepairNeeded=True)
    check('错误实际补救不能被空requiredItems掩盖',not s.paper_repair_cleared(25,omitted))
    fixed=s.reserve_resume(req['taskId'],25,s.PAPER_POOLS[25],3,wrong,'R2-TEST_ONLY-same-day-correction');nc=fixed['claims'][-1]
    check('committed仍错同任务可另取真实必要槽且不要求无债',nc['attemptId']==c['attemptId'] and nc['claimId']!=c['claimId']
        and nc['purpose']=='required-paper-repair' and s.used(s.PAPER_POOLS[25],fixed)==8)
    fixed=reviewed(s.record_result(fixed,record(nc)));fr=copy.deepcopy(fixed['submissionHistory'][-1])
    check('实际同attempt正确订正保旧错答计5加3才清债',fixed['submissionHistory'][0]==wr and fr['totalAttemptMinutes']==8
        and s.paper_repair_cleared(25,fixed) and not s.unresolved_started_debt(25,fixed))
    stale_review=reviewed(fixed,wr)
    check('最新正确之后旧审阅凭据不能冒充本次读回',not s.paper_repair_cleared(25,stale_review))
    new_wrong=copy.deepcopy(fixed);later=copy.deepcopy(fr);later.update(evidenceRef='R2-TEST_ONLY-later-wrong',wholeRangeCorrect=False,repairRangeCorrect=False)
    later['outputJudgements'][0]['status']='incorrect';new_wrong['submissionHistory'].append(later)
    check('旧正确不得遮住后来同任务错误',not s.paper_repair_cleared(25,new_wrong) and s.unresolved_started_debt(25,new_wrong))
    later_fixed=s.reserve_resume(req['taskId'],30,'D30-review_spare-01',4,wrong,'R2-TEST_ONLY-later-correction');lc=later_fixed['claims'][-1]
    later_fixed=reviewed(s.record_result(later_fixed,record(lc)))
    check('必要补救跨日实际订正保来源与5加4不混耗',later_fixed['submissionHistory'][-1]['sourcePaperEventId']==paper['id']
        and later_fixed['submissionHistory'][-1]['totalAttemptMinutes']==9 and not s.unresolved_started_debt(30,later_fixed)
        and s.paper_repair_cleared(25,later_fixed))
    refuses('已经正确的必要补救不重复占订正槽',lambda:s.reserve_resume(req['taskId'],30,'D30-review_spare-01',4,fixed,'R2-TEST_ONLY-duplicate'))
    tight=copy.deepcopy(wrong);tight['dayReadiness']['25']['windowMinutes']=255
    refuses('必要订正真实资源不足不派空槽',lambda:s.reserve_resume(req['taskId'],25,s.PAPER_POOLS[25],3,tight,'R2-TEST_ONLY-no-capacity'))

    # 主控R1保留：累计受助为真，跨日未新增帮助不必捏造今日help。
    hj,he=audit.fixture(s,'S2-D10');he['tasks']['S2-D10'].update(urgentEarlierCheck=True,urgentEvidenceRef='R2-TEST_ONLY-early')
    hj['dayReadiness']['24'].update(requiredTasksAndFeedbackComplete=True,dayEndEvidenceRef='R2-TEST_ONLY-day-end')
    hj=s.reserve_selection(24,he,hj);hc=hj['claims'][-1]
    hr=audit.answer(s,hc,actualMinutes=2,completedWholeRange=False,feedbackCompleted=False,wholeRangeIndependent=False,
        wholeRangeCorrect=False,remainingOutputs=s.retention_package(s.T4_TASKS['S2-D10'])['requiredOutputs'],
        helpThisAttempt=True,lastHelpDay=24,helpEvidenceRef='R2-TEST_ONLY-day24-help')
    hj=s.record_result(hj,hr);hj=s.reserve_resume('S2-D10',30,'D30-review_spare-01',5,hj,'R2-TEST_ONLY-day30-resume');hc=hj['claims'][-1]
    same_help=audit.answer(s,hc,actualMinutes=5,wholeRangeIndependent=False,helpThisAttempt=True,lastHelpDay=24,helpEvidenceRef='R2-TEST_ONLY-day24-help')
    resumed=s.record_result(hj,same_help);rr=resumed['submissionHistory'][-1]
    check('D24受助2后D30无新帮助可保原助史完成且不授独立保持',rr['helpThisAttempt'] and rr['lastHelpDay']==24
        and rr['totalAttemptMinutes']==7 and not rr['wholeRangeIndependent'] and not rr['completeRetentionPassed'])
    refuses('同attempt累计帮助日不得倒退',lambda:s.record_result(hj,dict(same_help,lastHelpDay=23)))
    refuses('帮助日不得在本次实际日之后',lambda:s.record_result(hj,dict(same_help,lastHelpDay=31)))
    refuses('主控R1帮助False加实际帮助凭据仍拒绝',lambda:s.record_result(hj,dict(same_help,helpThisAttempt=False)))
    fj,_=audit.fixture(s,'S2-M04')
    fj['dayReadiness']['6'].update(t4PriorityRetentionDeferred=True,t4PriorityRetentionDeferredEvidenceRef='R2-TEST_ONLY-real-default-unavailable')
    def add_prior(journal,eid):
        event=s.EVENTS[eid]
        if not s.complete(journal,eid):journal['actualCompletions'].append(dict(eventId=eid,actualDay=min(6,event['day']),actualMinutes=event['minutes'],
            completedWholeRange=True,feedbackCompleted=True,evidenceRef='R2-TEST_ONLY-prior-'+eid))
    for eid in ('D08-question-02','D11-question-05'):
        for dep in set(s.EVENTS[eid].get('knowledgePrerequisiteEventIds',[])+s.EVENTS[eid].get('budgetDependsOnEventIds',[])):add_prior(fj,dep)
    forwarded=s.reserve_forward(6,fj)
    check('无真实债正常D6前移仍完整18加8一次锁定',sum(c['minutes'] for c in forwarded['claims'])==26)
    forward_debt=copy.deepcopy(fj);forward_debt['baselineUsage']['D06-question-01']=dict(actualDay=6,actualMinutes=1,
        evidenceRef='R2-TEST_ONLY-real-main-gap',completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['原必要原问未完成'])
    check('前移旧ready口头无债不能覆盖真实未完',s.unresolved_started_debt(6,forward_debt))
    refuses('存在另一真实原位断点时可选前移不再占26',lambda:s.reserve_forward(6,forward_debt))
    live=copy.deepcopy(fj);live['claims'].append(dict(taskId='R2-TEST_ONLY-live',rangeId='R2-TEST_ONLY-live',phase='repair-package',
        resourceId='D06-repair-01',minutes=1,actualMinutes=1,status='in_progress',evidenceRef='R2-TEST_ONLY-started'))
    refuses('仅旧claim保存的已开始任务也阻止新前移',lambda:s.reserve_forward(6,live))
    add_prior(fj,'D02-concept-02');add_prior(live,'D02-concept-02')
    request=dict(evidenceRef='R2-TEST_ONLY-practice-need',trainingNeed='完整实践需要',fullEstimateIncludesFeedback=True,actualCompleteMinutesEstimate=12)
    practice=s.reserve_practice('T1-A',6,fj,request)
    unknown=s.record_result(practice,dict(taskId='T1-A',actualDay=6,actualMinutes=2,evidenceRef='R2-TEST_ONLY-unknown-help-partial',
        completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['其他原问尚待交']))
    check('帮助身份未知的旧partial可照存但不授独立保持',unknown['submissionHistory'][-1]['actualMinutes']==2
        and not unknown['submissionHistory'][-1]['firstIndependentPassed'] and not unknown['submissionHistory'][-1]['retentionPassed'])
    refuses('自编额外训练也先处理其他已开始claim',lambda:s.reserve_practice('T1-A',6,live,request))
    dj,_=audit.fixture(s);route=s.CAPACITY['displacementRoutes'][0];eid=route['displacedEventId']
    dj['notStartedEvidence']={eid:'R2-TEST_ONLY-original-unstarted'}
    for dep in set(s.EVENTS[eid].get('knowledgePrerequisiteEventIds',[])+s.EVENTS[eid].get('budgetDependsOnEventIds',[])):add_prior(dj,dep)
    debt_event=next(e['id'] for e in s.EVENTS.values() if e['day']==26 and e['kind']=='question' and e['id']!=eid)
    dj['baselineUsage'][debt_event]=dict(actualDay=26,actualMinutes=1,evidenceRef='R2-TEST_ONLY-required-gap',
        completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['当前真实必要补救缺口'])
    displaced=s.reserve_displacement(route['routeId'],dj,20)
    check('必要补救置换不反要求无债且先锁完整返回25',s.unresolved_started_debt(26,displaced)
        and any(c['taskId']=='return-'+eid and c['minutes']==25 for c in displaced['claims'])
        and any(c['taskId']=='repair-for-'+eid and c['minutes']==20 for c in displaced['claims']))
    prerequisite='D05-concept-02';add_prior(fj,prerequisite)
    source=next(r for r in fj['actualCompletions'] if r['eventId']==prerequisite)
    latest_wrong=copy.deepcopy(fj);bad=dict(source,actualDay=6,evidenceRef='R2-TEST_ONLY-latest-prerequisite-wrong',wholeRangeCorrect=False)
    latest_wrong['submissionHistory'].append(bad)
    check('前置较新完整错答不被旧完成覆盖且发生事实保留',not s.complete(latest_wrong,prerequisite)
        and s.occurred_complete(latest_wrong,prerequisite) and s.unresolved_started_debt(6,latest_wrong))
    refuses('较新明确错前置阻断正常前移消费者',lambda:s.reserve_forward(6,latest_wrong))
    for status in ('incorrect','missing','unknown','unclear'):
        gap=copy.deepcopy(fj);r=dict(source,actualDay=6,evidenceRef='R2-TEST_ONLY-latest-'+status,
            outputJudgements=[dict(requiredOutput='当前实际前置产物',status=status,reason='实际错漏或不清')]);r.pop('wholeRangeCorrect',None)
        gap['submissionHistory'].append(r)
        check('前置最新'+status+'即使缺wholeCorrect也必须保债',not s.complete(gap,prerequisite) and s.unresolved_started_debt(6,gap))
    legacy=copy.deepcopy(fj);legacy['actualCompletions']=[dict(source)]
    legacy['actualCompletions'][0].pop('wholeRangeCorrect',None)
    check('legacy无细判但有实际全交反馈不凭空诊断错',s.complete(legacy,prerequisite) and not s.unresolved_started_debt(6,legacy))
    unknown_after=copy.deepcopy(latest_wrong);u=dict(source,actualDay=6,evidenceRef='R2-TEST_ONLY-later-no-math-judgement');u.pop('wholeRangeCorrect',None)
    unknown_after['submissionHistory'].append(u)
    check('已有明确错不能靠后来仅完成标志清债',not s.complete(unknown_after,prerequisite) and s.unresolved_started_debt(6,unknown_after))
    rebuilt=dict(source,actualDay=6,evidenceRef='R2-TEST_ONLY-actually-rebuilt',wholeRangeCorrect=True,allRequiredOutputsChecked=True,
        studentOriginalWorkRef='R2-TEST_ONLY-current-concept-original',feedbackEvidenceRef='R2-TEST_ONLY-current-concept-feedback',
        outputJudgements=[dict(requiredOutput='当前实际前置产物',status='correct',studentExcerpt='实际正确订正',reason='逐项核对')])
    recovered=copy.deepcopy(latest_wrong);recovered['submissionHistory'].append(rebuilt)
    check('最新真实正确重建恢复前置而旧错不删除',s.complete(recovered,prerequisite) and not s.unresolved_started_debt(6,recovered)
        and recovered['submissionHistory'][0]['wholeRangeCorrect'] is False and len(s.reserve_forward(6,recovered)['claims'])==2)
    pj=copy.deepcopy(fj);wrong_practice=dict(source,eventId='D02-concept-02',actualDay=6,evidenceRef='R2-TEST_ONLY-practice-latest-wrong',wholeRangeCorrect=False)
    pj['submissionHistory'].append(wrong_practice)
    refuses('自编实际前置消费者也不能沿用旧正确',lambda:s.reserve_practice('T1-A',6,pj,request))

    baseline_eid='D06-question-01'
    baseline_bad=dict(eventId=baseline_eid,actualDay=6,actualMinutes=1,timingBasis='timer',evidenceRef='R2-TEST_ONLY-baseline-wrong',
        completedWholeRange=True,feedbackCompleted=True,wholeRangeCorrect=False,allRequiredOutputsChecked=True,
        studentOriginalWorkRef='R2-TEST_ONLY-original-wrong',feedbackEvidenceRef='R2-TEST_ONLY-original-feedback')
    bj=s.record_baseline(fj,baseline_bad);saving=s.baseline_delta(6,bj)
    check('全交反馈仍错首教保债和真实1分钟不撤销已发生',not s.complete(bj,baseline_eid) and s.occurred_complete(bj,baseline_eid)
        and s.unresolved_started_debt(6,bj) and bj['baselineUsage'][baseline_eid]['actualMinutes']==1
        and next(e for e in s.day_view(6,bj)['events'] if e['id']==baseline_eid)['alreadyActuallyCompleted'])
    bj['dayReadiness']['6']['noBlockingDebt']=False
    correction=s.reserve_resume(baseline_eid,6,'S2-D06-headroom',3,bj,'R2-TEST_ONLY-baseline-necessary-correction');bc=correction['claims'][-1]
    check('完整错首教可同日另锁真实净剩3而不强迫写无债',bc['baselineCorrection'] and bc['priorActualMinutes']==1 and bc['minutes']==3)
    br=dict(taskId=baseline_eid,claimId=bc['claimId'],attemptId=bc['attemptId'],actualDay=6,actualMinutes=3,evidenceRef='R2-TEST_ONLY-baseline-corrected',
        completedWholeRange=True,feedbackCompleted=True,wholeRangeCorrect=True,allRequiredOutputsChecked=True,
        studentOriginalWorkRef='R2-TEST_ONLY-corrected-original',feedbackEvidenceRef='R2-TEST_ONLY-corrected-feedback',
        outputJudgements=[dict(requiredOutput=o,status='correct',studentExcerpt='完整正确重建',reason='逐项核实')
            for o in [s.CURRENT_RANGE_OUTPUTS[s.EVENTS[baseline_eid]['rangeIds'][0]]]])
    for missing in ('studentOriginalWorkRef','feedbackEvidenceRef','allRequiredOutputsChecked'):
        weak=dict(br);weak.pop(missing)
        saved=s.record_result(correction,weak)
        check('已知错订正缺'+missing+'保存实耗但不清债',not s.complete(saved,baseline_eid) and s.event_unresolved(saved,baseline_eid)
            and saved['submissionHistory'][-1]['actualMinutes']==3)
    wrong_scope=dict(br,outputJudgements=[dict(requiredOutput='不相干的一条首式',status='correct',studentExcerpt='只成立首式',reason='局部成立')])
    saved=s.record_result(correction,wrong_scope)
    check('已知错不能由任意一项correct和全范围布尔清债',s.event_unresolved(saved,baseline_eid) and not s.complete(saved,baseline_eid))
    wrong_source=dict(br,requiredOutputsFromSource='不是当前原问所求')
    check('若另给source所求必须与真实当前粒度一致',not s.complete(s.record_result(correction,wrong_source),baseline_eid))
    duplicate=dict(br,outputJudgements=br['outputJudgements']*2)
    check('真实原问所求重复判断不能冒充全集',not s.complete(s.record_result(correction,duplicate),baseline_eid))
    correction=s.record_result(correction,br)
    check('原位实际1加订正3后恢复前置只扣净剩且不重复原预算',s.complete(correction,baseline_eid) and not s.unresolved_started_debt(6,correction)
        and s.baseline_delta(6,correction)==saving and s.used('S2-D06-headroom',correction)==3
        and correction['baselineUsage'][baseline_eid]['wholeRangeCorrect'] is False)
    history=s.record_baseline(bj,dict(baseline_bad,actualMinutes=2,evidenceRef='R2-TEST_ONLY-baseline-only-completion',wholeRangeCorrect=None))
    check('原位更新保旧错误历史且未作正确判断不清债',history['baselineUsageHistory'][0]['wholeRangeCorrect'] is False
        and s.event_unresolved(history,baseline_eid) and not s.complete(history,baseline_eid))
    history=s.record_baseline(history,dict(baseline_bad,actualMinutes=3,evidenceRef='R2-TEST_ONLY-baseline-full-rebuilt',wholeRangeCorrect=True,
        outputJudgements=br['outputJudgements']))
    check('原位后续真实完整正确核验可恢复资格且保旧史',s.complete(history,baseline_eid) and len(history['baselineUsageHistory'])==2)
    partial_original=dict(eventId='D02-question-03',actualDay=2,actualMinutes=2,timingBasis='timer',evidenceRef='R2-TEST_ONLY-baseline-real-partial',
        completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['原问实际净剩'],remainingMinutesEstimate=5)
    needed=s.record_baseline(fj,partial_original);needed['dayReadiness']['6']['noBlockingDebt']=False
    needed=s.reserve_resume('D02-question-03',6,'S2-D06-headroom',5,needed,'R2-TEST_ONLY-needed-real-resume')
    check('原位真实未完必要续做不被自身noBlockingDebtFalse锁死',needed['claims'][-1]['purpose']=='baseline-resume' and needed['claims'][-1]['minutes']==5)
    moved=s.reserve_forward(6,fj)
    for claim in list(moved['claims']):
        moved=s.record_result(moved,dict(taskId=claim['taskId'],actualDay=6,actualMinutes=claim['minutes'],evidenceRef='R2-TEST_ONLY-forwarded-'+claim['taskId'],
            completedWholeRange=True,feedbackCompleted=True,wholeRangeCorrect=True))
    moved_eid='D08-question-02';released=s.baseline(8,moved)
    moved['submissionHistory'].append(dict(eventId=moved_eid,actualDay=7,actualMinutes=1,evidenceRef='R2-TEST_ONLY-later-forwarded-wrong',
        completedWholeRange=True,feedbackCompleted=True,wholeRangeCorrect=False))
    check('前移后新错会失资格但不撤销已发生或重复收两问原位26分钟',not s.complete(moved,moved_eid) and s.early(moved,moved_eid)
        and s.baseline(8,moved)==released==s.BASE[8]-26)
    deep=audit.run_deep(ROOT)
    core=[x for x in deep['checks'] if x['name'].startswith(('深审01','深审02','深审03','深审04')) or x['name']=='新增深审所有场景均未写真实学习账']
    check('委派内原全链深审10项及新增跨日正例保留通过',len(core)>=10 and all(x['passed'] for x in core))
    # 统一共享适配只改历史两个正例的内存所求，不写旧文件，也不改变生产判定。
    adapter=module('r2_shared_fixture_adapter',HERE/'旧夹具契约适配.py')
    t4=adapter.training_module(ROOT,'r2_legacy_t4').run(ROOT)
    check('T4原123项用真实前问所求替换历史占位后通过',t4['passed'] and t4['checks']==123)
    independent=module('r2_legacy_independent',ROOT/'方案/系统维护/整理记录/20261109-T4-适配与可靠交付/独立反例.py').run(ROOT)
    check('原T4独立56项全部通过',independent['passed'] and independent['count']==56)
    ev5=module('r2_legacy_ev5',HERE/'运行回归.py').run()
    check('EV5现行原112项及后续补充按真实所求合法正例回放通过',ev5['passed'] and ev5['checks']>=112)
    adaptation=t4['fixtureContractAdaptation']
    check('历史测试文件只在内存修正占位未写入原文',adaptation['historicalFileUnchanged']
        and sha(adaptation['oldFile'])==adaptation['originalSHA256'] and adaptation['notRawHistoricalScriptPass'])
    check('本次不写真实学习账及状态事件',before=={p:sha(p) for p in watched})
    return dict(passed=True,count=len(checks),checks=checks,onlyMemoryFixtures=True,learningRecordWritten=False,
        sourceSHA256={B+'S2训练执行.py':sha(B+'S2训练执行.py')},watchedSHA256=before,
        deep=deep,legacyT4=t4,legacyIndependent=independent,legacyEV5=ev5,
        legacyFixtureNormalization=adaptation)


if __name__=='__main__':
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8',errors='backslashreplace')
    result=run();(HERE/'必要修复回归.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(passed=result['passed'],count=result['count'],sourceSHA256=result['sourceSHA256']),ensure_ascii=False,indent=2))
