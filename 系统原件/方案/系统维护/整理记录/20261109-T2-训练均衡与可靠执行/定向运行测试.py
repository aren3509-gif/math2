"""T2容量和运行定向语义测试；仅内存模拟，不写真实学习账或接受状态。"""
from pathlib import Path
import copy, hashlib, importlib.util, json, sys
sys.dont_write_bytecode=True

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file())
OUT=ROOT/'资料/教学备课母本/N1训练与补救'
spec=importlib.util.spec_from_file_location('s2_t2',OUT/'S2训练执行.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
RESULTS=[]

def check(name,fn):
    fn();RESULTS.append(name)

def eq(a,b):assert a==b,(a,b)

def rejected(fn):
    try:fn()
    except (ValueError,AssertionError):return
    raise AssertionError('应拒绝的请求被放行')

def journal(day=25,window=300):
    return {'claims':[],'actualCompletions':[],'dayReadiness':{str(day):dict(windowMinutes=window,evidenceRef='模拟/实际可用窗',
        baselineTasksOnTrack=True,noBlockingDebt=True,higherPriorityNeedsChecked=True,
        requiredTasksAndFeedbackComplete=True,dayEndEvidenceRef='模拟/日末',
        requiredPaperRepairComplete=True,requiredPaperRepairEvidenceRef='模拟/补救核清')}}

def main_record(eid,minutes=None,whole=True):
    e=m.EVENTS[eid]
    r=dict(eventId=eid,actualDay=e['day'],actualMinutes=e['minutes'] if minutes is None else minutes,
        evidenceRef='模拟/原主块/'+eid,timingBasis='timer',completedWholeRange=whole,feedbackCompleted=whole,
        allRequiredOutputsChecked=whole,feedbackEvidenceRef='模拟/原主块反馈/'+eid)
    if e['kind']=='paper':
        standard=r['actualMinutes']>=180
        r.update(submitted=True,submissionEvidenceRef='模拟/交卷/'+eid,
            continuousIndependent=standard,independentMinutes=min(180,r['actualMinutes']),
            interruptions=[] if standard else ['模拟/本次计时在180前中断'],
            continuousEvidenceRef='模拟/单次连续180分钟' if standard else '',
            nonstandardReason='' if standard else '模拟/实际中断，不能拼接标准卷')
    if not whole:r.update(remainingOutputs=['模拟/尚未完整完成的具体动作'],remainingMinutesEstimate=15)
    return r

def prepared(day=25):
    j=journal(day)
    j['actualCompletions'].append(dict(eventId=m.COMMON_PREPARATION,actualDay=1,actualMinutes=20,
        evidenceRef='模拟/前日真实公共准备20',feedbackEvidenceRef='模拟/前日公共准备反馈',
        completedWholeRange=True,feedbackCompleted=True,allRequiredOutputsChecked=True))
    for eid in m.PAPER_MAIN[day]+[f'D{day:02d}-buffer-02']:
        j=m.record_paper_main(j,main_record(eid))
    pe=next(e for e in m.EVENTS.values() if e['day']==day and e['kind']=='paper')
    j['dayReadiness'][str(day)]['requiredPaperRepairReview']=dict(sourcePaperEventId=pe['id'],
        submissionEvidenceRef='模拟/交卷/'+pe['id'],reviewEvidenceRef='模拟/真实逐项核卷',requiredItems=[],noRequiredRepairNeeded=True)
    return j

def prior(j,eid,day=1):
    j['actualCompletions'].append(dict(eventId=eid,actualDay=day,actualMinutes=5,
        completedWholeRange=True,feedbackCompleted=True,evidenceRef='模拟/已正式教且反馈/'+eid))

def required_request(day=25):
    e=next(e for e in m.EVENTS.values() if e['day']==day and e['kind']=='paper')
    member=next(member for t in m.read(OUT/'训练执行索引.json')['types'] for member in t['sequence'] if member['rangeId']==e['rangeIds'][0])
    return dict(taskId='模拟/必要补救一',sourceEventId=e['id'],rangeId=e['rangeIds'][0],
        remainingOutputs=['模拟/具体原问解释','模拟/撤提示接手与反馈'],evidenceRef='模拟/本卷真实断点',
        teacherMaterial=member['answer'],explanationMinutes=10,independentAndFeedbackMinutes=10)

def training_fixture(day=25):
    j=prepared(day)
    t=next(t for t in m.DATA['tasks'] if not t['protected'] and t['earliestDelayedDay']<=day and t['plannedMinutes']<=50
        and not any(t['rangeId'] in e.get('rangeIds',[]) for e in m.EVENTS.values() if e['kind']=='paper')
        and (not t.get('preferredResourceId') or m.resource_day(t['preferredResourceId'])<=day))
    a=dict(evidenceRef='模拟/正式训练需要',formalComplete=True,allPrerequisitesActuallyReady=True,
        needsFullWithdrawalCheck=True,fullEstimateIncludesFeedback=True,lastTaughtDay=1,lastHelpDay=2,
        actualCompleteMinutesEstimate=t['plannedMinutes'])
    return j,t,{'tasks':{t['taskId']:a}}

def test_structure():
    old=json.loads((Path(__file__).parent/'修改前/方案/覆盖与容量/逐日执行事件.json').read_text(encoding='utf-8-sig'))
    eq(len(old['events']),440);eq(len(m.LEDGER['events']),446)
    eq(sum(e['minutes'] for e in m.LEDGER['events']),8919)
    eq(sum(m.MAX.values()),9000)
    for e in old['events']:eq(e,m.EVENTS[e['id']])
    for day in (25,27,28):
        eq(m.BASE[day],300);eq(m.MAX[day],300)
        eq(sum(m.EVENTS[eid]['minutes'] for eid in m.PAPER_MAIN[day]),240)
        eq(m.EVENTS[f'D{day:02d}-buffer-02']['minutes'],10)
        eq(m.EVENTS[f'D{day:02d}-review_spare-02']['minutes'],50)
        d=m.LEDGER['daily'][day-1];eq(d['plannedWindowMinutes'],300)
        for b in d['budgets']:
            eq(b['scheduledMinutes']+b['deferredMinutes'],300)
            eq(b['extensionCapacityMinutes'],50 if b['window']==300 else 0)
        draft=(ROOT/f'资料/教学备课母本/逐日实施稿/第{day}天.md').read_text(encoding='utf-8-sig')
        assert ('300分钟窗口：排入300分钟' in draft) if day in (25,27) else ('|300|300|' in draft)
    eq(m.EVENTS['D29-paper-01']['day'],28)

def test_windows():
    for d in (25,27,28):
        for window,amount in ((180,0),(240,0),(250,0),(260,10),(280,30),(300,50)):
            j=journal(d,window);eq(m.maximum(m.PAPER_POOLS[d],j),amount)
            eq(m.maximum(f'S2-D{d:02d}-headroom',j),0)

def test_real_gate():
    j=journal();eq(m.available_for_training(m.PAPER_POOLS[25],j),0)
    j=prepared();eq(m.available_for_training(m.PAPER_POOLS[25],j),50)
    del j['paperMainUsage']['D25-paper-01'];eq(m.available_for_training(m.PAPER_POOLS[25],j),0)
    j=prepared();del j['paperMainUsage']['D25-buffer-02'];eq(m.available_for_training(m.PAPER_POOLS[25],j),0)
    j=prepared();del j['dayReadiness']['25']['requiredPaperRepairReview'];eq(m.available_for_training(m.PAPER_POOLS[25],j),0)
    j=prepared();j['dayReadiness']['25']['noBlockingDebt']=False;eq(m.available_for_training(m.PAPER_POOLS[25],j),0)
    j=prepared();j['dayReadiness']['25']['requiredPaperRepairReview']['requiredItems']=[dict(rangeId='x',claimTaskId='not-done',evidenceRef='无实际结果')]
    eq(m.available_for_training(m.PAPER_POOLS[25],j),0)
    j=prepared();j['baselineUsage']={'D01-question-01':dict(actualDay=1,actualMinutes=10,evidenceRef='模拟/真实旧断点',remainingOutputs=['未完原问'],remainingMinutesEstimate=10)}
    eq(m.available_for_training(m.PAPER_POOLS[25],j),0)
    j=prepared();j['paperMainUsage']['D25-paper-01']['unattemptedRangeIds']=[m.EVENTS['D25-paper-01']['rangeIds'][0]]
    eq(m.available_for_training(m.PAPER_POOLS[25],j),0)

def test_overrun():
    j=prepared();j=m.record_paper_main(j,main_record('D25-paper_teach-01',45))
    eq(m.maximum(m.PAPER_POOLS[25],j),30);eq(m.maximum('S2-D25-headroom',j),0)
    j['claims'].append(dict(taskId='模拟/已占30',rangeId='模拟',phase='training',resourceId=m.PAPER_POOLS[25],minutes=30,status='reserved'))
    eq(m.remaining(m.PAPER_POOLS[25],j),0);eq(m.check_journal(j),[])
    j=m.record_paper_main(j,main_record('D25-paper_teach-01',80));assert m.check_journal(j)
    eq(m.select(25,{'tasks':{}},j),None)
    rejected(lambda:m.record_baseline(j,main_record('D25-paper-01')))
    false_standard=main_record('D25-paper-01',120);false_standard.update(continuousIndependent=True,independentMinutes=180)
    rejected(lambda:m.record_paper_main(j,false_standard))
    rejected(lambda:m.record_paper_main(j,main_record('D25-paper-01',210)))
    r=main_record('D25-paper-01',210);r.update(independentMinutes=180,outOfTimeMinutes=30,outOfTimeEvidenceRef='模拟/到时后提交超时')
    n=m.record_paper_main(prepared(),r);eq(m.maximum(m.PAPER_POOLS[25],n),20)

def test_same_day_resume():
    j=prepared();j['dayReadiness']['25']['noBlockingDebt']=False
    j=m.record_paper_main(j,main_record('D25-paper_teach-01',35,False))
    eq(m.maximum(m.PAPER_POOLS[25],j),40)
    rejected(lambda:m.reserve_resume('D25-paper_teach-01',25,m.PAPER_POOLS[25],10,j,'模拟/续做需要'))
    n=m.reserve_resume('D25-paper_teach-01',25,m.PAPER_POOLS[25],15,j,'模拟/续做需要')
    eq(m.remaining(m.PAPER_POOLS[25],n),25)
    rejected(lambda:m.reserve_resume('D25-paper_teach-01',25,m.PAPER_POOLS[25],15,n,'模拟/重复续做'))
    n=m.record_result(n,dict(taskId='D25-paper_teach-01',actualDay=25,actualMinutes=15,evidenceRef='模拟/续做真实完成',completedWholeRange=True,feedbackCompleted=True))
    eq(m.remaining(m.PAPER_POOLS[25],n),25)
    rejected(lambda:m.record_paper_main(n,main_record('D25-paper_teach-01',50)))
    j=prepared();j=m.record_paper_main(j,main_record('D25-paper-01',180,False))
    eq(m.available_for_training(m.PAPER_POOLS[25],j),0)
    rejected(lambda:m.reserve_resume('D25-paper-01',25,m.PAPER_POOLS[25],15,j,'模拟/不能延长原卷计时'))

def test_required_priority():
    j=prepared();j['dayReadiness']['25']['noBlockingDebt']=False;q=required_request()
    rejected(lambda:m.reserve_required_paper_repair(25,j,q))
    for dep in m.EVENTS[q['sourceEventId']]['knowledgePrerequisiteEventIds']:prior(j,dep)
    bad=copy.deepcopy(q);bad['teacherMaterial']='资料/教学备课母本/N1训练与补救/训练执行入口.md'
    rejected(lambda:m.reserve_required_paper_repair(25,j,bad))
    n=m.reserve_required_paper_repair(25,j,q);eq(m.remaining(m.PAPER_POOLS[25],n),30)
    eq(m.available_for_training(m.PAPER_POOLS[25],n),0)
    q2=copy.deepcopy(q);q2['taskId']='模拟/换ID的重复缺口'
    rejected(lambda:m.reserve_required_paper_repair(25,n,q2))
    q2=required_request(27);rejected(lambda:m.reserve_required_paper_repair(25,j,q2))
    n=m.record_result(n,dict(taskId=q['taskId'],actualDay=25,actualMinutes=20,rangeId=q['rangeId'],evidenceRef='模拟/补救已实做且反馈',completedWholeRange=True,feedbackCompleted=True))
    assert not any(x['eventId']==q['sourceEventId'] for x in n['actualCompletions'])
    n['dayReadiness']['25']['noBlockingDebt']=True
    n['dayReadiness']['25']['requiredPaperRepairReview']['requiredItems']=[dict(rangeId=q['rangeId'],claimTaskId=q['taskId'],evidenceRef='模拟/补救已实做且反馈')]
    eq(m.available_for_training(m.PAPER_POOLS[25],n),30)

def test_training_identity():
    j,t,e=training_fixture();card=m.select(25,e,j);assert card;eq(card['resourceId'],m.PAPER_POOLS[25])
    j['claims'].append({k:v for k,v in card.items() if k not in ('studentPayload','teacherAnswerAfterSubmission','failure','minuteBreakdown')})
    eq(m.select(25,e,j),None)
    j,t,e=training_fixture();e['tasks'][t['taskId']]['allPrerequisitesActuallyReady']=False;eq(m.select(25,e,j),None)
    p={'parentId':'M2-2022-Q01','rangeId':'M2-2022-Q01-WHOLE'}
    assert m.rid_requires_submitted_paper(25,p,prepared())
    p={'parentId':'M2-2021-Q01','rangeId':'M2-2021-Q01-WHOLE'}
    assert not m.rid_requires_submitted_paper(25,p,prepared())

def test_practice():
    task=m.read(OUT/'T1专项训练/任务索引.json')['tasks'][0];j=prepared()
    req=dict(evidenceRef='模拟/公共专项训练需要',trainingNeed='模拟/完整接手',fullEstimateIncludesFeedback=True,actualCompleteMinutesEstimate=task['plannedMinutes'])
    rejected(lambda:m.reserve_practice(task['taskId'],25,j,req))
    for eid in task['prerequisites']:prior(j,eid)
    n=m.reserve_practice(task['taskId'],25,j,req);eq(n['claims'][-1]['resourceId'],m.PAPER_POOLS[25])
    rejected(lambda:m.reserve_practice(task['taskId'],25,n,req))
    assert m.practice_view(task['taskId'],n)['studentPayload']['selfComposedTaskId']==task['taskId']

def test_interrupted_paper_identity():
    j=journal()
    for eid in m.PAPER_MAIN[25]+['D25-buffer-02']:
        r=main_record(eid,150,False) if m.EVENTS[eid]['kind']=='paper' else main_record(eid)
        if m.EVENTS[eid]['kind']=='paper':r.update(submitted=False,submissionEvidenceRef='',remainingMinutesEstimate=30)
        j=m.record_paper_main(j,r)
    rejected(lambda:m.reserve_resume('D25-paper-01',25,m.PAPER_POOLS[25],30,j,'模拟/150+隔时30不能拼连续卷'))
    no_identity=main_record('D25-paper-01');no_identity.pop('continuousIndependent')
    rejected(lambda:m.record_paper_main(j,no_identity))
    rejected(lambda:m.record_paper_main(j,main_record('D25-paper-01')))
    # 旧版本已预留的错误纸卷续做，也必须保留真实段量并降为非标准身份。
    j['claims'].append(dict(taskId='D25-paper-01',originEventId='D25-paper-01',rangeId=m.EVENTS['D25-paper-01']['rangeIds'][0],
        phase='resume',purpose='baseline-resume',resourceId=m.PAPER_POOLS[25],minutes=30,status='reserved',segment=1))
    n=m.record_result(j,dict(taskId='D25-paper-01',actualDay=25,actualMinutes=30,evidenceRef='模拟/历史隔时续做真实30',
        completedWholeRange=True,feedbackCompleted=True,submitted=True,submissionEvidenceRef='模拟/非标准交卷'))
    eq(n['claims'][-1]['actualMinutes'],30);eq(m.complete(n,'D25-paper-01'),False)
    eq(n['actualCompletions'],[]);eq(n['submissionHistory'][-1]['standardPaperCompleted'],False)
    assert n['submissionHistory'][-1]['rangeId']!=m.EVENTS['D25-paper-01']['rangeIds'][0]
    n['dayReadiness']['25']['requiredPaperRepairReview']=dict(sourcePaperEventId='D25-paper-01',
        submissionEvidenceRef='模拟/非标准交卷',reviewEvidenceRef='模拟/已核',requiredItems=[],noRequiredRepairNeeded=True)
    eq(m.paper_optional_ready(25,n),False);assert m.paper_submitted(25,n)
    # 150分钟实际中断并交卷可如实保存，用具体原问补救，不能变成标准成绩。
    early=main_record('D25-paper-01',150,True);early['unattemptedRangeIds']=[m.EVENTS['D25-paper-01']['rangeIds'][0]]
    p=m.record_paper_main(journal(),early);eq(p['paperMainUsage']['D25-paper-01']['standardPaperCompleted'],False)
    assert m.paper_submitted(25,p);eq(m.complete(p,'D25-paper-01'),False)
    assert m.complete(prepared(),'D25-paper-01')

def test_delivery_rechecks_and_partial_recovery():
    bank=m.read(OUT/'T1专项训练/任务索引.json')['tasks'];j=prepared()
    for tid in ('T2-D','T2-E'):
        task=next(t for t in bank if t['taskId']==tid)
        for eid in task['prerequisites']:prior(j,eid)
        j=m.reserve_practice(tid,25,j,dict(evidenceRef='模拟/专项需要/'+tid,trainingNeed='完整练习',
            fullEstimateIncludesFeedback=True,actualCompleteMinutesEstimate=task['plannedMinutes']))
    assert m.practice_view('T2-E',j)['continuationOnly'] is False
    n=m.record_result(j,dict(taskId='T2-D',actualDay=25,actualMinutes=30,evidenceRef='模拟/D真实30超时4',completedWholeRange=True,feedbackCompleted=True))
    assert m.check_journal(n);rejected(lambda:m.practice_view('T2-E',n))
    # 已真实开始的题继续保留净题与断点，带超时预警，不发一个新独立尝试。
    n=m.record_result(j,dict(taskId='T2-D',actualDay=25,actualMinutes=30,evidenceRef='模拟/D真实部分30',
        completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['模拟/原题余下结论及核答'],lastEstablishedStep='模拟/已列出原式'))
    card=m.practice_view('T2-D',n);assert card['continuationOnly'] and card['notNewIndependentAttempt']
    assert card['capacityAlerts'];eq(card['studentPayload']['phase'],'resume');assert card['remainingOutputs']
    rejected(lambda:m.practice_view('T2-E',n))
    p=copy.deepcopy(j);p['dayReadiness']['25']['requiredPaperRepairComplete']=False
    rejected(lambda:m.practice_view('T2-E',p))
    p=copy.deepcopy(j);p['actualCompletions']=[];rejected(lambda:m.practice_view('T2-E',p))
    p=copy.deepcopy(j);p['baselineUsage']={'D01-question-01':dict(actualDay=1,actualMinutes=10,evidenceRef='模拟/新发现真实高优先欠账',remainingOutputs=['原问未完'])}
    rejected(lambda:m.practice_view('T2-E',p))

def test_common_preparation_five_hour():
    j=journal();j=m.record_paper_main(j,main_record('D25-opening-01'))
    eq(m.paper_start_ready(25,j),False)
    rejected(lambda:m.record_paper_main(j,main_record('D25-paper-01')))
    p=prepared();p['actualCompletions']=[x for x in p['actualCompletions'] if x['eventId']!=m.COMMON_PREPARATION]
    eq(m.paper_optional_ready(25,p),False)
    trace=dict(eventId=m.COMMON_PREPARATION,actualDay=25,actualMinutes=20,timingBasis='timer',
        evidenceRef='模拟/本日空白页完整公共演练',feedbackEvidenceRef='模拟/本日公共演练核答反馈',
        completedWholeRange=True,feedbackCompleted=True,allRequiredOutputsChecked=True,
        materialKind='blank',materialEvidenceRef='模拟/实际使用空白页，不触碰预留卷')
    r=main_record('D25-opening-01',25);r['commonPreparation']=trace
    n=m.record_paper_main(j,r);assert m.common_preparation_complete(n,25) and m.paper_start_ready(25,n)
    eq(m.maximum(m.PAPER_POOLS[25],n),30);eq(m.paper_overrun(25,n),20)
    n=m.record_paper_main(n,r)
    eq(sum(x.get('eventId')==m.COMMON_PREPARATION for x in n['actualCompletions']),1)
    rejected(lambda:m.record_paper_main(n,main_record('D25-opening-01',5)))
    no_trace=main_record('D25-opening-01',25);rejected(lambda:m.record_paper_main(n,no_trace))
    wrong=copy.deepcopy(r);wrong['commonPreparation']['eventId']='D25-paper-01'
    rejected(lambda:m.record_paper_main(j,wrong))
    wrong=copy.deepcopy(r);wrong['actualMinutes']=24;rejected(lambda:m.record_paper_main(j,wrong))
    wrong=copy.deepcopy(r);wrong['commonPreparation']['materialKind']='protected-paper';rejected(lambda:m.record_paper_main(j,wrong))
    # 公共准备真实超时必须如实记，开场累计覆盖真实段量，池按实际超额扣回。
    slow=copy.deepcopy(r);slow['actualMinutes']=30;slow['commonPreparation']['actualMinutes']=25
    slow_j=m.record_paper_main(j,slow);eq(m.maximum(m.PAPER_POOLS[25],slow_j),25)
    eq(next(x for x in slow_j['actualCompletions'] if x['eventId']==m.COMMON_PREPARATION)['actualMinutes'],25)
    slow_j=m.record_paper_main(slow_j,slow)
    eq(sum(x.get('eventId')==m.COMMON_PREPARATION for x in slow_j['actualCompletions']),1)
    undercount=copy.deepcopy(slow);undercount['actualMinutes']=29
    rejected(lambda:m.record_paper_main(j,undercount))
    for bad_minutes in (19,float('inf'),float('nan'),True):
        invalid=copy.deepcopy(r);invalid['commonPreparation']['actualMinutes']=bad_minutes
        rejected(lambda:m.record_paper_main(j,invalid))
    rejected(lambda:m.record_paper_main(slow_j,main_record('D25-opening-01',30)))
    changed=copy.deepcopy(slow);changed['commonPreparation']['actualMinutes']=20
    rejected(lambda:m.record_paper_main(slow_j,changed))
    # 本日260主块含补准备20，原25+10只后置至恢复后，仍计原位，不另扣池35。
    for eid in m.PAPER_MAIN[25]:
        if m.EVENTS[eid]['kind'] not in ('opening','paper_teach','paper_handoff'):n=m.record_paper_main(n,main_record(eid))
    n=m.record_paper_main(n,main_record('D25-buffer-02'))
    for eid in ('D25-paper_teach-01','D25-paper_handoff-01'):n=m.record_paper_main(n,main_record(eid))
    eq(sum(x['actualMinutes'] for x in n['paperMainUsage'].values()),270)
    eq(m.maximum(m.PAPER_POOLS[25],n),30);eq(n['claims'],[])
    n['dayReadiness']['25']['requiredPaperRepairReview']=dict(sourcePaperEventId='D25-paper-01',
        submissionEvidenceRef='模拟/交卷/D25-paper-01',reviewEvidenceRef='模拟/实际核卷',requiredItems=[],noRequiredRepairNeeded=True)
    assert m.paper_optional_ready(25,n);eq(260+10+m.maximum(m.PAPER_POOLS[25],n),300)
    # 公共准备完成后另一卷只做原开场5，不可重复收费。
    n['dayReadiness']['27']=copy.deepcopy(journal(27)['dayReadiness']['27'])
    duplicate=main_record('D27-opening-01',25);duplicate['commonPreparation']=dict(trace,actualDay=27)
    rejected(lambda:m.record_paper_main(n,duplicate))
    n=m.record_paper_main(n,main_record('D27-opening-01'));eq(m.paper_overrun(27,n),0)
    # 本次新增S2接续不把240窗15余量硬装进后置35；旧225窗口事实保留。
    short=journal(window=240);rejected(lambda:m.record_paper_main(short,r));eq(240-225,15);assert 15<25+10
    eq(m.maximum(m.PAPER_POOLS[25],short),0)

def test_no_real_write():
    state=m.read(ROOT/'学习记录/系统状态.json');assert state.get('formalTeachingStarted') is False
    rejected(lambda:m.transact(lambda j:j))

if __name__=='__main__':
    watched=[m.JOURNAL,m.EVIDENCE,ROOT/'学习记录/系统状态.json']
    before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in watched}
    for fn in (test_structure,test_windows,test_real_gate,test_overrun,test_same_day_resume,test_required_priority,test_training_identity,test_practice,test_interrupted_paper_identity,test_delivery_rechecks_and_partial_recovery,test_common_preparation_five_hour,test_no_real_write):check(fn.__name__,fn)
    eq(before,{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in watched})
    print(json.dumps(dict(passed=True,scope='仅内存模拟；不是本轮总验收或学习结果',groups=len(RESULTS),checks=RESULTS,realJournalsUnchanged=True),ensure_ascii=False,indent=2))
