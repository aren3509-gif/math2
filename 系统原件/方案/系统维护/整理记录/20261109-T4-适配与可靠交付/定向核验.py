"""本批实际改动、原资料保全及关联运行检查；不写真实学习事实。"""
from pathlib import Path
import argparse,copy,hashlib,importlib.util,json,re,subprocess,sys,traceback
sys.dont_write_bytecode=True
ap=argparse.ArgumentParser();ap.add_argument('--root');ap.add_argument('--output');args=ap.parse_args()
O=Path(__file__).resolve().parent;R=Path(args.root).resolve() if args.root else O.parents[3];BATCH=O.name;OR='方案/系统维护/整理记录/'+BATCH+'/'
checks=[]
def read(rel):return json.loads((R/rel).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def module(name,rel):
 s=importlib.util.spec_from_file_location(name,R/rel);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def require(ok,why='断言不成立'):
 if not ok:raise AssertionError(why)
def check(name,fn):
 try:checks.append(dict(name=name,passed=True,detail=fn()))
 except Exception as exc:checks.append(dict(name=name,passed=False,error=repr(exc),traceback=traceback.format_exc()))
before=read(OR+'修前清单.json')['files'];ledger=read('方案/覆盖与容量/逐日执行事件.json');events={e['id']:e for e in ledger['events']}

def budget():
 old=read(OR+'修改前/方案/覆盖与容量/逐日执行事件.json');oe={e['id']:e for e in old['events']};delta={'D01-concept-03':5,'D02-concept-01':5,'D02-concept-02':3}
 require(len(events)==446 and events.keys()==oe.keys())
 for eid,event in events.items():
  prev=oe[eid];require(event['minutes']==prev['minutes']+delta.get(eid,0),eid)
  if eid in delta:
   require({k:v for k,v in event.items() if k not in ('minutes','stageBasis','T4MinuteBasis')}=={k:v for k,v in prev.items() if k not in ('minutes','stageBasis','T4MinuteBasis')},eid+'非授权字段变化')
  elif eid=='D01-concept-01':require({k:v for k,v in event.items() if k!='stageBasis'}=={k:v for k,v in prev.items() if k!='stageBasis'},eid+'除说明外变化')
  else:require(event==prev,eid+'非授权事件变化')
 cap=read('方案/覆盖与容量/容量计算.json');require(sum(e['minutes'] for e in events.values())==8932 and sum(d['maximumWindowMinutes'] for d in cap['daily'])==9000)
 require(ledger['daily']==cap['daily'] and ledger['capacitySummary']==cap['capacitySummary'])
 for d in cap['daily']:
  actual=sum(e['minutes'] for e in events.values() if e['day']==d['day']);require(actual==d['plannedWindowMinutes']<=300)
  for b in d['budgets']:
   require(b['scheduledMinutes']<=b['effectiveWindowMinutes'],str((d['day'],b['window'])))
   require(sum(events[x]['minutes'] for x in b.get('deferredEventIds',[]))==b['deferredMinutes'],'欠项分钟不符')
 for kind,minutes in [('repair',405),('review_spare',225),('paper',540)]:require(sum(e['minutes'] for e in events.values() if e['kind']==kind)==minutes,kind)
 require(sum(d['plannedWindowMinutes']==300 for d in cap['daily'])==16)
 require(cap['N1ShortWindowDrills']==ledger['N1ShortWindowDrills'])
 return dict(events=446,baseline=8932,maximum=9000,added=13,unallocatedOutsideBaseline=68,defaultWithD6=8949,allBudgetsChecked=90)
check('原446事件保全、仅三增量、90窗口和必要支持',budget)

def preserved():
 prefixes=('资料/课堂题面/','资料/真题原卷/','资料/用户指定题面/','资料/教学备课母本/逐题备课/','资料/教学备课母本/教师专用预留题/','资料/教学备课母本/N1训练与补救/T1专项训练/','资料/教学备课母本/N1训练与补救/T2专项训练/','资料/教学备课母本/N1训练与补救/T3专项训练/')
 n=0;changed=0
 for rel,info in before.items():
  require((R/rel).is_file(),'原文件丢失:'+rel)
  if sha(R/rel)!=info['sha256']:
   changed+=1;backup=R/OR/'修改前'/rel
   require(backup.is_file() and sha(backup)==info['sha256'],'修前原文未保全:'+rel)
  if rel.startswith(prefixes):require((R/rel).is_file() and sha(R/rel)==info['sha256'],rel);n+=1
 require(n>=519)
 idx=read('资料/课堂题面/题面索引.json');require(len(idx['parents'])==247)
 bank=read('资料/教学备课母本/N1训练与补救/T1专项训练/任务索引.json');require(len(bank['tasks'])==11)
 return dict(unchangedSourceFiles=n,parents=247,selfComposedDistinct=11,allOriginalFilesRetained=len(before),changedOriginalsBackedUp=changed,notNew247MathematicalAudit=True)
check('原题原问数学与11自编源字节复用',preserved)

def history():
 for rel,info in before.items():
  if rel.startswith(('学习记录/学习事件记录','学习记录/阶段学习小结','学习记录/原始')) or rel.endswith(('S2实际占用账.json','S2训练实证.json')):require(sha(R/rel)==info['sha256'],rel)
 s=read('学习记录/系统状态.json');old=read(OR+'修改前/学习记录/系统状态.json')
 for key in ('learner','sessionEvidence','currentEvidenceLimits'):require(s[key]==old[key],key)
 require(s['formalTeachingStarted'] is False and s['formalTeachingStartDate'] is None and s['dailyRecords']['formalDays']==0)
 require(s['currentTask']['lastEvidence']=='E017' and s['activeMaintenance']['crossSystemDelivery']=='已取消，不发送')
 return '全部真实原答/帮助/接触/资源账保留；正式日0，E017，831取消'
check('真实学习历史与授权不被准备替代',history)

def child(name):
 result=subprocess.run([sys.executable,'-B','-X','utf8',str(R/OR/name),'--root',str(R)],capture_output=True,text=True,encoding='utf-8')
 require(result.returncode==0,result.stdout+result.stderr);d=json.loads(result.stdout);require(d['passed'],str(d));return d
check('13段实际正文、接手核答、顺序与旧源保护',lambda:child('正文测试.py'))
check('首日实值及生命周期、六CLI编码和模块导入',lambda:child('缺陷测试.py'))

def training_and_send():
 from unittest.mock import patch
 gate=module('t4_final_gate','方案/课堂执行/N1发送负载核验.py');test=module('t4_training_test',OR+'训练实证测试.py');extra=[]
 def consume(s,fixture,record):
  original_reader=Path.read_text
  def inspect(j,p):
   def reader(path,*a,**kw):
    if path.resolve()==s.JOURNAL.resolve():return json.dumps(j,ensure_ascii=False)
    return original_reader(path,*a,**kw)
   with patch.object(Path,'read_text',reader):return gate.inspect(p)
  for day,tid in [(6,'S2-M04'),(25,'S2-F07'),(27,'S2-V01'),(28,'S2-A17'),(28,'S2-D10')]:
   j,e=fixture(day,[tid]);j=s.reserve_selection(day,e,j);payload=s.retention_view(tid,j)['studentPayload']
   require(inspect(j,payload)['pass'],str(inspect(j,payload)));extra.append(tid+'实际最终负载通过')
   for key,val in [('s2ClaimId','旧槽'),('s2EvidenceFingerprint','旧来源'),('text',payload['text']+'\n方法：先套参考答案')]:
    p=copy.deepcopy(payload);p[key]=val;require(not inspect(j,p)['pass'],key)
   for key in ('s2TaskId','s2ClaimId','s2EvidenceFingerprint'):
    p=copy.deepcopy(payload);p.pop(key);require(not inspect(j,p)['pass'],key+'缺失绕过')
   extra.append(tid+'旧槽/旧源/三种漏绑定/夹答案拒绝')
   newer=copy.deepcopy(j['actualCompletions'][-1]);newer.update(actualDay=day-1,evidenceRef='TEST_ONLY-较新错误原答',wholeRangeCorrect=False)
   changed=copy.deepcopy(j);changed.setdefault('submissionHistory',[]).append(newer);require(not inspect(changed,payload)['pass']);extra.append(tid+'来源后变最终拒发')
  require(not gate.inspect({'questionIds':[],'phase':'teaching','text':'[内部](资料/教学备课母本/N1训练与补救/T4优先保持路线.json)'})['pass'])
 result=test.run(R,fixture_consumer=consume);require(result['passed']);return dict(training=result,finalGateCases=extra)
check('完整保持/保底/互斥/旧多attempt与N1最终发送反例',training_and_send)
def independent_cases():
 result=module('astra_t4_independent',OR+'独立反例.py').run(R)
 require(result['passed'],str(result.get('failed')));return result
check('Astra独立组合反例复跑',independent_cases)

def consumers():
 teacher=module('t4_all_sources','方案/课堂执行/T1课堂任务.py');idx=read('资料/教学备课母本/N1训练与补救/训练执行索引.json');count=0;five=0
 for typ in idx['types']:
  for member in typ['sequence']:
   rid=member['rangeId'];ev=next(e for e in events.values() if e.get('coversOriginalRange') and rid in e.get('rangeIds',[]));card=teacher.prepare(ev['id'],rid)
   require(card['day']==ev['day'] and card['minutes']==ev['minutes'] and not card['mayDeliverFormalLesson'])
   require(card['question']['text'] and card['answerAfterSubmission']['text'])
   if member['protected']:require(card['studentPayload'] is None,'保护原题提前发')
   if card.get('fullRetentionPreparationTeacherOnly'):
    five+=1;package=json.loads(card['fullRetentionPreparationTeacherOnly']['package']['text']);require(card['requiredOutputs']==package['requiredOutputs'])
    require('fullRetentionPreparationTeacherOnly' not in (card['studentPayload'] or {}))
   count+=1
 require(count==274 and five==5)
 return dict(actualCalls=count,fiveFirstTeachingEvidencePackets=five,scope='调用与新增影响；未改数学按字节复用')
check('274原问当前取用与首次五问证据粒度',consumers)

def formula():
 d=read('方案/课堂执行/N1窄屏公式呈现.json');variants={v['id']:v for v in d['uniqueVariants']};m=module('t4_formula_check','方案/课堂执行/N1公式呈现取用.py')
 for i in d['instances']:
  v=variants[i['variantId']];out=m.prepare(i['sourcePath'],v['originalLatex']);require(out['latex']==v['latex'] and out['releaseAuthorized'] is False)
 render=read(OR+'当前公式呈现实测.json');data=read(OR+'当前公式待验.json');require(render['passed'])
 for rel,h in data['files'].items():require(sha(R/rel)==h,'呈现后源已改变:'+rel)
 return dict(existingFormulaInstances=len(d['instances']),currentRendered=render['instances'],width=390,syntaxAndOverflowPassed=True)
check('旧完整公式实际取用及新正文390px实际呈现',formula)

def restore_negative():
 result=subprocess.run([sys.executable,'-B','-X','utf8',str(R/OR/'单包反例测试.py')],capture_output=True,text=True,encoding='utf-8');require(result.returncode==0,result.stdout+result.stderr);return json.loads(result.stdout)
check('恢复坏字节/缺件/多件/错回执不覆盖',restore_negative)

def narratives():
 m=module('t4_narrative','方案/系统维护/当前叙述核验.py');v=m.check(R);require(v['passed'],str(v));versions=m.actual_versions(R)
 require(tuple(versions[k] for k in ['rules','plan','daily'])==('1.62','3.10','1.23'))
 require(read('学习记录/系统状态.json')['S2Execution']['conditionalDefaultMinutes']==8949)
 state=read('学习记录/系统状态.json');require(state['preparation']['capacityEstimateMinutes']==8932)
 require('300分钟' in state['currentTask']['standardSequence'] and '235' not in state['currentTask']['standardSequence'])
 for rel in ['方案/每日教学安排.md','方案/30天带学规划.md','方案/课堂执行/T3应试深化与课堂执行.md','方案/课堂执行/复验调度与欠账处置.md','方案/课堂执行/课堂启动与提交约定.md','方案/覆盖与容量/容量与全量任务安排.md','资料/教学备课母本/逐日实施稿/第01天.md','资料/教学备课母本/逐日实施稿/第02天.md']:
  body=(R/rel).read_text(encoding='utf-8-sig')
  require(not re.search(r'原235分钟主线|基本函数35分钟|基线8919|基线加旧六项默认训练为8941|分两段正式教并接手',body),'当前文字残留旧口径:'+rel)
 return dict(result=v,versions=versions)
check('规则规划日程及当前恢复入口镜像',narratives)

result=dict(batch=BATCH,passed=all(c['passed'] for c in checks),checks=checks,notLearningFacts=True,scope='T4实际增量、关联消费者、内容已核源与内存反例；不认证学习效果或未知风险为零')
out=Path(args.output) if args.output else O/'定向验收结果.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'passed':result['passed'],'checks':[{'name':c['name'],'passed':c['passed'],'error':c.get('error')} for c in checks]},ensure_ascii=False,indent=2));sys.exit(0 if result['passed'] else 1)
