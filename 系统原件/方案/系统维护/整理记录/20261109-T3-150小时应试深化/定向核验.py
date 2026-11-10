"""T3实际变更与消费者核验；不发送教学、不写真实学习证据。"""
from pathlib import Path
import argparse,copy,hashlib,importlib.util,json,re,subprocess,sys
ap=argparse.ArgumentParser();ap.add_argument('--root');ap.add_argument('--output');args=ap.parse_args()
O=Path(__file__).resolve().parent;R=Path(args.root).resolve() if args.root else O.parents[3]
BATCH=O.name;checks=[]
def read(rel):return json.loads((R/rel).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def module(name,rel):
 s=importlib.util.spec_from_file_location(name,R/rel);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def require(ok,why='断言不成立'):
 if not ok:raise AssertionError(why)
def check(name,fn):
 try:checks.append(dict(name=name,passed=True,detail=fn()))
 except Exception as exc:checks.append(dict(name=name,passed=False,error=repr(exc)))
before=read('方案/系统维护/整理记录/'+BATCH+'/修前清单.json')['files']
ledger=read('方案/覆盖与容量/逐日执行事件.json')
def budget():
 rel='方案/覆盖与容量/逐日执行事件.json';require(sha(R/rel)==before[rel]['sha256'],'本批改动了446事件原字段')
 cap=read('方案/覆盖与容量/容量计算.json')
 require(len(ledger['events'])==446 and sum(e['minutes'] for e in ledger['events'])==8919)
 require(sum(d['maximumWindowMinutes'] for d in cap['daily'])==9000)
 require(all(sum(e['minutes'] for e in ledger['events'] if e['day']==d)<=300 for d in range(1,31)))
 return {'originalEventsUnchanged':446,'baselineMinutes':8919,'maximumMinutes':9000,'newFixedMinutes':0}
check('原事件、前置与150小时硬上限不变',budget)
def old_material():
 prefixes=('资料/课堂题面/','资料/真题原卷/','资料/用户指定题面/','资料/教学备课母本/逐题备课/','资料/教学备课母本/教师专用预留题/')
 n=0
 for rel,info in before.items():
  if rel.startswith(prefixes):require(sha(R/rel)==info['sha256'],rel);n+=1
 require(n==519)
 for rel in ('资料/教学备课母本/概念与方法/差商导数微分与链式求导完整讲练.md','资料/教学备课母本/M1概念实做/微分应用-D18-中值与构造.md'):
  require(sha(R/rel)==before[rel]['sha256'])
 old=read('方案/系统维护/整理记录/'+BATCH+'/修改前/资料/教学备课母本/N1训练与补救/T1专项训练/任务索引.json')
 bank=read('资料/教学备课母本/N1训练与补救/T1专项训练/任务索引.json')
 require(len(bank['tasks'])==11 and bank['tasks'][:9]==old['tasks'])
 for t in bank['tasks'][-2:]:
  require(t['taskId'] in ('T3-J','T3-K') and t['transferFrom'] in ('T2-D','T2-E'))
  require(t['plannedMinutes']==sum(t['minuteBreakdown'].values()))
  for k in ('cleanQuestion','teacherAnswer'):require(sha(R/t[k])==t['sourceHashes'][k])
  require(all((R/s).is_file() for s in t['remediationSources']))
 return {'unchangedOriginalSourceFiles':n,'originalBankTasksUnchanged':9,'newDistinctSelfComposedTasks':2,'not247MathReaudit':True}
check('未改数学证据复用、原9题保留与J/K实际来源',old_material)
def history():
 for rel,info in before.items():
  if rel.startswith(('学习记录/学习事件记录','学习记录/阶段学习小结','学习记录/原始')) or rel.endswith(('S2实际占用账.json','S2训练实证.json')):
   require(sha(R/rel)==info['sha256'],rel)
 s=read('学习记录/系统状态.json');old=read('方案/系统维护/整理记录/'+BATCH+'/修改前/学习记录/系统状态.json')
 for k in ('learner','sessionEvidence','currentEvidenceLimits'):require(s[k]==old[k],k)
 require(s['formalTeachingStarted'] is False and s['formalTeachingStartDate'] is None and s['dailyRecords']['formalDays']==0)
 require(s['currentTask']['lastEvidence']=='E017' and s['activeMaintenance']['crossSystemDelivery']=='已取消，不发送')
 return '原答、帮助、接触史及真实资源账不变；正式日0/E017，831取消'
check('真实历史及正式权限边界',history)
def subprocess_test(filename):
 p=R/'方案/系统维护/整理记录'/BATCH/filename
 result=subprocess.run([sys.executable,'-B','-X','utf8',str(p)],capture_output=True,text=True,encoding='utf-8')
 require(result.returncode==0,result.stdout+result.stderr)
 data=json.loads(result.stdout);require(data['passed'],str(data));return data
check('多attempt、正确来源、订正、保持和混合的运行反例',lambda:subprocess_test('运行定向测试.py'))
check('实际8段全文、核答隔离及顺序/旧源/恢复根',lambda:subprocess_test('课堂分段测试.py'))
check('原题路线站卡实际取用、身份/保护与原负载保全',lambda:subprocess_test('路线定向测试.py'))
check('单包损坏、额外文件、缺文件与错误回执不覆盖状态',lambda:subprocess_test('单包反例测试.py'))
def consumers():
 teacher=module('t3_all_consumer','方案/课堂执行/T1课堂任务.py')
 idx=read('资料/教学备课母本/N1训练与补救/训练执行索引.json');count=0
 for typ in idx['types']:
  for member in typ['sequence']:
   rid=member['rangeId'];ev=next(e for e in ledger['events'] if e.get('coversOriginalRange') and rid in e.get('rangeIds',[]))
   card=teacher.prepare(ev['id'],rid)
   require(card['day']==ev['day'] and card['minutes']==ev['minutes'] and not card['mayDeliverFormalLesson'])
   require(bool(card['question']['text']) and bool(card['answerAfterSubmission']['text']))
   if member['protected']:require(card['studentPayload'] is None,'保护题提前可发')
   count+=1
 require(count==274)
 return '274范围消费者实际调用；只核本轮挂接影响，不冒数学全审'
check('T1挂接后全部原范围调用',consumers)
def final_gate():
 from unittest.mock import patch
 f=module('t3_gate_fixture','方案/系统维护/整理记录/'+BATCH+'/运行定向测试.py');m=f.m
 gate=module('t3_gate','方案/课堂执行/N1发送负载核验.py')
 old_reader=Path.read_text
 def inspect(j,payload):
  def reader(path,*a,**kw):
   if path.resolve()==m.JOURNAL.resolve():return json.dumps(j,ensure_ascii=False)
   return old_reader(path,*a,**kw)
  with patch.object(Path,'read_text',reader):return gate.inspect(payload)
 j=f.first_done()
 for tid in ('T2-D','T2-E'):
  aid=tid+'-D27';j=m.reserve_practice(tid,27,j,f.request(tid,'retention',(tid,tid),aid,j))
 payload=m.practice_view('T2-D',j,'T2-D-D27')['studentPayload'];require(inspect(j,payload)['pass'])
 for k,v in (('selfComposedAttemptId','T2-D'),('selfComposedClaimId','旧claim'),('selfComposedMode','first')):
  bad=copy.deepcopy(payload);bad[k]=v;require(not inspect(j,bad)['pass'],k)
 bad=copy.deepcopy(payload);bad.pop('selfComposedAttemptId');require(not inspect(j,bad)['pass'])
 single=f.retained();single=m.reserve_practice('T3-K',28,single,f.request('T3-K','transfer',('T2-E','T2-E-D27'),'K-D28',single))
 one=m.practice_view('T3-K',single,'K-D28')['studentPayload'];require(inspect(single,one)['pass'])
 for identity_key in ('selfComposedAttemptId','selfComposedClaimId','selfComposedMode'):
  missing=copy.deepcopy(one);missing.pop(identity_key)
  require(not inspect(single,missing)['pass'],'单attempt也不能缺：'+identity_key)
 pending=m.practice_view('T2-E',j,'T2-E-D27')['studentPayload']
 late=f.finish(j,'T2-D',27,'T2-D-D27',actualMinutes=30)
 require(not inspect(late,pending)['pass'],'身份正确不能绕过真实超时')
 part=m.record_result(j,dict(taskId='T2-D',attemptId='T2-D-D27',actualDay=27,actualMinutes=10,evidenceRef='TEST_ONLY/当前部分原答',
  completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['同题尚缺的原输出'],lastEstablishedStep='TEST_ONLY/最后成立式'))
 resume=m.practice_view('T2-D',part,'T2-D-D27')['studentPayload']
 require(resume['phase']=='resume' and inspect(part,resume)['pass'])
 bad=copy.deepcopy(resume);bad['phase']='independent';require(not inspect(part,bad)['pass'])
 private={'questionIds':[],'phase':'teaching','text':'[内部](资料/教学备课母本/N1训练与补救/T3原题动作路线.json)'}
 require(not gate.inspect(private)['pass'])
 return '最终发送口绑定当前attempt/claim/mode，错位/缺失/超时/私有路线拒绝；原题部分续做保留身份'
check('最终发送口防多attempt串写与新容量绕过',final_gate)
def narratives():
 m=module('t3_narrative','方案/系统维护/当前叙述核验.py');result=m.check(R)
 require(result['passed'],str(result))
 v=m.actual_versions(R);require((v['rules'],v['plan'],v['daily'],v['adaptiveExecution'])==('1.61','3.9','1.22','S2-T3'))
 require(read('学习记录/系统状态.json')['S2Execution']['conditionalDefaultMinutes']==8941)
 require('activeMaintenance' in read('资料/教学备课母本/N1训练与补救/S2容量资源.json')['status'])
 return {'currentEntryFiles':result['currentEntryFiles'],'versions':v,'conditionalDefaultMinutes':8941,'notExtra150Minutes':True}
check('规则规划日程、次级状态与当前输入同步',narratives)
result=dict(batch=BATCH,passed=all(c['passed'] for c in checks),checks=checks,notLearningFacts=True,
 scope='T3新增J/K、原题路线、概念实际分段、attempt闭环、修后发送与恢复消费者；不将结构检查/计数当数学证书或学习效果')
out=Path(args.output) if args.output else O/'定向验收结果.json';out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2));sys.exit(0 if result['passed'] else 1)
