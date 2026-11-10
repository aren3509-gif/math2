"""T4训练与容量纯内存回归；不写真实学习账。"""
from pathlib import Path
import importlib.util,json,copy,hashlib,sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[4]
B='资料/教学备课母本/N1训练与补救/'

def run(root=ROOT,fixture_consumer=None):
 root=Path(root);sp=importlib.util.spec_from_file_location('t4_training_runtime',root/(B+'S2训练执行.py'));s=importlib.util.module_from_spec(sp);sp.loader.exec_module(s)
 protected=[B+'S2实际占用账.json',B+'S2训练实证.json','学习记录/系统状态.json']
 digests={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in protected};checks=[]
 def check(name,value):
  if not value:raise AssertionError(name)
  checks.append(name)
 def rejects(name,call):
  try:call()
  except (ValueError,AssertionError,KeyError):checks.append(name);return
  raise AssertionError('未拒绝:'+name)
 def readiness(day):
  return dict(windowMinutes=300,baselineTasksOnTrack=True,noBlockingDebt=True,higherPriorityNeedsChecked=True,evidenceRef='fixture-ready-'+str(day),
   requiredPaperRepairComplete=True,requiredPaperRepairEvidenceRef='fixture-repair-clear')
 def fixture(day,ids):
  j=dict(dayReadiness={str(d):readiness(d) for d in range(1,31)},actualCompletions=[],claims=[],partialWork=[],displacements=[],paperMainUsage={})
  for e in s.LEDGER['events']:
   if e['day']<day and e['kind']!='paper':j['actualCompletions'].append(dict(eventId=e['id'],actualDay=e['day'],actualMinutes=e['minutes'],completedWholeRange=True,feedbackCompleted=True,evidenceRef='event-'+e['id'],allRequiredOutputsChecked=True,feedbackEvidenceRef='feedback-'+e['id']))
  for r in j['actualCompletions']:
   if r['eventId'] in ('D09-question-08','D18-question-01'):
    r.update(wholeRangeCorrect=True,allOriginalRequirementsAccountedFor=True,studentOriginalWorkRef='原前问真实原答-'+r['eventId'])
  if day in s.PAPER_POOLS:
   for eid in s.PAPER_MAIN[day]+[f'D{day:02d}-buffer-02']:
    e=s.EVENTS[eid];r=dict(eventId=eid,actualDay=day,actualMinutes=e['minutes'],completedWholeRange=True,feedbackCompleted=True,evidenceRef='main-'+eid,feedbackEvidenceRef='main-feedback-'+eid)
    if e['kind']=='paper':r.update(continuousIndependent=True,independentMinutes=180,interruptions=[],continuousEvidenceRef='continuous',submitted=True,submissionEvidenceRef='submitted-'+eid)
    j['paperMainUsage'][eid]=r
   pe=next(e['id'] for e in s.LEDGER['events'] if e['day']==day and e['kind']=='paper')
   j['dayReadiness'][str(day)]['requiredPaperRepairReview']=dict(sourcePaperEventId=pe,submissionEvidenceRef='submitted-'+pe,reviewEvidenceRef='review',requiredItems=[],noRequiredRepairNeeded=True)
  evidence={'tasks':{}}
  for tid in ids:
   t=s.T4_TASKS[tid];p=s.retention_package(t);eid=t['taughtSourceEventId'];d=s.EVENTS[eid]['day']
   r=dict(eventId=eid,rangeId=t['rangeId'],actualDay=d,actualMinutes=s.EVENTS[eid]['minutes'],completedWholeRange=True,feedbackCompleted=True,
     evidenceRef='correct-source-'+tid,studentOriginalWorkRef='student-original-'+tid,feedbackEvidenceRef='source-feedback-'+tid,
     allOriginalRequirementsAccountedFor=True,allAttemptHelpAccountedFor=True,helpThisAttempt=False,wholeRangeCorrect=True,
     outputJudgements=[dict(requiredOutput=o,status='correct',studentExcerpt='fixture实际原答片段',reason='fixture逐条件核对') for o in p['requiredOutputs']])
   j['actualCompletions']=[x for x in j['actualCompletions'] if x.get('eventId')!=eid]+[r]
   evidence['tasks'][tid]=dict(evidenceRef='need-'+tid,formalComplete=True,allPrerequisitesActuallyReady=True,needsFullWithdrawalCheck=True,
    fullEstimateIncludesFeedback=True,lastTaughtDay=d,lastHelpDay=d,helpEvidenceRef=r['feedbackEvidenceRef'],sourceEvidenceRef=r['evidenceRef'],actualCompleteMinutesEstimate=t['plannedMinutes'])
  return j,evidence
 def record(card,correct=True,helped=False):
  tid=card['taskId'];t=s.T4_TASKS[tid];p=s.retention_package(t);day=s.resource_day(card['resourceId'])
  r=dict(taskId=tid,claimId=card['claimId'],actualDay=day,actualMinutes=card['minutes'],evidenceRef='answer-'+tid,studentOriginalWorkRef='student-'+tid,
    completedWholeRange=True,feedbackCompleted=True,feedbackEvidenceRef='feedback-'+tid,allAttemptHelpAccountedFor=True,helpThisAttempt=helped,
    allOriginalRequirementsAccountedFor=True,wholeRangeCorrect=correct,wholeRangeIndependent=not helped,
    outputJudgements=[dict(requiredOutput=o,status='correct' if correct else 'unknown',studentExcerpt='保留实际原图引用/可辨部分',reason='逐项核答' if correct else '字迹未明确') for o in p['requiredOutputs']])
  if helped:r.update(lastHelpDay=day,helpEvidenceRef='current-help')
  return r

 if fixture_consumer is not None:fixture_consumer(s,fixture,record)

 check('当前事件与资源投影8932/9000/68一致',sum(x['minutes'] for x in s.LEDGER['events'])==s.DATA['baselineMinutes']==8932 and s.DATA['maximumWindowMinutes']==9000 and s.CAPACITY['summary']['headroomMinutes']==68)
 routes=s.read(root/(B+'T3原题动作路线.json'))
 before_routes=s.read(root/'方案/系统维护/整理记录/20261109-T4-适配与可靠交付/修改前'/B/'T3原题动作路线.json')
 check('原T3八路线全部原站身份与预算逐字保留',all(a['stations']==b['stations'] for a,b in zip(before_routes['routes'],routes['routes'])) and len(routes['routes'])==8)
 check('T3现行概念源及原站源指纹读回一致',all(hashlib.sha256((root/r['earlierConcreteTeaching']['source']).read_bytes()).hexdigest()==r['earlierConcreteTeaching']['sha256']
  and all(hashlib.sha256((root/f['path']).read_bytes()).hexdigest()==f['sha256'] for st in r['stations'] for f in st.get('sourceBindings',[])) for r in routes['routes']))
 if s.read(root/'学习记录/系统状态.json').get('formalTeachingStarted') is not True:
  rejects('正式未开课实际写账入口拒绝且不触碰真实账',lambda:s.transact(lambda value:value))
 for tid in s.T4_TASKS:
  t=s.T4_TASKS[tid];p=s.retention_package(t)
  check(tid+'实物完整范围与估时逐动作一致',p['fullOriginalRange'] and sum(x['minutes'] for x in p['minuteBreakdown'])==t['plannedMinutes'] and p['requiredOutputs']==t['t4RequiredOutputs'])
 j,e=fixture(6,['S2-M04']);card=s.select(6,e,j)
 check('D6实选M04完整保持17且不释放D23',card['taskId']=='S2-M04' and card['minutes']==17 and card['resourceId']=='S2-D06-headroom' and s.maximum('S2-D23-headroom',j)==0)
 j=s.reserve_selection(6,e,j);check('D6预留后余量13',s.remaining('S2-D06-headroom',j)==13)
 rejects('D6已有M04不能再前移26',lambda:s.reserve_forward(6,j))
 jf,ef=fixture(6,['S2-M04']);jf['dayReadiness']['6'].update(t4PriorityRetentionDeferred=True,t4PriorityRetentionDeferredEvidenceRef='实际选择旧前移并保留保持未排')
 # 前移所需本日及更早前置证据按真实事件列表补齐。
 for eid in ('D08-question-02','D11-question-05'):
  for dep in set(s.EVENTS[eid].get('knowledgePrerequisiteEventIds',[])+s.EVENTS[eid].get('budgetDependsOnEventIds',[])):
   if not s.complete(jf,dep):jf['actualCompletions'].append(dict(eventId=dep,actualDay=min(6,s.EVENTS[dep]['day']),actualMinutes=s.EVENTS[dep]['minutes'],completedWholeRange=True,feedbackCompleted=True,evidenceRef='forward-prior-'+dep))
 jf=s.reserve_forward(6,jf);check('旧26前移预留不释放D23',s.remaining('S2-D06-headroom',jf)==4 and s.maximum('S2-D23-headroom',jf)==0)
 check('旧26占用后不再发M04',s.select(6,ef,jf) is None)
 for day,tid,minutes,floor in [(25,'S2-F07',23,20),(27,'S2-V01',17,20),(28,'S2-A17',14,19)]:
  j,e=fixture(day,[tid]);card=s.select(day,e,j)
  check(tid+'实际优先取足额完整包',card and card['taskId']==tid and card['minutes']==minutes)
  selected=copy.deepcopy(j);selected['claims'].append({k:v for k,v in card.items() if k not in ('studentPayload','teacherAnswerAfterSubmission','failure','minuteBreakdown')})
  check(tid+'select与最终发送负载完全一致',s.retention_view(tid,selected)['studentPayload']==card['studentPayload'])
  j=s.reserve_selection(day,e,j);card=j['claims'][0];view=s.retention_view(tid,j)
  check(tid+'发送重核且不暴露教师路线',view['studentPayload']['s2ClaimId']==j['claims'][0]['claimId'] and 'teacherPackage' not in view['studentPayload'])
  check(tid+'独立负载不夹带教师所求核答清单',set(view['studentPayload'])=={'questionIds','phase','text','request','s2TaskId','s2ClaimId','s2EvidenceFingerprint'})
  check(str(day)+'日必要保底仍完整',s.paper_guard_hold(s.PAPER_POOLS[day],j)==floor and s.remaining(s.PAPER_POOLS[day],j)>=floor)
  later=copy.deepcopy(j);src=copy.deepcopy(later['actualCompletions'][-1]);src.update(actualDay=day-1,evidenceRef='later-unclear',wholeRangeCorrect=False)
  later.setdefault('submissionHistory',[]).append(src)
  rejects(tid+'最终发送拒绝回选旧正确来源',lambda:s.retention_view(tid,later))
  overtime=copy.deepcopy(j);opening=next(eid for eid in s.PAPER_MAIN[day] if s.EVENTS[eid]['kind']=='opening');overtime['paperMainUsage'][opening]['actualMinutes']+=40
  rejects(tid+'真实主块超时后拒绝旧预留发题',lambda:s.retention_view(tid,overtime))
  good=s.record_result(j,record(card));check(tid+'独立完整正确才得保持',good['submissionHistory'][-1]['completeRetentionPassed'] is True)
  unclear=s.record_result(j,record(card,False));check(tid+'字迹未明不授完整保持',unclear['submissionHistory'][-1]['completeRetentionPassed'] is False and s.unresolved_started_debt(day,unclear))
  helped=s.record_result(j,record(card,True,True));check(tid+'受助全对不授完整保持',helped['submissionHistory'][-1]['completeRetentionPassed'] is False)
  incomplete=record(card);incomplete['outputJudgements']=[];rejects(tid+'完整提交不能省全部所求判断',lambda:s.record_result(j,incomplete))
 jc,ec=fixture(25,['S2-F07']);jc=s.reserve_selection(25,ec,jc);original=jc['claims'][0]
 jc=s.record_result(jc,record(original,False));saved=copy.deepcopy(jc['submissionHistory'][0])
 jc=s.reserve_resume('S2-F07',25,s.PAPER_POOLS[25],6,jc,'真实同题自查订正含反馈6')
 correction=jc['claims'][-1];rr=record(correction);rr['wholeRangeIndependent']=False
 jc=s.record_result(jc,rr)
 check('同题无帮助订正保留错答且不伪造帮助或新独立',jc['submissionHistory'][0]==saved and jc['submissionHistory'][-1]['helpThisAttempt'] is False and jc['submissionHistory'][-1]['completeRetentionPassed'] is False and jc['submissionHistory'][-1]['totalAttemptMinutes']==29)
 j,e=fixture(28,['S2-A17','S2-D10']);j=s.reserve_selection(28,e,j)
 check('D28先A17后D10',j['claims'][0]['taskId']=='S2-A17' and s.select(28,e,j)['taskId']=='S2-D10')
 j=s.reserve_selection(28,e,j)
 check('D28两个完整保持14+17恰留必要保底19',sum(c['minutes'] for c in j['claims'])==31 and s.remaining(s.PAPER_POOLS[28],j)==19 and not s.check_journal(j))
 check('D28保底未解除不授可选练余额',s.available_for_training(s.PAPER_POOLS[28],j)==0)
 over,eover=fixture(28,['S2-A17','S2-D10']);over=s.reserve_selection(28,eover,over);first=over['claims'][0]
 over=s.record_result(over,dict(record(first),actualMinutes=17))
 check('D28首包超3分钟后第二完整17拒发',s.select(28,eover,over) is None and not s.check_journal(over))
 pe=next(x for x in s.LEDGER['events'] if x['kind']=='paper' and x['day']==28);original_range=pe['rangeIds'][0]
 member=next(z for t in s.read(s.OUT/'训练执行索引.json')['types'] for z in t['sequence'] if z['rangeId']==original_range)
 over['dayReadiness']['28']['noBlockingDebt']=False
 repaired=s.reserve_required_paper_repair(28,over,dict(taskId='required-current-paper',sourceEventId=pe['id'],rangeId=original_range,
  remainingOutputs=['本卷原问最早实际断点'],teacherMaterial=member['answer'],evidenceRef='真实必要补救缺口',explanationMinutes=9,independentAndFeedbackMinutes=10))
 check('必要补救可用19保底且不反向要求无欠账',s.used(s.PAPER_POOLS[28],repaired)==36 and s.paper_guard_hold(s.PAPER_POOLS[28],repaired)==0 and not s.check_journal(repaired))
 for tid,t in s.T4_TASKS.items():
  jd,ed=fixture(t['t4PriorityDay'],[tid]);jd=s.reserve_selection(t['t4PriorityDay'],ed,jd);card=jd['claims'][0]
  for index in range(len(t['t4RequiredOutputs'])):
   missing=record(card);missing['outputJudgements'].pop(index)
   rejects(tid+'缺第'+str(index+1)+'项完整所求不给通过',lambda missing=missing,jd=jd:s.record_result(jd,missing))
 for tid,eid in [('S2-A17','D18-question-01'),('S2-F07','D09-question-08')]:
  t=s.T4_TASKS[tid];jd,ed=fixture(t['t4PriorityDay'],[tid]);jd['actualCompletions']=[x for x in jd['actualCompletions'] if x.get('eventId')!=eid]
  rejects(tid+'缺真实前问不假借结果',lambda tid=tid,t=t,jd=jd,ed=ed:s.validate_retention_claim(t,t['t4PriorityDay'],ed['tasks'][tid],jd))
 # 显式必要补救预留会占同一保底，不在remaining中再次扣19。
 j0,e0=fixture(25,['S2-F07']);rid=s.PAPER_POOLS[25];j0['claims'].append(dict(taskId='required-fixture',rangeId='fixture-range',phase='required-paper-repair',purpose='required-paper-repair',resourceId=rid,minutes=20,status='committed',actualMinutes=20,evidenceRef='actual-required-repair'))
 check('必要补救实耗抵保底一次而非重复扣20',s.paper_guard_hold(rid,j0)==0 and s.available_for_training(rid,j0,'S2-F07')==30)
 j1=s.reserve_selection(25,e0,j0);check('补救20加保持23总43而非63',s.used(rid,j1)==43 and not s.check_journal(j1))
 # 旧自编claim和其resume仍受本轮保底约束。
 legacy=copy.deepcopy(j);legacy['claims'].append(dict(taskId='T2-D',canonicalQuestionId='T2-D',rangeId='T2-D-WHOLE',phase='self-composed-full-practice',resourceId=s.PAPER_POOLS[28],minutes=1,status='reserved'))
 check('旧practice claim不能绕过保底',any('保底' in x for x in s.check_journal(legacy)))
 rejects('practice_view最终拒绝旧claim侵保底',lambda:s.practice_view('T2-D',legacy))
 jr,er=fixture(27,['S2-V01']);jr['claims'].append(dict(taskId='T2-D',canonicalQuestionId='T2-D',rangeId='T2-D-WHOLE',phase='self-composed-full-practice',resourceId=s.PAPER_POOLS[25],minutes=26,status='in_progress',actualMinutes=10,evidenceRef='partial',remainingOutputs=['原问尚缺']))
 rejects('practice resume31不能侵D27保底20',lambda:s.reserve_resume('T2-D',27,s.PAPER_POOLS[27],31,jr,'actual-resume'))
 for day,floor,free in [(25,20,7),(27,20,13),(28,19,0)]:
  jp,ep=fixture(day,[])
  check(str(day)+'日可选练不能抢走未预留优先保持',s.available_for_training(s.PAPER_POOLS[day],jp)==free)
  jp['dayReadiness'][str(day)]['t4PriorityDeferrals']={r['taskId']:dict(evidenceRef='空泛延期',reason='跳过') for r in s.T4_PLAN['routes'] if r['day']==day}
  check(str(day)+'日空泛延期无具体原问债不释放',s.available_for_training(s.PAPER_POOLS[day],jp)==free)
 jd,ed=fixture(25,['S2-F07']);route=next(x for x in s.T4_PLAN['routes'] if x['taskId']=='S2-F07')
 debt=dict(evidenceRef='真实路线替代依据',reason='真实当前需要选择另一完整任务，原问保持仍未完成',rangeId=route['rangeId'],
  remainingOutputs=s.T4_TASKS['S2-F07']['t4RequiredOutputs'],sourceEvidenceRef=ed['tasks']['S2-F07']['sourceEvidenceRef'],returnStatus='not-funded',notCompleted=True)
 jd['dayReadiness']['25']['t4PriorityDeferrals']={'S2-F07':debt}
 check('明确延期保留原问债后仅释放优先量不释放保底',s.available_for_training(s.PAPER_POOLS[25],jd)==30 and s.paper_guard_hold(s.PAPER_POOLS[25],jd)==20)
 changed=copy.deepcopy(jd['actualCompletions'][-1]);changed.update(actualDay=24,evidenceRef='较新实际帮助/答卷')
 jd.setdefault('submissionHistory',[]).append(changed)
 check('来源变化后旧延期不继续释放优先量',s.priority_hold(s.PAPER_POOLS[25],jd)==23)
 # Astra冻结独审的三个精确反例及相邻边界。
 ja,ea=fixture(25,['S2-F07']);ja=s.reserve_selection(25,ea,ja);ca=ja['claims'][0]
 incomplete=record(ca);incomplete['allOriginalRequirementsAccountedFor']=False
 bad=s.record_result(ja,incomplete)
 check('审查反例：全部judgements correct但漏核全部要求仍成真实债',bad['submissionHistory'][-1]['completeRetentionPassed'] is False and s.unresolved_started_debt(25,bad))
 for label,change in [('重复判断项',lambda r:r['outputJudgements'].append(copy.deepcopy(r['outputJudgements'][0]))),('字迹未明',lambda r:r['outputJudgements'][0].update(status='unknown'))]:
  rr=record(ca);change(rr);value=s.record_result(ja,rr)
  check('审查相邻边界：'+label+'不能以部分correct消债',not value['submissionHistory'][-1]['completeRetentionPassed'] and s.unresolved_started_debt(25,value))
 partial=record(ca);partial.update(completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['尚未交Q'],wholeRangeIndependent=False,actualMinutes=5)
 unfinished=s.record_result(ja,partial)
 unfinished['dayReadiness']['25'].update(t4RepairReserveReleased=True,t4RepairReserveReleaseEvidenceRef='old-release',requiredTasksAndFeedbackComplete=True,dayEndEvidenceRef='old-end')
 check('审查反例：原问部分5分钟后旧日末解除值不能释放20保底',s.unresolved_started_debt(25,unfinished) and s.paper_guard_hold(s.PAPER_POOLS[25],unfinished)==20)
 wrong_self=s.record_result(ja,record(ca,False));correction=s.reserve_resume('S2-F07',25,s.PAPER_POOLS[25],6,wrong_self,'实际同attempt订正6')
 check('自身同attempt必要订正不自阻最终续做',s.retention_view('S2-F07',correction)['continuationOnly'])
 new_paper_debt=copy.deepcopy(correction);new_paper_debt['dayReadiness']['25'].update(noBlockingDebt=False,requiredPaperRepairComplete=False)
 new_paper_debt['dayReadiness']['25']['requiredPaperRepairReview'].update(requiredItems=[dict(rangeId='新实际卷面必要缺口',repairCompleted=False)],noRequiredRepairNeeded=False)
 rejects('审查反例：订正预留后新本卷必要债使最终续做暂停',lambda:s.retention_view('S2-F07',new_paper_debt))
 second=s.record_result(ja,record(ca));second_e=copy.deepcopy(ea);latest=second['submissionHistory'][-1]
 second_e['tasks']['S2-F07'].update(lastHelpDay=25,helpEvidenceRef=latest['feedbackEvidenceRef'],sourceEvidenceRef=latest['evidenceRef'])
 second=s.reserve_selection(30,second_e,second);second_claim=second['claims'][-1]
 check('同原问第二次完整保持另有独立attempt身份',second_claim['attemptId']!=ca['attemptId'])
 second=s.record_result(second,record(second_claim,False));second=s.reserve_resume('S2-F07',30,second_claim['resourceId'],6,second,'第二attempt实际订正6')
 corrected=record(second['claims'][-1]);corrected['wholeRangeIndependent']=False;second=s.record_result(second,corrected)
 check('审查反例：第二次23加6只计29不混第一次23',second['submissionHistory'][-1]['totalAttemptMinutes']==29 and second['submissionHistory'][-1]['attemptId']==second_claim['attemptId'])
 for tid,eid in [('S2-F07','D09-question-08'),('S2-A17','D18-question-01')]:
  task=s.T4_TASKS[tid];value,ev=fixture(task['t4PriorityDay'],[tid]);prior=next(r for r in value['actualCompletions'] if r.get('eventId')==eid)
  prior.update(wholeRangeCorrect=False,allOriginalRequirementsAccountedFor=False)
  check('审查反例：'+tid+'前问仅complete但错误不能承接',s.select(task['t4PriorityDay'],ev,value) is None)
  corrected=dict(prior,actualDay=task['t4PriorityDay']-1,wholeRangeCorrect=True,allOriginalRequirementsAccountedFor=True,evidenceRef='最新合法异解原答',studentOriginalWorkRef='异解实际原稿',feedbackEvidenceRef='逐条件及所求核答反馈',
   outputJudgements=[dict(requiredOutput='前问全部原要求',status='correct',studentExcerpt='保留合法不同推导',reason='全部原条件及所求成立')])
  value.setdefault('submissionHistory',[]).append(corrected)
  check(tid+'最新前问真实正确反馈允许合法异解承接',s.select(task['t4PriorityDay'],ev,value) is not None)
 short,eshort=fixture(6,['S2-M04']);short['dayReadiness']['1']['windowMinutes']=180
 short['actualCompletions']=[r for r in short['actualCompletions'] if r.get('eventId')!='D01-concept-01']
 short['baselineUsage']={'D01-concept-01':dict(eventId='D01-concept-01',actualDay=1,actualMinutes=10,evidenceRef='实际短窗中只完成部分概念',completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['尚未完成函数基本对象'],remainingMinutesEstimate=45)}
 view=s.day_view(1,short)
 check('短窗作为合法截止分支显示120差额及原账180截止',not s.check_journal(short) and view['baselineWindowDeficitMinutes']==120 and view['shortWindowBranch']['window']==180 and view['shortWindowBranch']['deferredEventIds'])
 check('真实此前未完主线不能被陈旧ready标志放行额外select',s.unresolved_started_debt(6,short) and s.select(6,eshort,short) is None)
 # 真正原卷必要补救的跨日续做沿必要身份使用保底，不要求先没有自身欠账。
 required=s.reserve_required_paper_repair(28,over,dict(taskId='required-resume-fixture',sourceEventId=pe['id'],rangeId=original_range,
  remainingOutputs=['原卷仍待完成输出'],teacherMaterial=member['answer'],evidenceRef='实际原卷必要补救',explanationMinutes=4,independentAndFeedbackMinutes=4))
 required=s.record_result(required,dict(taskId='required-resume-fixture',actualDay=28,actualMinutes=4,evidenceRef='实际已补部分',completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['原卷净剩输出']))
 required['dayReadiness']['30']['noBlockingDebt']=False
 required=s.reserve_resume('required-resume-fixture',30,'D30-review_spare-01',8,required,'实际原卷必要补救跨日净剩槽')
 check('原卷必要补救resume保留身份且不反向要求无欠账',required['claims'][-1]['purpose']=='required-paper-repair' and required['claims'][-1]['minutes']==8)
 # 既有T3多attempt和来源反例仍执行；明确解除本轮保底并逐项留证替换优先路线后，才允许旧150情景。
 old_path=root/'方案/系统维护/整理记录/20261109-T3-150小时应试深化/运行定向测试.py'
 spec=importlib.util.spec_from_file_location('t4_legacy_t3_training',old_path);legacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(legacy)
 original_ready=legacy.ready
 def legacy_ready():
  result=original_ready()
  for day in (25,27,28):
   result['dayReadiness'][str(day)].update(requiredTasksAndFeedbackComplete=True,dayEndEvidenceRef='TEST_ONLY/全任务及必要补救实际核全',
     t4RepairReserveReleased=True,t4RepairReserveReleaseEvidenceRef='TEST_ONLY/明确解除必要补救保底',
     t4PriorityDeferrals={r['taskId']:dict(evidenceRef='TEST_ONLY/实际选择替代路线',reason='本夹具核T3旧多attempt语义，不冒充默认路线',
       rangeId=r['rangeId'],remainingOutputs=[s.T4_TASKS[r['taskId']]['completeRequiredOutputs']],returnStatus='not-funded',notCompleted=True,
       sourceEvidenceRef=(s.retention_records(s.T4_TASKS[r['taskId']],result)[-1][1]['evidenceRef'] if s.retention_records(s.T4_TASKS[r['taskId']],result) else 'TEST_ONLY/实际选择替代路线'),sourceNotReady=True)
       for r in s.T4_PLAN['routes'] if r['day']==day})
  return result
 legacy.ready=legacy_ready
 def revised_wrong_source():
  value=legacy.ready();value=s.reserve_practice('T2-D',25,value,legacy.request('T2-D'))
  wrong=[dict(requiredOutput=o,status='incorrect',studentExcerpt='原实际错误过程',reason='逐项真实错误') for o in legacy.BANK['T2-D']['requiredOutputs']]
  value=legacy.finish(value,'T2-D',25,wholeRangeCorrect=False,outputJudgements=wrong)
  original=copy.deepcopy(value['submissionHistory'][0])
  rejects('旧T3自编错后D25余24不能越20保底再订正20',lambda:s.reserve_resume('T2-D',25,s.PAPER_POOLS[25],20,value,'旧日末不能覆盖新错'))
  value=s.reserve_resume('T2-D',27,s.PAPER_POOLS[27],20,value,'D27真实足额订正槽')
  value=legacy.finish(value,'T2-D',27,'T2-D',actualMinutes=20,wholeRangeIndependent=False,helpThisAttempt=True,lastHelpDay=27,helpEvidenceRef='本次真实帮助')
  check('旧T3原错答保留且后日订正累计46不授新独立',value['submissionHistory'][0]==original and value['submissionHistory'][-1]['totalAttemptMinutes']==46 and not value['submissionHistory'][-1]['firstIndependentPassed'])
  value=s.reserve_practice('T2-D',28,value,legacy.request('T2-D','retention',('T2-D','T2-D'),'D28-retention',value))
  check('旧T3后日足额正确重建后保持仍继承46完整实耗',value['claims'][-1]['minutes']==46)
  value=legacy.finish(value,'T2-D',28,'D28-retention',actualMinutes=46)
  check('旧T3后日真实保持可通过',value['submissionHistory'][-1]['retentionPassed'])
 def revised_explicit_debt():
  value=legacy.ready();value=s.reserve_practice('T2-E',25,value,legacy.request('T2-E'))
  wrong=[dict(requiredOutput=o,status='unclear',studentExcerpt='原答字迹未明',reason='需实际澄清') for o in legacy.BANK['T2-E']['requiredOutputs']]
  value=legacy.finish(value,'T2-E',25,wholeRangeCorrect=False,outputJudgements=wrong)
  check('旧T3真实不清不被noBlockingDebt旧真值覆盖',s.unresolved_started_debt(25,value))
  rejects('旧T3 E24后10订正不能越20保底',lambda:s.reserve_resume('T2-E',25,s.PAPER_POOLS[25],10,value,'原同日不足十分钟'))
  value=s.reserve_resume('T2-E',27,s.PAPER_POOLS[27],10,value,'后日真实足额订正10')
  value=s.record_result(value,dict(taskId='T2-E',actualDay=27,actualMinutes=10,evidenceRef='仅提交事实尚未逐项正确重建',completedWholeRange=True,feedbackCompleted=True))
  check('旧T3仅完成反馈事实不能清真实错债',s.unresolved_started_debt(27,value))
  value=s.reserve_resume('T2-E',28,s.PAPER_POOLS[28],5,value,'后日真正正确重建5')
  value=legacy.finish(value,'T2-E',28,actualMinutes=5,wholeRangeIndependent=False)
  check('旧T3实际同attempt正确重建才清债且保累计39',not s.unresolved_started_debt(28,value) and value['submissionHistory'][-1]['totalAttemptMinutes']==39)
 for name in sorted(dir(legacy)):
  if name.startswith('test_') and name!='test_original_t2_regressions':
   if name=='test_wrong_source_needs_real_same_attempt_correction':revised_wrong_source()
   elif name=='test_explicit_self_composed_debt_until_same_attempt_rebuilt':revised_explicit_debt()
   else:getattr(legacy,name)()
   checks.append('旧T3语义保持：'+name)
 check('真实学习账与状态字节无写入',all(hashlib.sha256((root/p).read_bytes()).hexdigest()==d for p,d in digests.items()))
 return dict(passed=True,checks=len(checks),details=checks,studentRecordsWritten=False)

if __name__=='__main__':
 import argparse
 for stream in (sys.stdout,sys.stderr):
  if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8',errors='backslashreplace')
 parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=ROOT);args=parser.parse_args()
 print(json.dumps(run(args.root),ensure_ascii=False,indent=2))
