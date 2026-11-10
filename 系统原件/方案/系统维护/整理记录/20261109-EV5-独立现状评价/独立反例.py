"""EV5 限定独审：自己构造正常与失败场景，只用内存；不写学习账。"""
from pathlib import Path
import copy, hashlib, importlib.util, json, sys
from unittest.mock import patch
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
B = '资料/教学备课母本/N1训练与补救/'

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def fixture(s, task_id='S2-A01'):
    t = (s.ORDINARY_TASKS | s.T4_TASKS)[task_id]
    j = dict(claims=[], actualCompletions=[], submissionHistory=[], partialWork=[],
             displacements=[], baselineUsage={}, paperMainUsage={}, dayReadiness={})
    for d in range(1, 31):
        j['dayReadiness'][str(d)] = dict(windowMinutes=300, baselineTasksOnTrack=True,
            noBlockingDebt=True, higherPriorityNeedsChecked=True, evidenceRef='独审内存-日状态')
    parents = [ev['id'] for rid in t.get('withinParentPrerequisiteRangeIds',[]) for ev in s.EVENTS.values()
               if ev['kind']=='question' and rid in ev.get('rangeIds',[])]
    for eid in t['prerequisites'] + parents + [t['taughtSourceEventId']]:
        e = s.EVENTS[eid]
        j['actualCompletions'].append(dict(eventId=eid, actualDay=e['day'], actualMinutes=e['minutes'],
            rangeId=t['rangeId'] if eid == t['taughtSourceEventId'] else eid,
            completedWholeRange=True, feedbackCompleted=True, wholeRangeCorrect=True,
            evidenceRef='独审内存-来源-'+eid, studentOriginalWorkRef='独审内存-原答-'+eid,
            feedbackEvidenceRef='独审内存-反馈-'+eid, allRequiredOutputsChecked=True))
    src = j['actualCompletions'][-1]
    if t.get('t4PriorityPackage'):
        src.update(allAttemptHelpAccountedFor=True,helpThisAttempt=False,allOriginalRequirementsAccountedFor=True,
            outputJudgements=[dict(requiredOutput=o,status='correct',studentExcerpt='独审内存-真实全项原答',reason='独审内存-核算')
                              for o in s.retention_package(t)['requiredOutputs']])
    a = dict(formalComplete=True, allPrerequisitesActuallyReady=True, needsFullWithdrawalCheck=True,
        fullEstimateIncludesFeedback=True, evidenceRef='独审内存-确需回访', lastTaughtDay=src['actualDay'],
        lastHelpDay=src['actualDay'], sourceEvidenceRef=src['evidenceRef'],
        helpEvidenceRef=src['feedbackEvidenceRef'], actualCompleteMinutesEstimate=t['plannedMinutes'])
    return j, dict(tasks={task_id:a})

def answer(s, c, **updates):
    t = (s.ORDINARY_TASKS | s.T4_TASKS)[c['taskId']]
    outputs=s.retention_package(t)['requiredOutputs'] if t.get('t4PriorityPackage') else [t['completeRequiredOutputs']]
    r = dict(taskId=c['taskId'], claimId=c['claimId'], attemptId=c['attemptId'],
        actualDay=s.resource_day(c['resourceId']), actualMinutes=c['minutes'],
        evidenceRef='独审内存-答-'+c['claimId'], studentOriginalWorkRef='独审内存-真实原答',
        completedWholeRange=True, feedbackCompleted=True, feedbackEvidenceRef='独审内存-真实反馈',
        allAttemptHelpAccountedFor=True, helpThisAttempt=False,
        allOriginalRequirementsAccountedFor=True, wholeRangeCorrect=True, wholeRangeIndependent=True,
        outputJudgements=[dict(requiredOutput=o, status='correct',
            studentExcerpt='独审内存-所求全部原答', reason='独审内存-逐式合法性已核') for o in outputs])
    r.update(updates); return r

