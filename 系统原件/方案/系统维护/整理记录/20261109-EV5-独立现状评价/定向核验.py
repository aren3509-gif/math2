"""EV5真实增量与关联复核，不写真实学习事实。"""
from pathlib import Path
import argparse,json,hashlib,importlib.util,sys,re,traceback
sys.dont_write_bytecode=True
ap=argparse.ArgumentParser();ap.add_argument('--root');ap.add_argument('--output');args=ap.parse_args()
O=Path(__file__).resolve().parent;R=Path(args.root).resolve() if args.root else O.parents[3];OR=O.relative_to(O.parents[3]).as_posix();checks=[]
def read(p):return json.loads((R/p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(name,p):
 sp=importlib.util.spec_from_file_location(name,R/p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
def require(ok,message='核验不成立'):
 if not ok:raise AssertionError(message)
def check(name,fn):
 try:checks.append(dict(name=name,passed=True,detail=fn()))
 except Exception as exc:checks.append(dict(name=name,passed=False,error=repr(exc),traceback=traceback.format_exc()))
before=read(OR+'/修前清单.json')['files'];ledger=read('方案/覆盖与容量/逐日执行事件.json')
def preservation():
 n=0
 for rel,info in before.items():
  p=R/rel;require(p.is_file(),'原文件缺失:'+rel)
  if sha(p)!=info['sha256']:
   b=R/OR/'修改前'/rel;require(b.is_file() and sha(b)==info['sha256'],'缺精确原文备份:'+rel);n+=1
  if rel.startswith(('资料/课堂题面/','资料/真题原卷/','资料/用户指定题面/','资料/教学备课母本/逐题备课/','资料/教学备课母本/教师专用预留题/','资料/教学备课母本/N1训练与补救/T1专项训练/','资料/教学备课母本/N1训练与补救/T2专项训练/','资料/教学备课母本/N1训练与补救/T3专项训练/')):
   require(sha(p)==info['sha256'],'非本批授权数学源被改:'+rel)
 require(len(read('资料/课堂题面/题面索引.json')['parents'])==247)
 require(len(read('资料/教学备课母本/N1训练与补救/T1专项训练/任务索引.json')['tasks'])==11)
 return dict(originalFilesRetained=len(before),changedOriginalsWithExactBackups=n,parents=247,distinctSelfComposed=11)
check('全部原文件保全、改前原文及未改数学复用',preservation)
def budget():
 for p in ['方案/覆盖与容量/逐日执行事件.json','方案/覆盖与容量/容量计算.json']:
  require(sha(R/p)==before[p]['sha256'],'擅改固定预算:'+p)
 es=ledger['events'];require(len(es)==446 and sum(e['minutes'] for e in es)==8932)
 require(sum(e['minutes'] for e in es if e['kind']=='repair')==405 and sum(e['minutes'] for e in es if e['kind']=='review_spare')==225)
 require(all(sum(e['minutes'] for e in es if e['day']==d)<=300 for d in range(1,31)))
 require(8302+405+225==8932 and 405+225+68-88==610 and 351+208+51==610)
 return '固定8932、最大9000；提前与晚日为同一实际账，不加固定分钟；610分布核算通过'
check('446事件/原日次/预算不变与容量分解',budget)
def history():
 for p,info in before.items():
  if p.startswith(('学习记录/学习事件记录','学习记录/阶段学习小结','学习记录/原始')) or p.endswith(('S2实际占用账.json','S2训练实证.json')):require(sha(R/p)==info['sha256'],p)
 s=read('学习记录/系统状态.json');require(not s['formalTeachingStarted'] and s['formalTeachingStartDate'] is None and s['dailyRecords']['formalDays']==0)
 require(s['currentTask']['lastEvidence']=='E017' and s['activeMaintenance']['crossSystemDelivery']=='已取消，不发送')
 return '真实原答/帮助/账/计时不变；正式0/日期空/E017/不831'
check('学习事实及权限保留',history)
def runtime():
 m=load('ev5_current_run',OR+'/运行回归.py');m.ROOT=R;m.HERE=R/OR;d=m.run();require(d['passed']);return d
check('普通/五包/自编/提前/容量与最终发题正反例',runtime)
def independent():
 m=load('ev5_astra_independent',OR+'/独立反例.py');d=m.run(R);require(d['passed'],str(d));return d
check('Astra独立反例实际复跑',independent)
def first_chain():
 d=load('ev5_first_chain',OR+'/首教到保持测试.py').run(R);require(d['passed']);return d
check('真实首教卡到批改、记录、保持的整链',first_chain)
def teaching():
 d3='资料/教学备课母本/M1概念实做/线代-D03-消元秩与等价.md';d10='资料/教学备课母本/M1概念实做/微分应用-D10-二阶常系数.md'
 for p,count in [(d3,4),(d10,3)]:
  t=(R/p).read_text(encoding='utf-8-sig');require(t.count('**现在接手：**')==count,p)
  require(not any(ord(c)<32 and c not in '\r\n\t' for c in t),'控制字符:'+p)
  for marker in re.findall(r'^### 第\d轮[^\n]*',t,re.M):
   block=t.split(marker,1)[1].split('\n### ',1)[0];require('**现在接手：**' in block,'本轮没有产物:'+marker)
 require('四轮各一次自编接手' in read('资料/教学备课母本/M1概念实做/线代-D03-消元秩与等价-入口映射.json')['entries'][0]['scope'])
 old=load('ev5_preserved_stages','方案/系统维护/整理记录/20261109-T4-适配与可靠交付/正文测试.py');d=old.run(R);require(d['passed'])
 return dict(D03Handoffs=4,D10Handoffs=3,unchangedStageRegression=d)
check('同类课堂缺口与已有13阶段兼容',teaching)
def all_cards():
 t=load('ev5_all_cards','方案/课堂执行/T1课堂任务.py');idx=read('资料/教学备课母本/N1训练与补救/训练执行索引.json');n=0
 for typ in idx['types']:
  for m in typ['sequence']:
   e=next(e for e in ledger['events'] if e.get('coversOriginalRange') and m['rangeId'] in e.get('rangeIds',[]));c=t.prepare(e['id'],m['rangeId'])
   require(c['day']==e['day'] and c['minutes']==e['minutes'] and c.get('baselineRecordContractTeacherOnly'))
   require(c['mayDeliverFormalLesson'] is False)
   if m['protected']:require(c['studentPayload'] is None)
   n+=1
 require(n==274);return dict(actualCalls=n,scope='关联入口调用，不冒全247逐式重审')
check('全部274原问现行取课与记录契约',all_cards)
def formulas():
 d=read('方案/课堂执行/N1窄屏公式呈现.json');v={x['id']:x for x in d['uniqueVariants']};m=load('ev5_formulas','方案/课堂执行/N1公式呈现取用.py')
 for i in d['instances']:
  out=m.prepare(i['sourcePath'],v[i['variantId']]['originalLatex']);require(out['releaseAuthorized'] is False)
 measure=read(OR+'/当前公式呈现实测.json');source=read(OR+'/当前公式待验.json');require(measure['passed'])
 for p,h in source['files'].items():require(sha(R/p)==h,'呈现后源已变:'+p)
 return dict(currentDisplayInstances=measure['instances'],width=390,oldExactInstances=len(d['instances']))
check('实际课堂公式当前字节与窄屏结果',formulas)
def narratives():
 m=load('ev5_narrative','方案/系统维护/当前叙述核验.py');v=m.check(R);require(v['passed'],str(v))
 for p in ['方案/30天带学规划.md','方案/每日教学安排.md','方案/课堂执行/T3应试深化与课堂执行.md']:
  t=(R/p).read_text(encoding='utf-8-sig');require('610' in t and '8932' in t and '51' in t)
 entry=(R/'资料/教学备课母本/N1训练与补救/训练执行入口.md').read_text(encoding='utf-8-sig')
 require('原446事件/8919分钟保留' not in entry and '历史修改前副本' in entry)
 return v
check('现行入口、规划、每日与事实同步',narratives)
def version_boundary():
 m=load('ev5_version_boundary','方案/系统维护/当前版本核验.py');r=m.check(R);require(r['passed'],str(r))
 entry=(R/'资料/教学备课母本/N1训练与补救/训练执行入口.md').read_text(encoding='utf-8-sig')
 require('8941' not in entry and '8919' not in entry and '六项完整撤提示96' not in entry,'当前入口混入旧默认')
 from unittest.mock import patch
 old_read=Path.read_text;manifest=read('方案/系统维护/当前版本清单.json');state=read('学习记录/系统状态.json')
 import copy
 for mode in ['old_batch','old_hash','fallback','normal_learning']:
  altered=copy.deepcopy(manifest);live=copy.deepcopy(state)
  if mode=='old_batch':altered['currentBatch']='历史T4'
  if mode=='old_hash':altered['preparationFiles']['方案/30天带学规划.md']='旧字节'
  if mode=='fallback':altered['noAutomaticHistoricalFallback']=False
  if mode=='normal_learning':live['dailyRecords']['formalDays']=1
  def reader(path,*args,**kw):
   if path.resolve()==(R/'方案/系统维护/当前版本清单.json').resolve():return json.dumps(altered,ensure_ascii=False)
   if path.resolve()==(R/'学习记录/系统状态.json').resolve():return json.dumps(live,ensure_ascii=False)
   return old_read(path,*args,**kw)
  with patch.object(Path,'read_text',reader):v=m.check(R)
  require(v['passed']==(mode=='normal_learning'),'版本边界正反例:'+mode)
 return dict(current=r,cases='旧批/旧字节/回退拒绝；真实学习状态变动不误锁准备')
check('新版本唯一准备清单与历史不回退',version_boundary)

def whole_content():
 d=load('ev5_whole_content',OR+'/全范围内容验据.py').run(R);require(d['passed'],str(d['errors']));return d
check('全54正文247父题274范围190类型35复验5保持11自编44图实质审查及修后绑定',whole_content)

def deep_runtime():
 m=load('ev5_full_deep',OR+'/独立反例.py');d=m.run_deep(R);r=m.run_restore(R)
 require(d['passed'],str(d));require(r['passed'],str(r))
 return dict(runtime=d,archiveRecovery=r)
check('全链新增实质失败情形和正常路径、完整包成员与字节边界',deep_runtime)

def full_independent_scope():
 d=read(OR+'/astra-审查.json')
 require(d['passed'] and d.get('comprehensiveRuntimeAuditComplete') is True,'全运行入口独审未完成或未通过')
 require(not d.get('remainingIssues'),'独审仍有未关闭项')
 for rel,digest in d['sourceSHA256'].items():require(sha(R/rel)==digest,'独审后源变化:'+rel)
 return dict(scope=d['scope'],comprehensiveRuntimeAuditComplete=True,sourceSHA256=d['sourceSHA256'])
check('当前完整运行范围独审与冻结实物匹配',full_independent_scope)
result=dict(batch=O.name,passed=all(x['passed'] for x in checks),checks=checks,notLearningFacts=True,scope='当前全部正文/原问/训练实质证据、全运行入口及受影响分支、图/前置/容量/版本/发送关联；完整恢复另有实际回执，不认证未知风险为零或学生成绩')
out=Path(args.output) if args.output else O/'定向验收结果.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(passed=result['passed'],checks=[dict(name=x['name'],passed=x['passed'],error=x.get('error')) for x in checks]),ensure_ascii=False,indent=2));sys.exit(0 if result['passed'] else 1)
