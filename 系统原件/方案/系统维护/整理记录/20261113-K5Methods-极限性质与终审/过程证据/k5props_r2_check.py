import json,hashlib,subprocess,ast,re
from pathlib import Path
R=Path('/workspace/math2-k4b-release');B=R/'系统原件';P=B/'资料/教学备课母本';S=Path('/tmp/k5props-r2-before');rep=json.loads(Path('/tmp/K5-properties-r2-changes.json').read_text());ids=set(rep['rangeScope']);ld=lambda p:json.loads(p.read_text(encoding='utf-8-sig'));errors=[];checked={}
q=ld(P/'逐题教师备课.json');c={x['id']:x for pp in q['parents'] for x in pp['ranges']};ev=ld(B/'方案/覆盖与容量/逐日执行事件.json')['events'];em={e['id']:e for e in ev}
# Independent direct-record checks: no motherRangeId-driven context function.
flat_count=0
for f in ['资料/教学备课母本/同型训练索引.json','方案/覆盖与容量/题型母题逐日分配.json']:
 d=ld(B/f)
 for row in d['ranges']:
  rid=row['rangeId']
  if rid not in ids:continue
  flat_count+=1
  for k in ['firstAction','conditions','why','methodNames','typeFramework','effectiveAnswerFramework']:
   if k in row and row[k]!=c[rid][k]:errors.append([f,rid,k])
  if row['requiredOutputs']!=c[rid]['target']:errors.append([f,rid,'requiredOutputs'])
  if isinstance(row.get('rangeSpecificFramework'),str) and row['rangeSpecificFramework']!=c[rid]['typeFramework']:errors.append([f,rid,'rangeSpecificFramework'])
checked['directFlatMembers']=flat_count
train=ld(P/'N1训练与补救/训练执行索引.json');seq={s['rangeId']:s for t in train['types'] for s in t['sequence'] if s['rangeId'] in ids}
for rid in ids:
 a=seq[rid]
 for k in ['firstAction','conditions','checks']:
  if a[k]!=c[rid][k]:errors.append(['sequence',rid,k])
 if a['requiredOutputs']!=c[rid]['target']:errors.append(['sequence',rid,'requiredOutputs'])
 if not set(c[rid]['knowledgePrerequisiteEventIds'])<=set(a['prerequisites']):errors.append(['sequence',rid,'prerequisites'])
 text=(B/a['answer']).read_text(encoding='utf-8-sig')
 if a['failureReturn']['section'] not in text:errors.append(['sequence',rid,'section'])
checked['sequenceMembers']=len(seq)
# All explicit per-range current mathematical sources, including public support and nested copies.
mathn=0;supportn=0;mn=0
def inspect(x,path,filename):
 global mathn,supportn,mn
 if isinstance(x,dict):
  rid=x.get('rangeId') or x.get('id')
  if rid in ids:
   pairs={'firstAction':'firstAction','conditions':'conditions','why':'why','methodNames':'methodNames','checks':'checks','typeFramework':'typeFramework','effectiveAnswerFramework':'effectiveAnswerFramework','actualFirstAction':'firstAction','preparedSteps':'steps'}
   for k,v in pairs.items():
    if k in x:
     mathn+=1
     if x[k]!=c[rid][v]:errors.append(['explicitMath',filename,path,k,rid])
   if 'preparedSteps' in x:supportn+=1
   if 'eventId' in x and 'answerAndFrameworkReleaseEventId' in x:
    mn+=1
    if x['releaseDay']!=em[x['answerAndFrameworkReleaseEventId']]['day']:errors.append(['motherRelease',filename,path,rid])
  for k,v in x.items():
   if k not in ['originalRange','completeWitness','completeWitnesses','legacyClassificationBackupOnly'] and 'witness' not in k.lower():inspect(v,path+'/'+k,filename)
 elif isinstance(x,list):
  for i,v in enumerate(x):inspect(v,path+'/'+str(i),filename)