def run(root=None):
    root = Path(root or ROOT)
    paths = [B+'S2实际占用账.json', B+'S2训练实证.json', '学习记录/系统状态.json', '学习记录/学习事件记录.md']
    sha = lambda p: hashlib.sha256((root/p).read_bytes()).hexdigest()
    before = {p:sha(p) for p in paths}
    s = module('ev5_independent_s2', root/(B+'S2训练执行.py'))
    n = module('ev5_independent_n1', root/'方案/课堂执行/N1发送负载核验.py')
    checks=[]
    def check(name, condition): checks.append(dict(name=name, passed=bool(condition)))
    def rejects(name, action):
        try: action()
        except (ValueError, KeyError, AssertionError): check(name, True)
        else: check(name, False)
    def inspect(payload, j):
        original=Path.read_text
        def reader(p,*a,**kw):
            if p.resolve()==s.JOURNAL.resolve():return json.dumps(j,ensure_ascii=False)
            return original(p,*a,**kw)
        with patch.object(Path,'read_text',reader):return n.inspect(payload)
    j,e=fixture(s);tid='S2-A01';t=s.ORDINARY_TASKS[tid]
    card=s.select(24,e,j);check('普通另一原问A01确有足额14分钟候选', card and card['minutes']==14)
    check('候选不是已占槽',not inspect(card['studentPayload'],j)['pass'])
    for whitespace in ('\n',' ','\r\n\t'):
        p={k:v for k,v in card['studentPayload'].items() if not k.startswith('s2')}
        p['request']+=whitespace
        check('全部绑定删除且追加空白仍拒绝 '+repr(whitespace),not inspect(p,j)['pass'])
    reserved=s.reserve_selection(24,e,j);c=reserved['claims'][-1]
    payload=s.retention_view(tid,reserved)['studentPayload']
    check('普通真实预留后当前完整负载可发',inspect(payload,reserved)['pass'])
    check('学生负载无教师答案或核对清单',set(payload)=={'questionIds','phase','text','request','s2TaskId','s2ClaimId','s2EvidenceFingerprint'} and t['teacherAnswer'] not in json.dumps(payload,ensure_ascii=False))
    for key in ('s2TaskId','s2ClaimId','s2EvidenceFingerprint'):
        p=copy.deepcopy(payload);del p[key]
        check('单缺身份拒绝 '+key,not inspect(p,reserved)['pass'])
    changed=copy.deepcopy(reserved);changed['claims'][-1]['status']='canceled'
    check('取消槽后旧负载不可重用',not inspect(payload,changed)['pass'])
    changed=copy.deepcopy(reserved);src=copy.deepcopy(j['actualCompletions'][-1]);src.update(actualDay=23,evidenceRef='独审内存-新错答',wholeRangeCorrect=False)
    changed['submissionHistory'].append(src)
    check('最新错误覆盖旧正确来源',not inspect(payload,changed)['pass'])
    changed=copy.deepcopy(j);changed['dayReadiness']['24']['windowMinutes']=180
    check('短窗不能挤出普通完整加练',s.select(24,e,changed) is None)
    changed=copy.deepcopy(reserved);eid='D24-question-04';ev=s.EVENTS[eid]
    changed['baselineUsage'][eid]=dict(actualDay=24,actualMinutes=ev['minutes']+61,evidenceRef='独审内存-超时',completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['原问未完'])
    check('发送前原主线实际超时拒绝',not inspect(payload,changed)['pass'])
    good=s.record_result(reserved,answer(s,c));g=good['submissionHistory'][-1]
    check('全问正确无助按真实来源授同题保持',g['retentionPassed'] and not g['transferPassed'] and not s.unresolved_started_debt(24,good))
    helped=s.record_result(reserved,answer(s,c,helpThisAttempt=True,lastHelpDay=24,helpEvidenceRef='独审内存-本次提示',retentionPassed=True))
    h=helped['submissionHistory'][-1]
    check('受助正确保存原答并关闭重建债但不授保持',h['helpThisAttempt'] and not h['wholeRangeIndependent'] and not h['retentionPassed'] and not s.unresolved_started_debt(24,helped))
    hidden=s.record_result(reserved,answer(s,c,lastHelpDay=24,helpEvidenceRef='独审内存-实际提示'))['submissionHistory'][-1]
    check('实际帮助引用不能被false隐藏',hidden['helpThisAttempt'] and not hidden['retentionPassed'])
    bad=answer(s,c,wholeRangeCorrect=False,retentionPassed=True,transferPassed=True,
        outputJudgements=[dict(requiredOutput=t['completeRequiredOutputs'],status='incorrect',studentExcerpt='独审内存-原错',reason='独审内存-两端符号错')])
    wrong=s.record_result(reserved,bad);w=wrong['submissionHistory'][-1]
    check('错误原答真实保留且矛盾自报不授能力',w['submittedOutcomeClaims']['retentionPassed'] and not w['wholeRangeIndependent'] and not w['retentionPassed'] and not w['transferPassed'])
    check('已全交但错误形成债并拦新选题',s.unresolved_started_debt(24,wrong) and s.select(24,e,wrong) is None)
    corrected=s.reserve_resume(tid,24,'D24-repair-01',6,wrong,'独审内存-订正槽');cc=corrected['claims'][-1]
    check('同attempt必要订正可真实发出',inspect(s.retention_view(tid,corrected)['studentPayload'],corrected)['pass'])
    corrected=s.record_result(corrected,answer(s,cc,actualMinutes=6));q=corrected['submissionHistory'][-1]
    check('订正保旧错与14加6实耗并清债不授新独立',corrected['submissionHistory'][0]==w and q['totalAttemptMinutes']==20 and q['attemptId']==w['attemptId'] and not q['wholeRangeIndependent'] and not q['retentionPassed'] and not s.unresolved_started_debt(24,corrected))
    later=copy.deepcopy(e);later['tasks'][tid].update(lastHelpDay=24,sourceEvidenceRef=q['evidenceRef'],helpEvidenceRef=q['feedbackEvidenceRef'])
    check('订正当日不能重开保持',s.select(24,later,corrected) is None)
    second=s.reserve_selection(30,later,corrected);sc=second['claims'][-1]
    check('跨最新反馈日的新保持独立attempt且保真实慢速20分钟',sc['attemptId']!=c['attemptId'] and sc['minutes']==20)
    check('新attempt完整正确可正常取得保持',s.record_result(second,answer(s,sc))['submissionHistory'][-1]['retentionPassed'])
    partial=s.record_result(reserved,answer(s,c,actualMinutes=4,completedWholeRange=False,feedbackCompleted=False,wholeRangeCorrect=False,
        wholeRangeIndependent=False,remainingOutputs=['斜渐近线完整方程及两端判断'],remainingMinutesEstimate=6,lastEstablishedStep='已算一端斜率',
        outputJudgements=[dict(requiredOutput=t['completeRequiredOutputs'],status='missing',reason='尚未交齐')]))
    pv=s.retention_view(tid,partial)
    check('同日部分保断点可续做',pv['continuationOnly'] and pv['lastEstablishedStep']=='已算一端斜率' and inspect(pv['studentPayload'],partial)['pass'])
    check('部分续做不可改为新独立',not inspect(dict(pv['studentPayload'],phase='independent'),partial)['pass'])
    finished=s.record_result(partial,answer(s,partial['claims'][-1],actualMinutes=10))
    check('同日累计10不重复4且不授新独立',finished['submissionHistory'][-1]['totalAttemptMinutes']==10 and not finished['submissionHistory'][-1]['retentionPassed'])
    resumed=s.reserve_resume(tid,30,'D30-review_spare-01',6,partial,'独审内存-跨日');rc=resumed['claims'][-1]
    check('跨日净剩新claim保同attempt可发送',rc['attemptId']==c['attemptId'] and rc['claimId']!=c['claimId'] and inspect(s.retention_view(tid,resumed)['studentPayload'],resumed)['pass'])
    done=s.record_result(resumed,answer(s,rc,actualMinutes=6));dr=done['submissionHistory'][-1]
    check('跨日4加6不混两天预算且不授新保持',dr['totalAttemptMinutes']==10 and not dr['retentionPassed'] and not s.unresolved_started_debt(30,done))
    blocked=copy.deepcopy(partial);blocked['baselineUsage']['D24-question-04']=dict(actualDay=24,actualMinutes=1,evidenceRef='独审内存-另项债',completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['另项原问'])
    rejects('续做也须让位于另一实际债',lambda:s.retention_view(tid,blocked))
    for purpose in ('baseline-resume','required-paper-repair','forward-whole'):
        generic=copy.deepcopy(j);generic['claims']=[dict(taskId='独审内存-'+purpose,rangeId='独审内存-原范围',phase=purpose,purpose=purpose,resourceId='D24-repair-01',minutes=5,status='reserved')]
        out=s.record_result(generic,dict(taskId='独审内存-'+purpose,actualDay=24,actualMinutes=5,evidenceRef='独审内存-原答',studentOriginalWorkRef='独审内存-真实原答',completedWholeRange=True,feedbackCompleted=True,wholeRangeIndependent=True,retentionPassed=True,transferPassed=True))['submissionHistory'][-1]
        check('原通用分支正常记录但不灌入保持 '+purpose,out['actualMinutes']==5 and out['studentOriginalWorkRef']=='独审内存-真实原答' and not out['wholeRangeIndependent'] and not out['retentionPassed'] and not out['transferPassed'])
    check('原首教净题独立入口仍兼容',n.inspect(dict(questionIds=[t['parentId']],phase='independent',text=s.student_text(t),attachments=[t['cleanQuestion']]))['pass'])
    # 提前保持必须真正做成；候选和预留不释放未来优先量。
    for tid,day,rid in [('S2-A17',19,'D19-repair-01'),('S2-F07',24,'D24-repair-01'),
                        ('S2-D10',24,'D24-repair-01'),('S2-V01',17,'S2-D17-headroom')]:
        ej,ee=fixture(s,tid);task=s.T4_TASKS[tid];late=task['t4PriorityDay']
        ee['tasks'][tid].update(urgentEarlierCheck=True,urgentEvidenceRef='独审内存-提前确需检查')
        ej['dayReadiness'][str(day)].update(requiredTasksAndFeedbackComplete=True,dayEndEvidenceRef='独审内存-必要讲练反馈实完')
        if tid=='S2-V01':
            event=s.EVENTS['D17-concept-01']
            saving=dict(eventId=event['id'],actualDay=17,actualMinutes=event['minutes']-11,timingBasis='timer',
                evidenceRef='独审内存-真实节余11',completedWholeRange=True,feedbackCompleted=True,
                allRequiredOutputsChecked=True,feedbackEvidenceRef='独审内存-实际反馈')
            no_saving=copy.deepcopy(ej)
            check('V01不足17真实余量不能提前',s.select(day,ee,no_saving) is None)
            ej=s.record_baseline(ej,saving)
        candidate=s.select(day,ee,ej)
        check(tid+'白名单真实完整容量可选',candidate and candidate['resourceId']==rid)
        er=s.reserve_selection(day,ee,ej);ec=er['claims'][-1]
        check(tid+'真实提前预留可发且尚不解除晚日',inspect(s.retention_view(tid,er)['studentPayload'],er)['pass'] and not s.early_retention_satisfied(task,late,er))
        noend=copy.deepcopy(er);noend['dayReadiness'][str(day)]['requiredTasksAndFeedbackComplete']=False
        check(tid+'最后发送重核必要反馈解除',not inspect(s.retention_view(tid,er)['studentPayload'],noend)['pass'])
        eg=s.record_result(er,answer(s,ec));check(tid+'真实提前完整正确才解晚日',s.early_retention_satisfied(task,late,eg))
        late_rid=task['preferredResourceId']
        check(tid+'仅释放本包晚日待占量且早日实耗仍扣',s.priority_hold(late_rid,er)-s.priority_hold(late_rid,eg)==task['plannedMinutes'] and s.spent(eg['claims'][-1])==ec['minutes'])
        assisted=s.record_result(er,answer(s,ec,helpThisAttempt=True,wholeRangeIndependent=False,lastHelpDay=day,helpEvidenceRef='独审内存-提前受助'))
        check(tid+'提前受助完整正确也不释放晚日',not s.early_retention_satisfied(task,late,assisted))
        for local in (dict(wholeRangeCorrect=False),dict(helpThisAttempt=True,helpEvidenceRef='独审内存-后续提示'),dict(completedWholeRange=False)):
            touched=copy.deepcopy(eg);touch=dict(rangeId=task['rangeId'],actualDay=day+1,actualMinutes=1,evidenceRef='独审内存-更新接触');touch.update(local)
            touched['submissionHistory'].append(touch)
            check(tid+'后续错助或局部恢复晚日 '+next(iter(local)),not s.early_retention_satisfied(task,late,touched))
        same=copy.deepcopy(ej);same['submissionHistory'].append(dict(rangeIds=[task['rangeId']],actualDay=day,evidenceRef='独审内存-当日局部帮助',helpThisAttempt=True))
        check(tid+'同日局部不能冒充跨日保持',s.select(day,ee,same) is None)
    dj,de=fixture(s,'S2-F07');other,oe=fixture(s,'S2-D10')
    dj['actualCompletions']+=other['actualCompletions'];de['tasks'].update(oe['tasks'])
    for a in de['tasks'].values():a.update(urgentEarlierCheck=True,urgentEvidenceRef='独审内存-提前需')
    dj['dayReadiness']['24'].update(requiredTasksAndFeedbackComplete=True,dayEndEvidenceRef='独审内存-日末')
    dj['claims'].append(dict(taskId='独审内存-必要补救',rangeId='独审内存-原断点',resourceId='D24-repair-01',
        phase='repair-package',minutes=21,status='committed',actualMinutes=21,evidenceRef='独审内存-补救实耗'))
    first_early=s.reserve_selection(24,de,dj)
    check('D24必要21加F07的23已占44余16不能再派D10的17',first_early['claims'][-1]['taskId']=='S2-F07' and s.remaining('D24-repair-01',first_early)==16 and s.select(24,de,first_early) is None)
    # 从实际首教卡批改，经公开纯函数桥接到原位账，再选普通保持。
    t1=module('ev5_independent_t1',root/'方案/课堂执行/T1课堂任务.py')
    first=t1.prepare('D17-question-03','M2-2016-Q09-WHOLE')
    first_record=dict(eventId=first['eventId'],rangeId=first['rangeId'],sourceFingerprint=first['sourceFingerprint'],
        requiredOutputsFromSource=first['requiredOutputs'],submissionEvidenceRef='独审内存-T1真实原答地址',
        studentOriginalWork='独审内存-完整推导和两端方程',allOriginalRequirementsAccountedFor=True,
        mathematicalReviewEvidence='独审内存-数学逐式核验',actualDay=first['day'],actualMinutes=first['minutes'],
        timingBasis='timer',completedWholeRange=True,feedbackCompleted=True,feedbackEvidenceRef='独审内存-T1真实反馈',
        allAttemptHelpAccountedFor=True,helpThisAttempt=False,
        outputJudgements=[dict(requiredOutput=first['requiredOutputs'],status='correct',studentExcerpt='独审内存-完整两端式子',reason='独审内存-条件核算')])
    check('普通首教卡提供真实转接契约',bool(first.get('baselineRecordContractTeacherOnly')))
    mapped=t1.baseline_record(first_record);fj,fe=fixture(s);fj['actualCompletions']=fj['actualCompletions'][:-1]
    fj=s.record_baseline(fj,mapped);fe['tasks']['S2-A01'].update(sourceEvidenceRef=mapped['evidenceRef'],helpEvidenceRef=mapped['feedbackEvidenceRef'])
    check('真实首教卡review桥接原位账到后续普通保持可运行',t1.review(first_record)['passed'] and s.select(24,fe,fj) is not None and mapped['studentOriginalWorkRef']==first_record['submissionEvidenceRef'])
    incorrect=copy.deepcopy(first_record);incorrect['outputJudgements'][0].update(status='incorrect',reason='独审内存-右端常数错');incorrect['nextCompleteHandoff']='回原题核右端常数'
    wrong_mapped=t1.baseline_record(incorrect);wj,we=fixture(s);wj['actualCompletions']=wj['actualCompletions'][:-1];wj=s.record_baseline(wj,wrong_mapped)
    check('review通过不等整问全对或可保持',t1.review(incorrect)['passed'] and not wrong_mapped['wholeRangeCorrect'] and s.select(24,fe,wj) is None)
    explicit=copy.deepcopy(first_record);explicit.update(helpThisAttempt=False,wholeRangeIndependent=True,lastHelpDay=first['day'],helpEvidenceRef='独审内存-本次实际提示')
    try:
        mapped_help=t1.baseline_record(explicit)
        help_ok=mapped_help['helpThisAttempt'] is True and mapped_help['wholeRangeIndependent'] is False
    except (ValueError,AssertionError):help_ok=True
    check('首教桥接不能隐藏当日实际帮助',help_ok)
    missing=copy.deepcopy(first_record);missing.pop('timingBasis')
    rejects('首教桥接缺真实计时依据拒绝',lambda:t1.baseline_record(missing))
    missing=copy.deepcopy(first_record);missing.pop('allAttemptHelpAccountedFor')
    rejects('首教桥接帮助未核清拒绝',lambda:t1.baseline_record(missing))
    rejects('正式0禁止写真实账',lambda:s.transact(lambda journal:journal))
    check('实际状态账证据字节均未改',before=={p:sha(p) for p in paths})
    return dict(passed=all(x['passed'] for x in checks),count=len(checks),checks=checks,
        failed=[x['name'] for x in checks if not x['passed']],onlyMemoryFixtures=True,learningRecordWritten=False,
        watchedSHA256=before,sourceSHA256={p:sha(p) for p in (B+'S2训练执行.py','方案/课堂执行/N1发送负载核验.py','方案/课堂执行/T1课堂任务.py')})

