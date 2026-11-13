import json,sys,re,hashlib,importlib.util,subprocess,collections
from pathlib import Path
sys.dont_write_bytecode=True
root=Path('/workspace/math2-k4b-release');base=root/'系统原件';out=Path('/tmp/K5-limits-final-audit');out.mkdir(exist_ok=True)
def read(p):return json.loads((root/p).read_text(encoding='utf-8-sig'))
choice=read('进度/方法体系工作/极限与连续.json');rows=choice['覆盖细表'];ids={r['rangeId'] for r in rows};types={r['typeId'] for r in rows}
files=json.load(open('/tmp/K5-limits-files.json'));hashes=json.load(open('/tmp/K5-limits-final-freeze-sha.json'))
extras=['phone_runtime.py','原件清单.json','系统原件/方案/课堂执行/T3原题路线.py','系统原件/资料/教学备课母本/N1训练与补救/S2容量资源.json','系统原件/资料/教学备课母本/N1训练与补救/训练执行入口.md']
for r in rows: extras.append('系统原件/'+r['当前净题路径'])
for d in [1,3,4,5,6,7,13,14,17,19,22,23,24,25,26,27,28]:extras.append(f'系统原件/资料/教学备课母本/逐日实施稿/第{d:02d}天.md')
for p in extras:
 hashes[p]=hashlib.sha256((root/p).read_bytes()).hexdigest()
Path('/tmp/K5-limits-final-freeze-sha.json').write_text(json.dumps(hashes,ensure_ascii=False,indent=2)+'\n')
parents=read('系统原件/资料/教学备课母本/逐题教师备课.json')['parents']
canonical={r['id']:r for p in parents for r in p['ranges'] if r['id'] in ids}
# Independently traverse every live nested consumer. Retain every location; deduplicate only displayed values.
keys={'why','firstAction','conditions','steps','checks','typeFramework','effectiveAnswerFramework','rangeSpecificFramework','requiredOutputs','completeRequiredOutputs','preparedSteps','actualFirstAction','teacherOnlyChecks','section','specificStart','minuteBreakdown','ordinaryFailureReturn','publicSupports','returnTask','teacherText','teacherAnswer','answer','cleanDelivery'}
atoms=collections.defaultdict(lambda:collections.defaultdict(list));contexts=[];section_issues=[]
def walk(x,path,scope=None):
 if isinstance(x,dict):
  explicit=x.get('rangeId',x.get('id'))
  if explicit in ids:scope=explicit
  for k in x:
   if k in ids:walk(x[k],path+'/'+k,k)
  if scope in ids:
   contexts.append((path,scope,sorted(x)))
   for k,v in x.items():
    if k in keys:
     val=json.dumps(v,ensure_ascii=False,sort_keys=True)
     atoms[scope][(k,val)].append(path+'/'+k)
   sec=x.get('section');target=x.get('teacherText',x.get('text',x.get('sourcePath')))
   if sec and isinstance(target,str) and target.endswith('.md'):
    p=base/target.replace('\\','/')
    if not p.exists() or sec not in p.read_text(encoding='utf-8-sig'):section_issues.append({'path':path,'target':target,'section':sec})
  for k,v in x.items():
   if k not in ids:walk(v,path+'/'+k,scope)
 elif isinstance(x,list):
  for i,v in enumerate(x):walk(v,path+f'/{i}',scope)
for p in files+['系统原件/方案/覆盖与容量/逐日执行事件.json','系统原件/资料/教学备课母本/N1训练与补救/T3原题动作路线.json','系统原件/资料/教学备课母本/N1训练与补救/S2容量资源.json']:
 if p.endswith('.json'):walk(read(p),p)
with (out/'nested-values.txt').open('w') as f:
 for rid in [r['rangeId'] for r in rows]:
  f.write('\n===== '+rid+' =====\n')
  for (k,v),paths in atoms[rid].items():
   f.write(k+f' ({len(paths)}处) '+v+'\n');f.write('定位 '+paths[0]+'\n')
(out/'nested-locations.json').write_text(json.dumps([{'path':p,'rangeId':rid,'keys':k} for p,rid,k in contexts],ensure_ascii=False,indent=2))
summary={'matchedObjects':len(contexts),'atomOccurrences':sum(len(ps) for a in atoms.values() for ps in a.values()),'uniqueAtomValues':sum(map(len,atoms.values())),'sectionIssues':section_issues}
# Source prerequisite order, minute and original-question invariants are separate from the mathematical audit.
events=read('系统原件/方案/覆盖与容量/逐日执行事件.json')['events'];em={e['id']:e for e in events}
prereq_issues=[]
idx=read('系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json')
sequence=[m for t in idx['types'] if t['typeId'] in types for m in t['sequence']]
for m in sequence:
 for dep in m.get('prerequisites',[]):
  if (em[dep]['day'],em[dep]['order'])>=(m['day'],m['order']):prereq_issues.append([m['rangeId'],dep])
summary['sourcePrerequisiteOrderIssues']=prereq_issues
baseline=json.loads(subprocess.check_output(['git','show','17ebba484091289540e525d4b6b9edb61391f707:系统原件/方案/覆盖与容量/逐日执行事件.json'],cwd=root))
protected_fields=['id','day','order','minutes','rangeIds','kind'];summary['eventProtectedFieldChanges']=[(a['id'],k) for a,z in zip(baseline['events'],events) for k in protected_fields if a.get(k)!=z.get(k)]
summary['eventTotalMinutes']=sum(e['minutes'] for e in events)
summary['cleanQuestionChangedFromStageReview']=[]
for r in rows:
 raw=(base/r['当前净题路径']).read_bytes()
 if hashlib.sha256(raw).hexdigest()!=r['净题原字节SHA256']:summary['cleanQuestionChangedFromStageReview'].append(r['rangeId'])
# Execute real T1 prepare entry for all 32 original ranges, preserving current protection routes and real state.
sys.path.insert(0,str(root));import phone_runtime
with phone_runtime.loader():
 t1=phone_runtime.module('方案/课堂执行/T1课堂任务.py','k5_independent_t1')
 result=[]
 for m in sorted(sequence,key=lambda m:(m['day'],m['order'])):
  try:
   card=t1.prepare(m['eventId'],m['rangeId'])
   (out/(m['rangeId']+'.json')).write_text(json.dumps(card,ensure_ascii=False,indent=2))
   result.append({'rangeId':m['rangeId'],'eventId':m['eventId'],'day':m['day'],'passed':True,'route':card['teachingRoute'],'outputs':card['requiredOutputs'],'studentPayloadPresent':card['studentPayload'] is not None,'lessonPath':card['lesson']['path'],'answerPath':card['answerAfterSubmission']['path']})
  except Exception as e:result.append({'rangeId':m['rangeId'],'eventId':m['eventId'],'day':m['day'],'passed':False,'error':str(e)})
summary['actualT1Results']=result
(out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in summary.items() if k!='actualT1Results'},ensure_ascii=False,indent=2));print('T1',len(result),'failed',[r for r in result if not r['passed']]);print('nested text lines',sum(1 for _ in (out/'nested-values.txt').open()))