for f in [P/'同型训练索引.json',B/'方案/覆盖与容量/题型母题逐日分配.json',P/'N1训练与补救/训练执行索引.json',P/'N1训练与补救/S2训练任务.json',P/'逐题教师备课.json',B/'资料/数据/方法与组合总表.json',P/'N1训练与补救/S2容量资源.json',P/'S1方法题面覆盖.json',P/'N1训练与补救/T3原题动作路线.json']:
 inspect(ld(f),'',f.relative_to(B).as_posix())
checked.update(explicitMathFields=mathn,publicSupports=supportn,motherMetadata=mn)
# Gate edges in actual runtime-consumed event fields, current question sources, all three sequence copies and S2.
for eid,dep in [('D17-concept-02','D12-concept-02'),('D18-concept-02','D09-concept-01'),('D23-question-04','D18-concept-01')]:
 for key in ['knowledgePrerequisiteEventIds','budgetDependsOnEventIds']:
  if dep not in em[eid][key]:errors.append(['eventGate',eid,key,dep])
 if not (em[dep]['day'],em[dep]['order'])<(em[eid]['day'],em[eid]['order']):errors.append(['gateLate',eid,dep])
if em['D23-question-04']['earliestDay']!=18:errors.append(['earliestDay','A15'])
for rid,needed in rep['prerequisiteRanges'].items():
 if not set(needed)<=set(c[rid]['knowledgePrerequisiteEventIds']):errors.append(['canonicalGate',rid])
 for dep in needed:
  eid=seq[rid]['eventId']
  if not (em[dep]['day'],em[dep]['order'])<(em[eid]['day'],em[eid]['order']):errors.append(['consumerGateLate',rid,dep])
 if not set(needed)<=set(em[seq[rid]['eventId']]['knowledgePrerequisiteEventIds']):errors.append(['eventConsumerGate',rid])
s2=ld(P/'N1训练与补救/S2训练任务.json');tasks=[x for x in s2['tasks'] if x['rangeId'] in ids]
for task in tasks:
 rid=task['rangeId'];source=em[task['taughtSourceEventId']]
 if task['earliestDelayedDay']!=source['day']+1:errors.append(['delayedDay',rid])
 if any(x['day']<task['earliestDelayedDay'] for x in task['candidates']):errors.append(['preSourceCandidate',rid])
 if not set(c[rid]['knowledgePrerequisiteEventIds'])<=set(task['prerequisites']):errors.append(['S2Gate',rid])
 if task['failure']['sourceBudget']!=seq[rid]['failureReturn']['budget']:errors.append(['S2SourceBudget',rid])
 if task['failure']['section'] not in (B/task['teacherAnswer']).read_text(encoding='utf-8-sig'):errors.append(['S2section',rid])
for t in train['types']:
 mr=t.get('motherRangeId')
 if mr in ids:
  if t['ordinaryFailureReturn']['slot']!=seq[mr]['failureReturn']['budget']:errors.append(['ordinarySlot',mr])
checked['S2Tasks']=len(tasks)
# Event identity and every fixed numeric budget match the base named by root, not an edited projection.
base=json.loads(subprocess.check_output(['git','show','17ebba484091289540e525d4b6b9edb61391f707:系统原件/方案/覆盖与容量/逐日执行事件.json'],cwd=R).decode('utf-8-sig'))['events'];keys=['id','day','order','kind','minutes','rangeIds'];project=lambda xs:[{k:e.get(k) for k in keys} for e in xs]
if project(base)!=project(ev):errors.append(['eventProjectionChanged'])
# Current raw before-images: no witness or raw hash changed, source/stem/protection and non-target q preserved.
for rel in rep['modifiedFiles']:
 p=R/rel;old=(S/rel).read_bytes();now=p.read_bytes()
 if old.startswith(b'\xef\xbb\xbf')!=now.startswith(b'\xef\xbb\xbf'):errors.append(['BOM',rel])
 if old.count(b'\n')==old.count(b'\r\n') and old.count(b'\n')>0 and now.count(b'\n')!=now.count(b'\r\n'):errors.append(['CRLF',rel])
 if not b'\r\n' in old and b'\r\n' in now:errors.append(['LF',rel])
 if p.suffix=='.json':
  a=json.loads(old.decode('utf-8-sig'));z=ld(p)
  def preserve(a,z,path=''):
   if isinstance(a,dict):
    for k,v in a.items():
     if k not in z:continue
     if (k=='completeWitness' or 'sha256' in k.lower()) and v!=z[k]:errors.append(['witness/hashMutation',rel,path+'/'+k])
     preserve(v,z[k],path+'/'+k)
   elif isinstance(a,list) and isinstance(z,list) and len(a)==len(z):
    for i,(v,w) in enumerate(zip(a,z)):preserve(v,w,path+'/'+str(i))
  preserve(a,z)