def paper_fixture(s, day=25):
    """从实际整卷接口构造已交卷、主块与恢复已完成的内存场景。"""
    j,_=fixture(s);j['actualCompletions']=[]
    paper=next(e for e in s.EVENTS.values() if e['day']==day and e['kind']=='paper')
    for eid in [s.COMMON_PREPARATION]+paper.get('knowledgePrerequisiteEventIds',[]):
        e=s.EVENTS[eid]
        j['actualCompletions'].append(dict(eventId=eid,actualDay=e['day'],actualMinutes=e['minutes'],
            evidenceRef='深审内存-前置-'+eid,completedWholeRange=True,feedbackCompleted=True,
            allRequiredOutputsChecked=True,feedbackEvidenceRef='深审内存-前置反馈'))
    for eid in s.PAPER_MAIN[day]+[f'D{day:02d}-buffer-02']:
        e=s.EVENTS[eid]
        record=dict(eventId=eid,actualDay=day,actualMinutes=e['minutes'],timingBasis='timer',
            evidenceRef='深审内存-主块-'+eid,completedWholeRange=True,feedbackCompleted=True,
            allRequiredOutputsChecked=True,feedbackEvidenceRef='深审内存-主块反馈')
        if e['kind']=='paper':record.update(continuousIndependent=True,independentMinutes=180,interruptions=[],
            continuousEvidenceRef='深审内存-连续180',submitted=True,submissionEvidenceRef='深审内存-真实交卷',unattemptedRangeIds=[])
        j=s.record_paper_main(j,record)
    return j,paper


