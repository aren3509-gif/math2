from pathlib import Path
import importlib.util,json,copy,sys,hashlib
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[4]
def run(root=ROOT):
 root=Path(root)
 def load(name,rel):
  sp=importlib.util.spec_from_file_location(name,root/rel);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
 t=load('ev5_first_record','方案/课堂执行/T1课堂任务.py');s=load('ev5_record_runtime','资料/教学备课母本/N1训练与补救/S2训练执行.py')
 watched=[root/'学习记录/系统状态.json',s.JOURNAL];before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in watched}
 task=s.ORDINARY_TASKS['S2-V03'];eid=task['taughtSourceEventId'];e=s.EVENTS[eid];card=t.prepare(eid,task['rangeId'])
 required=card['requiredOutputs'];outputs=required if isinstance(required,list) else [required]
 r=dict(eventId=eid,rangeId=task['rangeId'],sourceFingerprint=card['sourceFingerprint'],submissionEvidenceRef='TEST_ONLY/学生原答',
  studentOriginalWork='TEST_ONLY/完整可回读原答内容',requiredOutputsFromSource=required,
  outputJudgements=[dict(requiredOutput=o,status='correct',studentExcerpt='TEST_ONLY/对应原答片段',reason='TEST_ONLY/按实际条件逐项核') for o in outputs],
  allOriginalRequirementsAccountedFor=True,mathematicalReviewEvidence='TEST_ONLY/教师逐式核算',
  actualDay=e['day'],actualMinutes=e['minutes'],timingBasis='timer',completedWholeRange=True,feedbackCompleted=True,
  feedbackEvidenceRef='TEST_ONLY/反馈记录',allAttemptHelpAccountedFor=True,helpThisAttempt=True,lastHelpDay=e['day'],helpEvidenceRef='TEST_ONLY/首教帮助')
 assert t.review(r)['passed']
 b=t.baseline_record(r);assert b['wholeRangeCorrect'] and b['allRequiredOutputsChecked'] and b['studentOriginalWorkRef']==r['submissionEvidenceRef']
 j=dict(claims=[],actualCompletions=[],submissionHistory=[],partialWork=[],displacements=[],baselineUsage={},paperMainUsage={},dayReadiness={})
 for d in range(1,31):j['dayReadiness'][str(d)]=dict(windowMinutes=300,baselineTasksOnTrack=True,noBlockingDebt=True,higherPriorityNeedsChecked=True,evidenceRef='TEST_ONLY/日'+str(d))
 for dep in task['prerequisites']:
  if dep!=eid:j['actualCompletions'].append(dict(eventId=dep,actualDay=s.EVENTS[dep]['day'],actualMinutes=s.EVENTS[dep]['minutes'],completedWholeRange=True,feedbackCompleted=True,evidenceRef='TEST_ONLY/前置'+dep))
 j=s.record_baseline(j,b)
 evidence=dict(tasks={'S2-V03':dict(evidenceRef='TEST_ONLY/完整撤提示需要',formalComplete=True,allPrerequisitesActuallyReady=True,
  needsFullWithdrawalCheck=True,fullEstimateIncludesFeedback=True,lastTaughtDay=e['day'],lastHelpDay=e['day'],
  sourceEvidenceRef=b['evidenceRef'],helpEvidenceRef=b['feedbackEvidenceRef'],actualCompleteMinutesEstimate=18)})
 c=s.select(24,evidence,j);assert c and c['taskId']=='S2-V03'
 j=s.reserve_selection(24,evidence,j);assert s.retention_view('S2-V03',j)['studentPayload']['s2ClaimId']==j['claims'][-1]['claimId']
 bad=copy.deepcopy(r);bad.update(wholeRangeCorrect=True);bad['outputJudgements'][0]['status']='incorrect';bad['nextCompleteHandoff']='TEST_ONLY/返回缺项'
 try:t.baseline_record(bad)
 except ValueError:pass
 else:raise AssertionError('错误原答被授全对')
 bad.pop('wholeRangeCorrect');b2=t.baseline_record(bad);assert b2['wholeRangeCorrect'] is False
 bad['timingBasis']='message_interval'
 try:t.baseline_record(bad)
 except ValueError:pass
 else:raise AssertionError('消息间隔冒实测')
 assert before=={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in watched}
 return dict(passed=True,scope='真实卡批改格式→纯函数转接→基线记录→普通完整保持占槽→当前发题；错答/假计时拒绝',learningRecordsWritten=False)
if __name__=='__main__':print(json.dumps(run(),ensure_ascii=False))