qold=ld(S/'系统原件/资料/教学备课母本/逐题教师备课.json');oc={r['id']:r for p in qold['parents'] for r in p['ranges']}
for rid,v in c.items():
 a=dict(oc[rid]);z=dict(v)
 if rid in rep['prerequisiteRanges']:a.pop('knowledgePrerequisiteEventIds');z.pop('knowledgePrerequisiteEventIds')
 # The corrected release day is only a derived mother reference, not the original problem/protection.
 if rid in ids and 'motherExample' in a:a['motherExample']=dict(a['motherExample']);z['motherExample']=dict(z['motherExample']);a['motherExample'].pop('releaseDay',None);z['motherExample'].pop('releaseDay',None)
 if a!=z:errors.append(['canonicalOutsideAllowed',rid])
olds2=ld(S/'系统原件/资料/教学备课母本/N1训练与补救/S2训练任务.json')
for a,z in zip(olds2['tasks'],s2['tasks']):
 if a['rangeId'] in ids and (a['plannedMinutes']!=z['plannedMinutes'] or a['minuteBreakdown']!=z['minuteBreakdown']):errors.append(['minuteActionUnnecessaryChange',a['rangeId']])
checked.update(eventCount=len(ev),totalMinutes=sum(e['minutes'] for e in ev),maxDayMinutes=max(sum(e['minutes'] for e in ev if e['day']==d) for d in range(1,31)),actualMinuteActionsPreserved=sum(len(t['minuteBreakdown']) for t in tasks))
# Gate expression comes from the actual T1 source; evaluate that expression with current schema data.
code=(B/'方案/课堂执行/T1课堂任务.py').read_text(encoding='utf-8-sig');tree=ast.parse(code);expr=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='deps' for t in n.targets) and isinstance(n.value,ast.Call));codeexpr=compile(ast.Expression(expr),'actual_T1_deps','eval')
gate_tests=[]
for eid,rid,want in [('D23-question-04','M2-2016-Q21-P02',['D18-concept-01']),('D17-question-08','M2-2020-Q15-WHOLE',['D12-concept-02']),('D18-question-07','M2-2020-Q06-WHOLE',['D18-concept-02','D09-concept-01'])]:
 deps=eval(codeexpr,{'m':seq[rid],'e':em[eid]});ok=set(want)<=set(deps);gate_tests.append({'eventId':eid,'actualT1DependencyExpressionIncludesRequired':ok,'required':want})
 if not ok:errors.append(['actualT1Expr',eid])
report={'passed':not errors,'identity':'作者r2精确修正读回；非独审与接受','checks':checked,'actualT1ExpressionTests':gate_tests,'livePrepareLimitation':'直接prepare在当前Linux路径遇既存Windows反斜杠配置FileNotFoundError；且本轮尚未由root重绑，未声称现取回归通过。此处独立执行实际T1依赖表达式，完整入口由root统一重绑后回归。','errors':errors,'reviewedFiles':{f:hashlib.sha256((R/f).read_bytes()).hexdigest() for f in rep['modifiedFiles']},'baselineEventProjection':'17ebba484091289540e525d4b6b9edb61391f707','firstFailedReportsPreserved':True}
Path('/tmp/K5-properties-r2-selfcheck.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='reviewedFiles'},ensure_ascii=False,indent=2));raise SystemExit(bool(errors))