def run_deep(root=None):
    """新增全链反例单独运行，不重跑此前84；每项以真实接口和合法对照取证。"""
    root=Path(root or ROOT)
    s=module('ev5_deep_s2',root/(B+'S2训练执行.py'))
    n=module('ev5_deep_n1',root/'方案/课堂执行/N1发送负载核验.py')
    watched=[B+'S2实际占用账.json',B+'S2训练实证.json','学习记录/系统状态.json','学习记录/学习事件记录.md']
    sha=lambda p:hashlib.sha256((root/p).read_bytes()).hexdigest()
    before={p:sha(p) for p in watched};checks=[]
    def check(name,value):checks.append(dict(name=name,passed=bool(value)))
    def refuses(action):
        try:action()
        except (ValueError,AssertionError,KeyError):return True
        return False
    def inspect(payload,j):
        original=Path.read_text
        def reader(p,*a,**kw):
            return json.dumps(j,ensure_ascii=False) if p.resolve()==s.JOURNAL.resolve() else original(p,*a,**kw)
        with patch.object(Path,'read_text',reader):return n.inspect(payload)

    # 深审-01：五包明确本次帮助引用不能因helpFalse而授保持并释放晚日。
    j,e=fixture(s,'S2-D10');e['tasks']['S2-D10'].update(urgentEarlierCheck=True,urgentEvidenceRef='深审内存-提前确需')
    j['dayReadiness']['24'].update(requiredTasksAndFeedbackComplete=True,dayEndEvidenceRef='深审内存-日末实完')
    reserved=s.reserve_selection(24,e,j);c=reserved['claims'][-1]
    correct=s.record_result(reserved,answer(s,c))
    check('深审01正例：五包无助完整正确正常授保持及晚日释放',correct['submissionHistory'][-1]['completeRetentionPassed'] and s.early_retention_satisfied(s.T4_TASKS['S2-D10'],28,correct))
    contradictory=answer(s,c,lastHelpDay=24,helpEvidenceRef='深审内存-本次真实提示')
    try:
        out=s.record_result(reserved,contradictory);latest=out['submissionHistory'][-1]
        safe=(latest.get('helpThisAttempt') is True and not latest.get('wholeRangeIndependent')
              and not latest.get('completeRetentionPassed') and not s.early_retention_satisfied(s.T4_TASKS['S2-D10'],28,out))
    except (ValueError,AssertionError):safe=True
    check('深审01反例：五包helpFalse加本次helpRef不能授保持或释放晚日',safe)
    try:
        partial_record=answer(s,c,actualMinutes=2,completedWholeRange=False,feedbackCompleted=False,
            wholeRangeCorrect=False,wholeRangeIndependent=False,helpThisAttempt=True,lastHelpDay=24,
            helpEvidenceRef='深审内存-24日真实提示',remainingOutputs=s.retention_package(s.T4_TASKS['S2-D10'])['requiredOutputs'])
        cross=s.record_result(reserved,partial_record)
        cross=s.reserve_resume('S2-D10',30,'D30-review_spare-01',5,cross,'深审内存-真实跨日净剩')
        cc=cross['claims'][-1]
        cross=s.record_result(cross,answer(s,cc,actualMinutes=5,wholeRangeIndependent=False,
            helpThisAttempt=True,lastHelpDay=24,helpEvidenceRef='深审内存-24日真实提示'))
        final=cross['submissionHistory'][-1]
        safe=(final['lastHelpDay']==24 and final['helpThisAttempt'] is True and not final['completeRetentionPassed']
              and final['totalAttemptMinutes']==7 and not s.unresolved_started_debt(30,cross))
    except (ValueError,AssertionError):safe=False
    check('深审01跨日正例：24日受助30日续做保真实旧帮助日与2加5实耗',safe)

    # 深审-02/04：自编首次与自身续做正常；本次帮助不能隐藏，另一实际债须重新核。
    sj,_=fixture(s);prior=s.EVENTS['D02-concept-02']
    sj['actualCompletions']=[dict(eventId=prior['id'],actualDay=2,actualMinutes=prior['minutes'],
        evidenceRef='深审内存-真实前置',completedWholeRange=True,feedbackCompleted=True)]
    bank=s.read(s.OUT/'T1专项训练/任务索引.json');task=next(t for t in bank['tasks'] if t['taskId']=='T1-A')
    request=dict(evidenceRef='深审内存-确需自编',trainingNeed='真实不稳',fullEstimateIncludesFeedback=True,
        actualCompleteMinutesEstimate=12,exposureHistoryChecked=True,seenCanonicalBefore=False,attemptId='deep-A-first')
    sj=s.reserve_practice('T1-A',6,sj,request);sc=sj['claims'][-1]
    record=dict(taskId='T1-A',claimId=sc['claimId'],attemptId=sc['attemptId'],actualDay=6,actualMinutes=12,
        evidenceRef='深审内存-自编实际原答',studentOriginalWorkRef='深审内存-完整原答',
        completedWholeRange=True,feedbackCompleted=True,feedbackEvidenceRef='深审内存-完整反馈',
        allOriginalRequirementsAccountedFor=True,allAttemptHelpAccountedFor=True,wholeRangeCorrect=True,
        wholeRangeIndependent=True,helpThisAttempt=False,
        outputJudgements=[dict(requiredOutput=o,status='correct',studentExcerpt='深审内存-实际原答',reason='深审内存-逐式核答') for o in task['requiredOutputs']])
    sg=s.record_result(sj,record)
    check('深审02正例：自编首次无助完整正确正常授首次独立',sg['submissionHistory'][-1]['firstIndependentPassed'])
    with_help=dict(record,lastHelpDay=6,helpEvidenceRef='深审内存-本次真实提示')
    try:
        sh=s.record_result(sj,with_help)['submissionHistory'][-1]
        safe=sh.get('helpThisAttempt') is True and not sh.get('wholeRangeIndependent') and not sh.get('firstIndependentPassed')
    except (ValueError,AssertionError):safe=True
    check('深审02反例：自编helpFalse加本次helpRef不能授首次独立',safe)
    partial=dict(record,actualMinutes=2,completedWholeRange=False,feedbackCompleted=False,
        wholeRangeIndependent=False,wholeRangeCorrect=False,remainingOutputs=['切线方程','一般位置的微分'],
        remainingMinutesEstimate=10,lastEstablishedStep='原定义域和导函数已成立')
    partial['outputJudgements']=[dict(requiredOutput=o,status='correct' if i<2 else 'missing',
        studentExcerpt='深审内存-实际已写' if i<2 else '',reason='前两项已交，后两项待交') for i,o in enumerate(task['requiredOutputs'])]
    sp=s.record_result(sj,partial);current=s.practice_view('T1-A',sp,sc['attemptId'])
    check('深审04正例：自身未完不自阻，原断点可继续发出',current['continuationOnly'] and inspect(current['studentPayload'],sp)['pass'])
    debt=copy.deepcopy(sp);debt['baselineUsage']['D06-question-01']=dict(actualDay=6,actualMinutes=1,
        evidenceRef='深审内存-另一本原位断点',completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['另一必要原问未完'])
    check('深审04反例：自编续做须重核另一真实债',s.unresolved_started_debt(6,debt) and refuses(lambda:s.practice_view('T1-A',debt,sc['attemptId'])) and not inspect(current['studentPayload'],debt)['pass'])

    # 深审-03：必要纸卷补救必须正确重建，错误提交与真实用时仍须完整保存。
    pj,paper=paper_fixture(s);rid=paper['rangeIds'][0]
    idx=s.read(s.OUT/'训练执行索引.json');member=next(m for typ in idx['types'] for m in typ['sequence'] if m['rangeId']==rid)
    req=dict(taskId='深审内存-必要修复',sourceEventId=paper['id'],rangeId=rid,
        remainingOutputs=[member['requiredOutputs']],evidenceRef='深审内存-卷中实际错',teacherMaterial=member['answer'],
        explanationMinutes=2,independentAndFeedbackMinutes=3)
    booked=s.reserve_required_paper_repair(25,pj,req)
    def repair_record(correct):
        return dict(taskId=req['taskId'],actualDay=25,actualMinutes=5,evidenceRef='深审内存-补救后答',
            studentOriginalWorkRef='深审内存-补救原答',completedWholeRange=True,feedbackCompleted=True,
            wholeRangeCorrect=correct,wholeRangeIndependent=False,feedbackEvidenceRef='深审内存-已反馈',
            allOriginalRequirementsAccountedFor=True,allRequiredOutputsChecked=True,allAttemptHelpAccountedFor=True,
            helpThisAttempt=True,lastHelpDay=25,helpEvidenceRef='深审内存-必要补讲',
            outputJudgements=[dict(requiredOutput=member['requiredOutputs'],status='correct' if correct else 'incorrect',
                studentExcerpt='深审内存-修后原答',reason='实际已正确重建' if correct else '实际仍错')])
    def reviewed(journal):
        out=copy.deepcopy(journal)
        out['dayReadiness']['25'].update(requiredPaperRepairComplete=True,requiredPaperRepairEvidenceRef='深审内存-修复审阅',
            requiredPaperRepairReview=dict(sourcePaperEventId=paper['id'],submissionEvidenceRef='深审内存-真实交卷',
                reviewEvidenceRef='深审内存-逐项审阅',requiredItems=[dict(rangeId=rid,evidenceRef='深审内存-补救后答',claimTaskId=req['taskId'])]))
        return out
    repaired=reviewed(s.record_result(booked,repair_record(True)))
    check('深审03正例：必要补救正确重建且反馈完成可正常清债',s.paper_repair_cleared(25,repaired) and not s.unresolved_started_debt(25,repaired) and s.paper_optional_ready(25,repaired))
    try:
        failed=reviewed(s.record_result(booked,repair_record(False)))
        saved=failed['submissionHistory'][-1]
        check('深审03错误原答和5分钟真实实耗可保存',saved['wholeRangeCorrect'] is False and saved['actualMinutes']==5 and saved['studentOriginalWorkRef']=='深审内存-补救原答')
        check('深审03反例：交全反馈完但仍错不能清债放可选',not s.paper_repair_cleared(25,failed) and s.unresolved_started_debt(25,failed) and not s.paper_optional_ready(25,failed))
    except (ValueError,AssertionError) as exc:
        check('深审03错误原答和5分钟真实实耗可保存',False)
        checks[-1]['error']=str(exc)
        check('深审03反例：交全反馈完但仍错不能清债放可选',False)
    try:
        correcting=copy.deepcopy(failed)
        correcting['dayReadiness']['25']['noBlockingDebt']=False
        correcting=s.reserve_resume(req['taskId'],25,s.PAPER_POOLS[25],4,correcting,'深审内存-原错真实订正槽')
        correction=dict(repair_record(True),claimId=correcting['claims'][-1]['claimId'],
            attemptId=correcting['claims'][-1]['attemptId'],actualMinutes=4,evidenceRef='深审内存-真实正确重建')
        corrected=reviewed(s.record_result(correcting,correction))
        corrected['dayReadiness']['25']['requiredPaperRepairReview']['requiredItems'][0]['evidenceRef']=correction['evidenceRef']
        last=corrected['submissionHistory'][-1]
        check('深审03订正正例：必要修复不被可选无债闸锁死，旧错5加新4分钟并留',
            last['totalAttemptMinutes']==9 and len(corrected['submissionHistory'])>=2
            and corrected['submissionHistory'][-2]['wholeRangeCorrect'] is False
            and s.paper_repair_cleared(25,corrected) and not s.unresolved_started_debt(25,corrected)
            and not last['wholeRangeIndependent'])
    except (ValueError,AssertionError,KeyError) as exc:
        check('深审03订正正例：必要修复不被可选无债闸锁死，旧错5加新4分钟并留',False)
        checks[-1]['error']=str(exc)

    # 深审-07/08：前移是可选分支，必须重核真实债和最新前置；发生/实耗仍保留。
    fj,_=fixture(s);fj['actualCompletions']=[]
    fj['dayReadiness']['6'].update(t4PriorityRetentionDeferred=True,t4PriorityRetentionDeferredEvidenceRef='深审内存-确需改选前移')
    deps=sorted(set(d for eid in ['D08-question-02','D11-question-05']
        for d in s.EVENTS[eid].get('knowledgePrerequisiteEventIds',[])+s.EVENTS[eid].get('budgetDependsOnEventIds',[])))
    for dep in deps:
        fj['actualCompletions'].append(dict(eventId=dep,actualDay=5,actualMinutes=s.EVENTS[dep]['minutes'],
            evidenceRef='深审内存-前移真前置-'+dep,completedWholeRange=True,feedbackCompleted=True,wholeRangeCorrect=True))
    forwarded=s.reserve_forward(6,fj)
    check('深审07正例：真实前置和容量齐可正常前移18加8',
        [c['taskId'] for c in forwarded['claims']]==['D08-question-02','D11-question-05']
        and sum(c['minutes'] for c in forwarded['claims'])==26)
    other=copy.deepcopy(fj);other['baselineUsage']['D06-question-01']=dict(eventId='D06-question-01',actualDay=6,
        actualMinutes=1,evidenceRef='深审内存-另一本原位未完',completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['未交输出'])
    check('深审07反例：新真实未完债禁止前移，即使旧无债布尔仍真',refuses(lambda:s.reserve_forward(6,other)))
    recent=copy.deepcopy(fj);old=recent['actualCompletions'][0]
    wrong=dict(old,actualDay=6,evidenceRef='深审内存-最近明确错前置',wholeRangeCorrect=False,
        allOriginalRequirementsAccountedFor=False,outputJudgements=[dict(requiredOutput='当前前置产物',status='incorrect',reason='仍错')])
    recent['submissionHistory'].append(wrong)
    check('深审08反例：较新明确错误前置不能沿用旧正确而前移',
        not s.complete(recent,old['eventId']) and refuses(lambda:s.reserve_forward(6,recent)))
    recovered=copy.deepcopy(recent);recovered['submissionHistory'].append(dict(wrong,evidenceRef='深审内存-前置已正确重建',
        wholeRangeCorrect=True,allOriginalRequirementsAccountedFor=True,allRequiredOutputsChecked=True,
        studentOriginalWorkRef='深审内存-完整订正原答',feedbackEvidenceRef='深审内存-完整核答反馈',
        outputJudgements=[dict(requiredOutput='当前前置产物',status='correct',studentExcerpt='真实订正',reason='逐式核实')]))
    check('深审08恢复正例：最新真实正确重建恢复前置且旧错保留',
        s.complete(recovered,old['eventId']) and len(s.reserve_forward(6,recovered)['claims'])==2
        and recovered['submissionHistory'][0]['wholeRangeCorrect'] is False)
    baseline_wrong=copy.deepcopy(fj);baseline_wrong['baselineUsage']['D06-question-01']=dict(eventId='D06-question-01',
        actualDay=6,actualMinutes=1,evidenceRef='深审内存-完整首教仍错',completedWholeRange=True,feedbackCompleted=True,wholeRangeCorrect=False)
    check('深审08反例：首教全交全反馈但明确仍错须保必要债并禁可选前移',
        s.unresolved_started_debt(6,baseline_wrong) and refuses(lambda:s.reserve_forward(6,baseline_wrong)))
    # 深审-05：首教卡必须从真实账读取ledger中的同父前问，外部context不能替代。
    t1=module('ev5_deep_t1',root/'方案/课堂执行/T1课堂任务.py')
    index=s.read(s.OUT/'训练执行索引.json')
    state=json.loads((root/'学习记录/系统状态.json').read_text(encoding='utf-8-sig'))
    state['formalTeachingStarted']=True;state['activeMaintenance']['overallAccepted']=True
    for eid,rid,prior in [('D18-question-02','M2-2017-Q19-P02','D18-question-01'),
                          ('D09-question-09','M2-2025-Q22-P02','D09-question-08'),
                          ('D14-question-05','M2-2016-Q23-P02','D08-question-03')]:
        member=next(m for typ in index['types'] for m in typ['sequence'] if m['rangeId']==rid)
        event=s.EVENTS[eid]
        deps=set(member.get('prerequisites',[])+event.get('knowledgePrerequisiteEventIds',[])+event.get('budgetDependsOnEventIds',[]))
        facts=dict(actualCompletions=[dict(eventId=d,actualDay=s.EVENTS[d]['day'],actualMinutes=s.EVENTS[d]['minutes'],
            evidenceRef='深审内存-真实前置-'+d,completedWholeRange=True,feedbackCompleted=True,
            wholeRangeCorrect=True,allOriginalRequirementsAccountedFor=True,feedbackEvidenceRef='深审内存-前置反馈') for d in deps],submissionHistory=[],baselineUsage={})
        def prepare_with(real,context=None):
            original=Path.read_text
            def reader(p,*a,**kw):
                if p.resolve()==(root/'学习记录/系统状态.json').resolve():return json.dumps(state,ensure_ascii=False)
                if p.resolve()==s.JOURNAL.resolve():return json.dumps(real,ensure_ascii=False)
                return original(p,*a,**kw)
            with patch.object(Path,'read_text',reader):return t1.prepare(eid,rid,context)
        full=prepare_with(facts)
        check('深审05正例 '+rid+' 全部真实前置齐仍可独立接手',full['studentPayload']['phase']=='independent' and not full['missingFormalPrerequisites'])
        missing=copy.deepcopy(facts);missing['actualCompletions']=[a for a in missing['actualCompletions'] if a['eventId']!=prior]
        blocked=prepare_with(missing,dict(actualCompletions=facts['actualCompletions']))
        check('深审05反例 '+rid+' 前问缺失且context伪补不能独立',prior in blocked['missingFormalPrerequisites'] and blocked['studentPayload']['phase']=='teaching')
        latest=copy.deepcopy(facts);old=next(a for a in latest['actualCompletions'] if a['eventId']==prior)
        latest['submissionHistory'].append(dict(old,wholeRangeCorrect=False,evidenceRef='深审内存-前问最新错误'))
        blocked=prepare_with(latest)
        check('深审05反例 '+rid+' 前问新错不能沿用旧完成',prior in blocked['missingFormalPrerequisites'] and blocked['studentPayload']['phase']=='teaching')
        if prior=='D18-question-01':
            actual,_=fixture(s);actual['actualCompletions']=copy.deepcopy(facts['actualCompletions']);pd=s.EVENTS[prior]['day']
            original=dict(eventId=prior,actualDay=pd,actualMinutes=s.EVENTS[prior]['minutes'],timingBasis='timer',
                evidenceRef='深审内存-前问真实完整错答',studentOriginalWorkRef='深审内存-错答原文',completedWholeRange=True,
                feedbackCompleted=True,feedbackEvidenceRef='深审内存-错答反馈',allRequiredOutputsChecked=True,wholeRangeCorrect=False)
            actual=s.record_baseline(actual,original);actual['dayReadiness'][str(pd)]['noBlockingDebt']=False
            repair_rid=next(e['id'] for e in s.EVENTS.values() if e['day']==pd and e['kind']=='repair')
            actual=s.reserve_resume(prior,pd,repair_rid,5,actual,'深审内存-前问真实订正槽');cl=actual['claims'][-1]
            weak=dict(taskId=prior,claimId=cl['claimId'],attemptId=cl['attemptId'],actualDay=pd,actualMinutes=5,
                evidenceRef='深审内存-新答证据不足',completedWholeRange=True,feedbackCompleted=True,outputJudgements=[])
            weak_actual=s.record_result(actual,weak);blocked=prepare_with(weak_actual)
            check('深审05关联：真实错答后证据不足订正，T1和S2均不得解前问',
                not s.complete(weak_actual,prior) and prior in blocked['missingFormalPrerequisites'] and blocked['studentPayload']['phase']=='teaching')
            pm=next(m for typ in index['types'] for m in typ['sequence'] if m['rangeId']==s.EVENTS[prior]['rangeIds'][0]);outputs=pm['requiredOutputs']
            outputs=outputs if isinstance(outputs,list) else [outputs]
            real=dict(weak,evidenceRef='深审内存-全问真实重建',studentOriginalWorkRef='深审内存-完整订正原答',feedbackEvidenceRef='深审内存-完整订正反馈',
                allRequiredOutputsChecked=True,allOriginalRequirementsAccountedFor=True,wholeRangeCorrect=True,
                outputJudgements=[dict(requiredOutput=o,status='correct',studentExcerpt='实际完整原答',reason='逐式亲核') for o in outputs])
            rebuilt=s.record_result(actual,real);card=prepare_with(rebuilt)
            check('深审05关联恢复：当前完整前问正确合核后T1与S2同时恢复',
                s.complete(rebuilt,prior) and prior not in card['missingFormalPrerequisites'] and card['studentPayload']['phase']=='independent')
    checks.extend(run_matrix(root)['checks'])
    check('新增深审所有场景均未写真实学习账',before=={p:sha(p) for p in watched})
    return dict(passed=all(x['passed'] for x in checks),count=len(checks),checks=checks,
        failed=[x['name'] for x in checks if not x['passed']],onlyMemoryOrTemporaryFixtures=True,learningRecordWritten=False,
        watchedSHA256=before,sourceSHA256={p:sha(p) for p in (B+'S2训练执行.py','方案/课堂执行/N1发送负载核验.py')})


