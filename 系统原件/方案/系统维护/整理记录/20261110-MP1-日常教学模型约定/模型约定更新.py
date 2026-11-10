"""同步用户确认的模型约定；仅本系统，直接更新，不启动教学。"""
from pathlib import Path
import copy, datetime, hashlib, importlib.util, json, sys
ROOT=Path(__file__).resolve().parents[4];OUT=Path(__file__).parent
REL=OUT.relative_to(ROOT).as_posix();BATCH=OUT.name
STATE='学习记录/系统状态.json';MANIFEST='方案/系统维护/当前版本清单.json'
TARGETS=['AGENTS.md','方案/教学规则.md','方案/30天带学规划.md','方案/课堂执行/正式教学新会话交接.md']
POLICY='2026-11-10用户确认：日常主讲默认GPT-6.1 Sol（gpt-6.1-sol），推理强度High（high）。复杂问题由教师按实际需要选择合适模型与强度的子代理，在质量达标的前提下节省额度；子代理不固定模型或强度，不默认最高强度，主控亲核采纳。模型档位不代替数学、教学及真实学习证据核验。本约定不启动正式教学。'
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def write(p,v):(ROOT/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p):return hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
def facts():
 s=importlib.util.spec_from_file_location('mp1_facts',ROOT/'方案/系统维护/当前叙述核验.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def snapshot(p):
 q=OUT/'修改前'/p;q.parent.mkdir(parents=True,exist_ok=True);assert not q.exists();q.write_bytes((ROOT/p).read_bytes())
def init():
 assert not (OUT/'修改前').exists()
 f=facts();r=f.check(ROOT,ready=True);assert r['passed'],r['errors'];write(REL+'/修改前ready.json',r)
 s=read(STATE);prior=copy.deepcopy(s['activeMaintenance'])
 for p in TARGETS+[STATE,MANIFEST,prior['executionEntry'],prior['verificationReceipt'],prior['finalAcceptanceReceipt']]:snapshot(p)
 write(REL+'/本轮说明.json',dict(batch=BATCH,userQuote='那就按这个来，平时教课用Sol高强度，遇到复杂问题你自己按需要选合适模型和强度的子代理，保证质量的前提下节省额度。',
  scope='仅同步日常主讲Sol/high及复杂问题子代理按需选型的执行约定；未改数学、日序、题目、分钟或学习事实',priorBatch=prior['batch'],
  implementation='四个当前入口及真实状态同步；当前版本清单更新，未改准备按字节复用；冻结后未施工代理独审，直接更新验收，不恢复',
  clientSettingBoundary='本地约定不等于客户端实际模型已切换；未发现可用主会话模型切换工具，不声称完成界面设置',notLearningEvidence=True))
 s['previousMaintenanceBeforeMP1']=prior
 s['activeMaintenance']=dict(batch=BATCH,status='用户确认模型约定，同步中；正式未开课',scope=read(REL+'/本轮说明.json')['scope'],overallAccepted=False,
  formalStartAuthorized=False,crossSystemDelivery='已取消，不发送',executionEntry=REL+'/本轮说明.json',verificationReceipt=REL+'/定向验收结果.json',
  finalAcceptanceReceipt=REL+'/最终更新验收结果.json',acceptanceMode='direct_update_no_restore_user_requested',restorationRequired=False,
  versions=prior['versions'],remainingWork=['同步、读回、冻结后独审和同批直接验收'],knownOpenPreparationDefects=[],
  owners={'root':'全部施工及主控核验','independent':'未施工代理只读复核及本批独审产物'},
  acceptanceCondition='最新用户模型约定及关联入口一致，未改内容字节复用，独审及同批实际验收通过；不恢复，不开课',
  knownExecutionLimits=prior['knownExecutionLimits'])
 s.update(mode='模型约定同步中；正式未开课',phase='preparation_revision');write(STATE,s);f.sync(ROOT)
 for p in TARGETS:
  t=(ROOT/p).read_text(encoding='utf-8-sig')
  if p=='方案/教学规则.md':t=t.replace('版本：1.64','版本：1.65',1)
  if p=='方案/30天带学规划.md':t=t.replace('版本：3.13','版本：3.14',1)
  if p=='AGENTS.md':
   anchor='用户已授权派子代理并要求节省额度：';pos=t.index(anchor);end=t.index('\n',pos);t=t[:end]+'\n\n'+POLICY+t[end:]
  elif p=='方案/教学规则.md':
   anchor='**R039｜';pos=t.index(anchor);end=t.index('\n',pos);t=t[:end]+'\n\n'+POLICY+t[end:]
  elif p=='方案/30天带学规划.md':t=t.replace('## 2. 教师目标与职责怎样落实','## 2. 教师目标与职责怎样落实\n\n'+POLICY,1)
  else:t=t.replace('## 实际读取顺序',POLICY+'\n\n## 实际读取顺序',1)
  (ROOT/p).write_text(t,encoding='utf-8')
 s=read(STATE);s['teachingModelPolicy']=dict(userConfirmed=True,date='2026-11-10',mainTeacher={'model':'gpt-6.1-sol','reasoningEffort':'high'},
  subagents={'selection':'按具体复杂问题选择合适模型和推理强度','qualityFirst':True,'saveUsageSubjectToQuality':True,'fixedModel':None,'fixedEffort':None,'defaultHighest':False,'rootVerifiesAdoption':True},
  clientConfigurationVerified=False,clientConfigurationBoundary='此字段记录用户执行约定，不证明当前客户端模型已切换')
 write(STATE,s);f.sync(ROOT);freeze()
def freeze():
 f=facts();base=read(REL+'/修改前/'+MANIFEST)
 changed={p for p,h in base['preparationFiles'].items() if sha(p)!=h};assert changed==set(TARGETS),changed
 before=read(REL+'/修改前/'+STATE);now=read(STATE)
 excluded={'activeMaintenance','lastCompletedMaintenance','previousMaintenanceBeforeMP1','preparation','rules','planLocation','phase','mode','teachingModelPolicy'}
 for k in set(before)|set(now):
  if k not in excluded:assert before.get(k)==now.get(k),'非维护状态变化：'+k
 for p in TARGETS:
  t=(ROOT/p).read_text(encoding='utf-8-sig');old=(OUT/'修改前'/p).read_text(encoding='utf-8-sig')
  assert t.count(POLICY)==1
  restored=t.replace(POLICY+'\n\n','',1)
  if p=='方案/教学规则.md':restored=restored.replace('版本：1.65','版本：1.64',1)
  if p=='方案/30天带学规划.md':restored=restored.replace('版本：3.14','版本：3.13',1)
  assert restored==old,'越出限定文本修改：'+p
 assert not now['formalTeachingStarted'] and now['formalTeachingStartDate'] is None and now['dailyRecords']['formalDays']==0
 normal=f.check(ROOT,ready=False);assert normal['passed'],normal['errors']
 write(REL+'/定向验收结果.json',dict(batch=BATCH,passed=True,errors=[],changedFiles=TARGETS,
  unchangedPreparationFiles=len(base['preparationFiles'])-len(changed),unchangedMathEventsCapacityAndLearningFacts=True,
  exactTextChangesVerified=True,normalCheck=normal,notLearningEvidence=True,clientSettingNotClaimed=True))
 m=copy.deepcopy(base);m['previousAcceptedBatch']=m['currentBatch'];m['currentBatch']=BATCH;m['versions']=f.actual_versions(ROOT)
 for p in TARGETS+[REL+'/模型约定更新.py']:m['preparationFiles'][p]=sha(p)
 m['auditEvidenceBoundary']='MP1仅用户模型使用约定同步；其余当前准备字节复用RF7H1已验依据；正式权限只读本批回执';write(MANIFEST,m)
 import difflib
 diff=[]
 for p in TARGETS:diff.extend(difflib.unified_diff((OUT/'修改前'/p).read_text(encoding='utf-8-sig').splitlines(),(ROOT/p).read_text(encoding='utf-8-sig').splitlines(),fromfile='修改前/'+p,tofile=p,lineterm=''))
 (OUT/'全部差分.txt').write_text('\n'.join(diff)+'\n',encoding='utf-8')
 write(REL+'/冻结待独审.json',dict(batch=BATCH,sourceSHA256=m['preparationFiles'],currentVersionManifestSHA256=sha(MANIFEST),verificationSHA256=sha(REL+'/定向验收结果.json')))
 print(json.dumps(dict(frozen=True,batch=BATCH,versions=m['versions']),ensure_ascii=False))
def accept():
 review=read(REL+'/独立复核.json');z=read(REL+'/冻结待独审.json')
 assert review['passed'] and review['batch']==BATCH and not review.get('remainingIssues')
 assert review['frozenSHA256']==sha(REL+'/冻结待独审.json') and review['currentVersionManifestSHA256']==sha(MANIFEST)==z['currentVersionManifestSHA256']
 for p,h in z['sourceSHA256'].items():assert sha(p)==h,p
 assert sha(REL+'/定向验收结果.json')==z['verificationSHA256']
 s=read(STATE);previous=copy.deepcopy(s.get('lastCompletedMaintenance'));f=facts()
 try:
  s['activeMaintenance'].update(overallAccepted=True,status='MP1模型约定已同步，定向核验及独立复核通过；正式未开课',remainingWork=[],knownOpenPreparationDefects=[])
  s.update(phase='preparation_ready',mode='准备已直接更新并复核；正式未开课');write(STATE,s);f.sync(ROOT)
  write(REL+'/主控采纳.json',dict(batch=BATCH,accepted=True,basis='主控亲读四入口原位差分与独审；主讲默认与子代理按需选型分开，用户授权准确，无课程或学习事实变化'))
  write(REL+'/最终更新验收结果.json',dict(batch=BATCH,passed=True,acceptanceMode=s['activeMaintenance']['acceptanceMode'],restorationPerformed=False,archiveCreated=False,
   acceptedInputDigest=f.input_digest(ROOT),verificationSha256=sha(REL+'/定向验收结果.json'),independentReview=REL+'/独立复核.json',independentReviewSha256=sha(REL+'/独立复核.json'),
   completedAt=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),formalStarted=False,totalMinutes=8982,notLearningEvidence=True))
  r=f.check(ROOT,ready=True);assert r['passed'],r['errors'];write(REL+'/最终ready核验.json',r)
 except Exception as exc:
  s=read(STATE);s['activeMaintenance'].update(overallAccepted=False,remainingWork=[str(exc)],status='本批最终验收未通过，禁止教学')
  if previous is None:s.pop('lastCompletedMaintenance',None)
  else:s['lastCompletedMaintenance']=previous
  s.update(phase='preparation_revision',mode='模型约定验收未完成；正式未开课');write(STATE,s);f.sync(ROOT)
  write(REL+'/主控采纳.json',dict(batch=BATCH,accepted=False));write(REL+'/最终更新验收结果.json',dict(batch=BATCH,passed=False,errors=[str(exc)]));raise
 print(json.dumps(dict(passed=True,ready=True,batch=BATCH,formalStarted=False),ensure_ascii=False))
if __name__=='__main__':
 sys.stdout.reconfigure(encoding='utf-8');{'init':init,'freeze':freeze,'accept':accept}[sys.argv[1]]()