def run_matrix(root=None):
    """公开入口的其余关键关系；复用前84已验部分，新增正常与拒绝成对覆盖。"""
    import re,tempfile
    root=Path(root or ROOT);checks=[]
    s=module('ev5_matrix_s2',root/(B+'S2训练执行.py'))
    n=module('ev5_matrix_n1',root/'方案/课堂执行/N1发送负载核验.py')
    def check(name,action):
        try:value=action();checks.append(dict(name=name,passed=bool(value)))
        except Exception as exc:checks.append(dict(name=name,passed=False,error=repr(exc)))
    def refuses(action):
        try:action()
        except (ValueError,AssertionError,KeyError,FileExistsError):return True
        return False
    def inspect(payload,j=None):
        original=Path.read_text
        def reader(p,*a,**kw):
            if j is not None and p.resolve()==s.JOURNAL.resolve():return json.dumps(j,ensure_ascii=False)
            return original(p,*a,**kw)
        with patch.object(Path,'read_text',reader):return n.inspect(payload)['pass']

    j,_=fixture(s);j['actualCompletions']=[]
    eid='D02-question-03';event=s.EVENTS[eid]
    partial=dict(eventId=eid,actualDay=2,actualMinutes=2,timingBasis='timer',evidenceRef='矩阵内存-真实原位',
        completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['未交完整结果'],remainingMinutesEstimate=5,lastEstablishedStep='第一式成立')
    begun=s.record_baseline(j,partial)
    check('矩阵基线：真实部分可存且不凭部分释放节余',lambda:s.baseline_delta(2,begun)==0 and not s.complete(begun,eid))
    check('矩阵基线：拒消息间隔冒充学习计时及倒退实耗',lambda:refuses(lambda:s.record_baseline(j,dict(partial,timingBasis='message_gap'))) and refuses(lambda:s.record_baseline(begun,dict(partial,actualMinutes=1))))
    ended=s.record_baseline(j,dict(partial,actualMinutes=event['minutes']-1,completedWholeRange=True,feedbackCompleted=True,
        allRequiredOutputsChecked=True,feedbackEvidenceRef='矩阵内存-完整反馈'))
    check('矩阵基线：真实完整后仅释放同日一分，不转授掌握',lambda:s.baseline_delta(2,ended)==1 and not ended['actualCompletions'][-1].get('wholeRangeIndependent'))
    owe=copy.deepcopy(begun);owe['dayReadiness']['6']['noBlockingDebt']=False
    check('矩阵必要原位续做：有债据实为false仍能取得足额返回而不自锁',lambda:s.reserve_resume(eid,6,'S2-D06-headroom',5,owe,'矩阵内存-必要返回')['claims'][-1]['minutes']==5)
    check('矩阵原位续做：无真实开始记录不得虚建返回',lambda:refuses(lambda:s.reserve_resume(eid,6,'S2-D06-headroom',5,j,'矩阵内存-无来源')))
    wrong=s.record_baseline(j,dict(partial,actualMinutes=event['minutes'],completedWholeRange=True,feedbackCompleted=True,
        allRequiredOutputsChecked=True,feedbackEvidenceRef='矩阵内存-错答反馈',studentOriginalWorkRef='矩阵内存-真实错答',wholeRangeCorrect=False))
    wrong['dayReadiness']['6']['noBlockingDebt']=False
    correction=s.reserve_resume(eid,6,'S2-D06-headroom',5,wrong,'矩阵内存-错答真实订正槽');cc=correction['claims'][-1]
    weak=dict(taskId=eid,claimId=cc['claimId'],attemptId=cc['attemptId'],actualDay=6,actualMinutes=5,evidenceRef='矩阵内存-只做首式',
        completedWholeRange=True,feedbackCompleted=True,wholeRangeCorrect=True,
        outputJudgements=[dict(requiredOutput='只检查了一个首式',status='correct',studentExcerpt='首式',reason='首式成立')])
    def correction_not_cleared(record):
        try:out=s.record_result(correction,record)
        except (ValueError,AssertionError):return True
        return not s.complete(out,eid) and s.unresolved_started_debt(6,out) and out['submissionHistory'][-1]['actualMinutes']==5
    check('矩阵已知错订正：缺原答反馈和全范围证据的一项correct不能清债',lambda:correction_not_cleared(weak))
    claims=dict(weak,studentOriginalWorkRef='矩阵内存-仅首式原答',feedbackEvidenceRef='矩阵内存-首式反馈',
        allOriginalRequirementsAccountedFor=True,allRequiredOutputsChecked=True)
    check('矩阵已知错订正：所求不匹配不能靠两个全范围布尔清债',lambda:correction_not_cleared(claims))
    source_member=next(m for typ in s.read(s.OUT/'训练执行索引.json')['types'] for m in typ['sequence'] if m['rangeId']==event['rangeIds'][0])
    outputs=source_member['requiredOutputs'];outputs=outputs if isinstance(outputs,list) else [outputs]
    correct=dict(claims,evidenceRef='矩阵内存-真全范围正确重建',studentOriginalWorkRef='矩阵内存-全部原问原答',
        feedbackEvidenceRef='矩阵内存-全部原问逐项反馈',outputJudgements=[dict(requiredOutput=o,status='correct',studentExcerpt='当前全部所求的真实原答',reason='逐式核实') for o in outputs])
    check('矩阵已知错订正：真实当前所求全集正确可清债且保旧错实耗',lambda:s.complete(s.record_result(correction,correct),eid)
        and not s.unresolved_started_debt(6,s.record_result(correction,correct)) and wrong['baselineUsage'][eid]['wholeRangeCorrect'] is False)
    t1=module('ev5_matrix_t1_bridge',root/'方案/课堂执行/T1课堂任务.py')
    for tid,task in s.T4_TASKS.items():
        def real_card_rebuild(task=task,tid=tid):
            source_event=task['taughtSourceEventId'];ev=s.EVENTS[source_event];day=ev['day']
            card=t1.prepare(source_event,task['rangeId']);outputs=card['requiredOutputs']
            outputs=outputs if isinstance(outputs,list) else [outputs]
            record=dict(eventId=source_event,rangeId=task['rangeId'],sourceFingerprint=card['sourceFingerprint'],
                requiredOutputsFromSource=card['requiredOutputs'],submissionEvidenceRef='矩阵内存-五包首教真实错答',studentOriginalWork='实际原答全文引用',
                actualDay=day,actualMinutes=ev['minutes'],timingBasis='timer',completedWholeRange=True,feedbackCompleted=True,
                allOriginalRequirementsAccountedFor=True,allAttemptHelpAccountedFor=True,helpThisAttempt=False,
                feedbackEvidenceRef='矩阵内存-首教反馈',mathematicalReviewEvidence='矩阵内存-教师逐式核算',nextCompleteHandoff='保原正确段后订正当前缺口',
                outputJudgements=[dict(requiredOutput=o,status='incorrect' if i==0 else 'correct',studentExcerpt='实际原答',reason='首项仍错其余已核') for i,o in enumerate(outputs)])
            facts,_=fixture(s,tid);facts=s.record_baseline(facts,t1.baseline_record(record));facts['dayReadiness'][str(day)]['noBlockingDebt']=False
            resource=next(e['id'] for e in s.EVENTS.values() if e['day']==day and e['kind']=='repair')
            facts=s.reserve_resume(source_event,day,resource,5,facts,'矩阵内存-五包首教真正订正槽');claim=facts['claims'][-1]
            record.update(actualMinutes=5,submissionEvidenceRef='矩阵内存-五包首教完整订正',feedbackEvidenceRef='矩阵内存-五包真实订正反馈',
                outputJudgements=[dict(requiredOutput=o,status='correct',studentExcerpt='全部所求真实原答',reason='当前每项均核成立') for o in outputs])
            actual=t1.baseline_record(record);actual.update(taskId=source_event,claimId=claim['claimId'],attemptId=claim['attemptId'])
            rebuilt=s.record_result(facts,actual)
            return s.complete(rebuilt,source_event) and not s.event_unresolved(rebuilt,source_event) and not rebuilt['submissionHistory'][-1]['wholeRangeIndependent']
        check('矩阵真实五包首教卡→review桥→错答→真实槽→完整细项订正 '+tid,real_card_rebuild)
    short=copy.deepcopy(j);short['dayReadiness']['1']['windowMinutes']=180
    view=s.day_view(1,short)
    check('矩阵短窗：300基线在180窗显示缺额和具体完整截止，不放额外槽',lambda:view['baselineWindowDeficitMinutes']==120 and view['shortWindowBranch'] and view['shortWindowBoundary'] and s.maximum('S2-D01-headroom',short)==0)

    spec=s.CAPACITY['displacementRoutes'][0];dj=copy.deepcopy(j)
    dj['notStartedEvidence']={spec['displacedEventId']:'矩阵内存-原问确未开始'}
    for dep in set(s.EVENTS[spec['displacedEventId']].get('knowledgePrerequisiteEventIds',[])+s.EVENTS[spec['displacedEventId']].get('budgetDependsOnEventIds',[])):
        dj['actualCompletions'].append(dict(eventId=dep,actualDay=s.EVENTS[dep]['day'],actualMinutes=s.EVENTS[dep]['minutes'],evidenceRef='矩阵内存-真前置',completedWholeRange=True,feedbackCompleted=True))
    moved=s.reserve_displacement(spec['routeId'],dj,20)
    check('矩阵置换：先锁完整25返回再给必要20，原问从当日移除一次',lambda:len(moved['claims'])==2 and sum(c['minutes'] for c in moved['claims'])==45 and all(e['id']!=spec['displacedEventId'] for e in s.day_view(26,moved)['events']))
    started=copy.deepcopy(dj);started['baselineUsage'][spec['displacedEventId']]=dict(actualDay=26,actualMinutes=1,evidenceRef='矩阵内存-已开始')
    check('矩阵置换：拒已开始及无足额完整返回',lambda:refuses(lambda:s.reserve_displacement(spec['routeId'],started,20)) and refuses(lambda:s.reserve_displacement(spec['routeId'],dict(dj,claims=[dict(taskId='已占返回',rangeId='真实返回',resourceId=spec['returnResourceId'],phase='resume',status='reserved',minutes=60)]),20)))

    pj,paper=paper_fixture(s)
    check('矩阵原卷：真实180连续主块成立且不能靠预留成立',lambda:s.standard_paper_record(pj['paperMainUsage'][paper['id']]) and not s.paper_submitted(25,j))
    check('矩阵原卷：中断原卷不得靠跨日resume冒标准180',lambda:refuses(lambda:s.reserve_resume(paper['id'],26,'D26-review_spare-01',5,pj,'矩阵内存-中断')))
    nonstandard=copy.deepcopy(j)
    # 使用真实主块接口，保留真实短卷身份；不把未满180算节余。
    for eid0 in s.PAPER_MAIN[25]:
        if eid0==paper['id']:break
        if eid0 in pj['paperMainUsage']:nonstandard['paperMainUsage'][eid0]=copy.deepcopy(pj['paperMainUsage'][eid0])
    nonstandard['actualCompletions']=copy.deepcopy(pj['actualCompletions'])
    pr=dict(pj['paperMainUsage'][paper['id']],actualMinutes=100,independentMinutes=100,continuousIndependent=False,
        interruptions=['实际中断'],nonstandardReason='实际100分钟后中断并交卷，余题未答',completedWholeRange=False,remainingOutputs=['未答原问'],remainingMinutesEstimate=80,unattemptedRangeIds=[paper['rangeIds'][-1]])
    nonstandard=s.record_paper_main(nonstandard,pr)
    check('矩阵原卷：100分钟中断真实保存，未答范围保留且不授标准卷',lambda:nonstandard['paperMainUsage'][paper['id']]['actualMinutes']==100 and not s.paper_record_complete(nonstandard,paper['id']) and not s.paper_optional_ready(25,nonstandard))

    parents=s.read(root/'资料/课堂题面/题面索引.json')['parents'];public=next(p for p in parents if not p['protected']);protected=[p for p in parents if p['protected']][:2]
    clean=dict(phase='independent',questionIds=[public['parentId']],text=public['stem'],attachments=[public['path']])
    check('矩阵N1普通：净题独立可发，未知阶段和他题提示拒发',lambda:inspect(clean) and not inspect(dict(clean,phase='unknown')) and not inspect(dict(clean,text='本题用已知方法。')))
    feedback=dict(phase='feedback',questionIds=[p['parentId'] for p in protected],text='逐项核对真实原答。',attachments=[],submittedEvidence={p['parentId']:'矩阵内存-逐题实际提交' for p in protected})
    check('矩阵N1保护：逐父题真实提交后可反馈，单凭据不得解多题',lambda:inspect(feedback) and not inspect(dict(feedback,submittedEvidence='只有一份未分题凭据')))
    found=None
    for protected_image in (root/'资料/教学备课母本/教师专用预留题').rglob('*.png'):
        found=re.match(r'^(M2-\d{4}-Q\d{2})(?:[-_.]|$)',protected_image.name)
        if found and found[1] in {p['parentId'] for p in parents}:break
    if found:
        image_rel=protected_image.relative_to(root).as_posix();parent_id=found[1]
        image_payload=dict(phase='feedback',questionIds=[parent_id],text='按实际原答核图。',attachments=[image_rel],submittedEvidence={parent_id:'矩阵内存-本题已提交'},
            personallyReviewedTeachingImages=[dict(path=image_rel,parentId=parent_id,sha256=hashlib.sha256(protected_image.read_bytes()).hexdigest(),reviewEvidence='矩阵内存-本次亲核')])
        check('矩阵N1保护图：本题已交加当前亲核可发，独立前或无亲核拒发',lambda:inspect(image_payload) and not inspect(dict(image_payload,phase='independent')) and not inspect(dict(image_payload,personallyReviewedTeachingImages=[])))
    check('矩阵N1路径：拒教师核答、越根、未绑定整份PDF',lambda:all(not inspect(dict(clean,attachments=[asset])) for asset in ['资料/教学备课母本/逐题备课/'+public['parentId']+'.md','../外部图.png','资料/真题原卷/2016年考研数学（二）真题.pdf']))
    retest=s.read(s.OUT/'训练执行索引.json')['retests'][0]
    rt=dict(phase='independent',questionIds=sorted({r.rsplit('-',1)[0] for r in retest['rangeIds']}),text='请完成题面全部所求。',attachments=[retest['cleanDelivery']],
        retestEventId=retest['eventId'],retestActivationEvidence='矩阵内存-真实已教已反馈',retestCleanSHA256=hashlib.sha256((root/retest['cleanDelivery']).read_bytes()).hexdigest())
    check('矩阵N1复验：当前全身份和净题SHA可发，旧SHA或缺启用拒发',lambda:inspect(rt) and not inspect(dict(rt,retestCleanSHA256='0'*64)) and not inspect(dict(rt,retestActivationEvidence='')))
    ids=sorted({r.rsplit('-',1)[0] for r in paper['rangeIds']})
    pp=dict(phase='independent',questionIds=ids,text='按整卷要求独立作答。',attachments=[paper['studentPaperPath']],paperEventId=paper['id'],
        paperActivationEvidence=dict(eventId=paper['id'],readinessEvidence='矩阵内存-公共准备',startEvidence='矩阵内存-正式开场'),
        paperSourceSHA256=hashlib.sha256((root/paper['studentPaperPath']).read_bytes()).hexdigest())
    check('矩阵N1整卷：真实准备开场后完整净卷可发，缺真实准备拒发',lambda:inspect(pp,pj) and not inspect(pp,j))
    check('矩阵N1整卷：全卷真实提交才转反馈，缺题/旧SHA拒发',lambda:inspect(dict(pp,phase='feedback',paperSubmittedEvidence=dict(eventId=paper['id'],evidence='矩阵内存-全卷交卷')),pj) and not inspect(dict(pp,phase='feedback'),pj) and not inspect(dict(pp,questionIds=ids[:-1]),pj) and not inspect(dict(pp,paperSourceSHA256='0'*64),pj))

    g=module('ev5_matrix_concept',root/'方案/课堂执行/T3概念课堂.py')
    spec=g.read(g.MAPPING)['events'][0];first=g.prepare(spec['eventId'],1,teacher_prepare=True)
    check('矩阵概念：备课不授正式权限，第二段缺第一段实际证据拒取',lambda:first['preparationOnly'] and not first['formalMayDeliver'] and refuses(lambda:g.prepare(spec['eventId'],2)))
    context=dict(stageEvidence=[dict(eventId=spec['eventId'],stage=1,sourceFingerprint=first['sourceFingerprint'],stageCompleted=True,submissionEvidenceRef='矩阵内存-真实接手',feedbackEvidenceRef='矩阵内存-真实反馈')])
    check('矩阵概念：真实前段证据可顺序续讲，错误阶段返回拒取',lambda:g.prepare(spec['eventId'],2,context)['stage']==2 and refuses(lambda:g.prepare(spec['eventId'],2,dict(context,currentReturn=dict(eventId=spec['eventId'],stage=1,evidenceRef='原答',lastEstablishedStep='已成立',unfinishedAction='未完')))))
    active=dict(formalTeachingStarted=True,activeMaintenance=dict(overallAccepted=True,batch='fixture',finalRestoreReceipt='fixture-only.json'))
    with patch.object(g,'read',lambda p:dict(passed=True,batch='fixture')):
        check('矩阵概念权限：实际同批通过加正式启动才允许',lambda:g.current_formal_permission(active) and not g.current_formal_permission(dict(active,formalTeachingStarted=False)))
    with patch.object(g,'read',lambda p:dict(passed=True,batch='历史')):
        check('矩阵概念权限：旧批回执不授当前正式权限',lambda:not g.current_formal_permission(active))
    for spec in g.read(g.MAPPING)['events']:
        payload=g.prepare(spec['eventId'],1,teacher_prepare=True)['studentPayload']
        links=re.findall(r'\]\(([^)]+)\)',payload['text']);reviewed=[]
        for link in links:
            p,rel=n._local_path(link)
            if p.suffix.lower() in ('.png','.jpg','.jpeg','.svg'):
                reviewed.append(dict(path=rel,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),reviewEvidence='矩阵内存-模拟本次教师真实看图凭据'))
        check('矩阵概念图发送 '+spec['eventId']+'：提供本次亲核元数据后可发',lambda p=payload,r=reviewed:inspect(dict(p,personallyReviewedTeachingImages=r)))
    formula=module('ev5_matrix_formula',root/'方案/课堂执行/N1公式呈现取用.py');data=formula._load();inst=data['instances'][0];variant=next(v for v in data['uniqueVariants'] if v['id']==inst['variantId'])
    check('矩阵公式：精确整式取用不授发送，近似输入拒替换',lambda:formula.prepare(inst['sourcePath'],variant['originalLatex'])['releaseAuthorized'] is False and refuses(lambda:formula.prepare(inst['sourcePath'],variant['originalLatex']+'+0')))

    # 真临时文件测试事务正常/失败/锁；所有状态都是fixture，不触真实学习账。
    with tempfile.TemporaryDirectory(prefix='EV5事务独审-',dir=root/'方案/系统维护/整理记录/20261109-EV5-独立现状评价') as temp:
        dest=Path(temp);statepath=dest/'学习记录/系统状态.json';statepath.parent.mkdir()
        journal=dest/'journal.json';journal.write_text('{"claims":[]}',encoding='utf-8')
        state=dict(formalTeachingStarted=False,activeMaintenance=dict(overallAccepted=True))
        def save_state():statepath.write_text(json.dumps(state),encoding='utf-8')
        with patch.object(s,'ROOT',dest),patch.object(s,'JOURNAL',journal):
            save_state();check('矩阵保存：正式未开课拒写',lambda:refuses(lambda:s.transact(lambda j:dict(j,probe=True))) and 'probe' not in json.loads(journal.read_text()))
            state['formalTeachingStarted']=True;state['activeMaintenance']['overallAccepted']=False;save_state()
            check('矩阵保存：准备未接受拒写',lambda:refuses(lambda:s.transact(lambda j:dict(j,probe=True))))
            state['activeMaintenance']['overallAccepted']=True;save_state()
            check('矩阵保存：授权临时账原子写回读回',lambda:s.transact(lambda j:dict(j,probe=True))==json.loads(journal.read_text()) and not journal.with_suffix('.lock').exists())
            before=journal.read_bytes()
            def bad(j):raise ValueError('矩阵内存-变换失败')
            check('矩阵保存：变换失败保原账并释放锁',lambda:refuses(lambda:s.transact(bad)) and journal.read_bytes()==before and not journal.with_suffix('.lock').exists())
            journal.with_suffix('.lock').write_text('其他事务持锁',encoding='utf-8')
            check('矩阵保存：已有锁拒并发且不删他人锁',lambda:refuses(lambda:s.transact(lambda j:j)) and journal.with_suffix('.lock').exists() and journal.read_bytes()==before)
    checks.extend(run_restore_lifecycle(root)['checks'])
    return dict(passed=all(c['passed'] for c in checks),count=len(checks),checks=checks,learningRecordWritten=False)


def run_restore_lifecycle(root=None):
    """真实小目录执行恢复编排；定向内容/ready为明示桩，不冒充大包或全课验收。"""
    import subprocess,tempfile
    root=Path(root or ROOT);o=root/'方案/系统维护/整理记录/20261109-EV5-独立现状评价';checks=[]
    version=module('ev5_matrix_version',root/'方案/系统维护/当前版本核验.py')
    for mode in ('normal','candidate_failure','after_accept_failure','ready_failure','restored_check_failure'):
        with tempfile.TemporaryDirectory(prefix='EV5生命周期独审-',dir=o) as temp:
            dest=Path(temp)/'系统';batch=dest/o.relative_to(root);batch.mkdir(parents=True)
            for name in ('恢复与验收.py','单包恢复读回.py'):(batch/name).write_bytes((o/name).read_bytes())
            for name in ('astra-审查.json','定向验收结果.json'):(batch/name).write_text(json.dumps(dict(passed=True,batch=o.name)),encoding='utf-8')
            learned=dest/'learning.snapshot';learned.write_text('仅临时夹具的原答与帮助，不是真实学习记录',encoding='utf-8');before=learned.read_bytes()
            statepath=dest/'学习记录/系统状态.json';statepath.parent.mkdir()
            state=dict(formalTeachingStarted=False,formalTeachingStartDate=None,activeMaintenance=dict(batch=o.name,overallAccepted=False),
                currentTask=dict(lastEvidence='E017'),previousMaintenanceBeforeEV5=dict(batch='历史仅追溯'))
            statepath.write_text(json.dumps(state),encoding='utf-8')
            facts=dest/'方案/系统维护/当前叙述核验.py';facts.parent.mkdir(parents=True,exist_ok=True)
            facts.write_text("from pathlib import Path\nimport json\nMODE="+repr(mode)+"\n"
                "def actual_versions(root):return {'rules':'fixture'}\n"
                "def sync(root):return None\n"
                "def input_digest(root):return 'fixture-explicit-not-production-digest'\n"
                "def check(root,ready=False):\n"
                " root=Path(root)\n"
                " if not ready:return {'passed':True}\n"
                " p=root/"+repr((o/'最终恢复结果.json').relative_to(root).as_posix())+"\n"
                " ok=MODE!='ready_failure' and p.is_file() and json.loads(p.read_text(encoding='utf-8-sig')).get('passed') is True\n"
                " return {'passed':ok,'errors':[] if ok else ['EXPLICIT-FIXTURE-READY-REJECT']}\n",encoding='utf-8')
            manifestpath=dest/'方案/系统维护/当前版本清单.json'
            version_manifest=dict(currentBatch=o.name,versions=dict(rules='fixture'),preparationFiles={'learning.snapshot':hashlib.sha256(before).hexdigest()},noAutomaticHistoricalFallback=True)
            manifestpath.write_text(json.dumps(version_manifest),encoding='utf-8')
            if mode=='normal':
                checks.append(dict(name='矩阵版本：当前批次版本与实际绑定字节一致可过',passed=version.check(dest)['passed']))
                wrong=dict(version_manifest,currentBatch='历史批次',noAutomaticHistoricalFallback=False)
                manifestpath.write_text(json.dumps(wrong),encoding='utf-8')
                checks.append(dict(name='矩阵版本：旧批次或自动回退不得充当前版',passed=not version.check(dest)['passed']))
                manifestpath.write_text(json.dumps(version_manifest),encoding='utf-8');learned.write_bytes(before+b'changed')
                checks.append(dict(name='矩阵版本：接受前绑定源变字节必报',passed=not version.check(dest)['passed']))
                learned.write_bytes(before)
            (batch/'定向核验.py').write_text("import sys,json\nfrom pathlib import Path\nMODE="+repr(mode)+"\n"
                "r=Path(sys.argv[sys.argv.index('--root')+1])\n"
                "s=json.loads((r/'学习记录/系统状态.json').read_text(encoding='utf-8-sig'))\n"
                "bad=MODE=='candidate_failure' or (MODE=='after_accept_failure' and s['activeMaintenance'].get('overallAccepted')) or (MODE=='restored_check_failure' and (r/'EV5完整清单.json').is_file())\n"
                "print('EXPLICIT-CONTENT-FIXTURE',not bad)\nraise SystemExit(7 if bad else 0)\n",encoding='utf-8')
            proc=subprocess.run([sys.executable,'-B','-X','utf8',str(batch/'恢复与验收.py')],capture_output=True,text=True,encoding='utf-8',timeout=45)
            final=json.loads((batch/'最终恢复结果.json').read_text(encoding='utf-8-sig'));state=json.loads(statepath.read_text(encoding='utf-8-sig'))
            preserved=learned.read_bytes()==before and state['formalTeachingStarted'] is False and state['formalTeachingStartDate'] is None and state['currentTask']['lastEvidence']=='E017'
            if mode=='normal':
                okay=proc.returncode==0 and final.get('passed') is True and state['activeMaintenance']['overallAccepted'] is True
                restored=Path(final.get('restoreRoot',''));okay=okay and (restored/'learning.snapshot').read_bytes()==before and final.get('deltaSHA256')==hashlib.sha256(Path(final['deltaArchive']).read_bytes()).hexdigest()
            else:
                okay=(proc.returncode!=0 and final.get('passed') is False and state['activeMaintenance']['overallAccepted'] is False
                    and '已实修复核' not in state['currentTask'].get('status','')
                    and '等待用户明确正式开课' not in state['currentTask'].get('nextAction',''))
            item=dict(name='矩阵恢复编排 '+mode+'：'+('空根实际小包解压与回执读回' if mode=='normal' else '失败不得留下接受或passed'),passed=bool(okay and preserved),explicitContentAndReadyStubs=True)
            if not item['passed']:item['error']=proc.stderr[-1000:]
            checks.append(item)
    return dict(passed=all(c['passed'] for c in checks),count=len(checks),checks=checks,realFullArchiveRestored=False,learningRecordWritten=False)


def run_restore(root=None):
    """小型真实目录与ZIP的恢复完整性；ready使用明确桩，不冒称真实大包已恢复。"""
    import tempfile,zipfile,warnings
    root=Path(root or ROOT);o=root/'方案/系统维护/整理记录/20261109-EV5-独立现状评价'
    helper=module('ev5_deep_restore',o/'单包恢复读回.py');checks=[]
    modes=('complete','manifest_only','missing_member','different_zip_bytes','failed_embedded_receipt',
           'wrong_manifest_batch','extra_member','duplicate_member','pseudo_path')
    for mode in modes:
        with tempfile.TemporaryDirectory(prefix='独审恢复-',dir=o) as tmp:
            parent=Path(tmp);destination=parent/'root';destination.mkdir()
            payloads={'snapshot.txt':'实际完整内容'.encode(),
                '方案/系统维护/当前叙述核验.py':b"def check(root,ready=False): return {'passed':True}\n"}
            for rel,data in payloads.items():
                path=destination/rel;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
            receipt=dict(batch=o.name,passed=True,selfContained=True,acceptedInputDigest='独审桩接受输入')
            rp=destination/helper.REL;rp.parent.mkdir(parents=True,exist_ok=True)
            original_receipt=json.dumps(receipt,ensure_ascii=False).encode();rp.write_bytes(original_receipt)
            manifest=dict(batch='错误批次' if mode=='wrong_manifest_batch' else o.name,
                sourceManifest={rel:hashlib.sha256(data).hexdigest() for rel,data in payloads.items()},selfContained=True,prerequisites=[])
            manifest_bytes=json.dumps(manifest,ensure_ascii=False).encode();(destination/'EV5完整清单.json').write_bytes(manifest_bytes)
            archive=parent/'完整包.zip'
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr('EV5完整清单.json',manifest_bytes)
                if mode!='manifest_only':
                    for rel,data in payloads.items():
                        if mode=='missing_member' and rel=='snapshot.txt':continue
                        name='folder/../snapshot.txt' if mode=='pseudo_path' and rel=='snapshot.txt' else rel
                        z.writestr(name,'ZIP内已变'.encode() if mode=='different_zip_bytes' and rel=='snapshot.txt' else data)
                    embedded=dict(receipt,passed=False) if mode=='failed_embedded_receipt' else receipt
                    z.writestr(helper.REL,json.dumps(embedded,ensure_ascii=False).encode())
                    if mode=='extra_member':z.writestr('额外未声明.txt','不在清单')
                    if mode=='duplicate_member':
                        with warnings.catch_warnings():
                            warnings.simplefilter('ignore');z.writestr('snapshot.txt',payloads['snapshot.txt'])
            helper.R=destination
            try:
                result=helper.restore_receipt(archive)
                accepted=result.get('passed') is True
            except (ValueError,AssertionError,KeyError,zipfile.BadZipFile):accepted=False
            passed=(accepted if mode=='complete' else not accepted and rp.read_bytes()==original_receipt)
            checks.append(dict(name='单包成员与字节 '+mode,passed=passed))
    return dict(passed=all(c['passed'] for c in checks),count=len(checks),checks=checks,
        failed=[c['name'] for c in checks if not c['passed']],onlyTemporaryFixtures=True,
        readyWasExplicitStub=True,realFullArchiveRestored=False,learningRecordWritten=False)


if __name__=='__main__':
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8',errors='backslashreplace')
    result=run_restore() if '--restore' in sys.argv else run_deep() if '--deep' in sys.argv else run()
    print(json.dumps(result,ensure_ascii=False,indent=2))
