import json,copy,re,hashlib,difflib,subprocess
from pathlib import Path
ROOT=Path('/workspace/math2-k4b-release');B=ROOT/'系统原件';P=B/'资料/教学备课母本'; SNAP=Path('/tmp/k5props-r2-before');SNAP.mkdir(exist_ok=True)
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
q=load(P/'逐题教师备课.json');canon={r['id']:r for pp in q['parents'] for r in pp['ranges']};ids={x['rangeId'] for x in load(ROOT/'进度/方法体系工作/一元性质证明与最值.json')['范围证据']};evdoc=load(B/'方案/覆盖与容量/逐日执行事件.json');em={e['id']:e for e in evdoc['events']};training=load(P/'N1训练与补救/训练执行索引.json');seqs={s['rangeId']:s for t in training['types'] for s in t['sequence'] if s['rangeId'] in ids}
changes=[];before={};docs={};md_before={}
def grab(p):
 if p not in docs:
  before[p]=p.read_bytes();docs[p]=load(p)
 return docs[p]
def change(obj,key,val,p,path,why):
 if obj.get(key)==val:return
 changes.append({'file':p.relative_to(ROOT).as_posix(),'pointer':path+'/'+key,'before':copy.deepcopy(obj.get(key)),'after':copy.deepcopy(val),'reason':why});obj[key]=copy.deepcopy(val)
def objects(obj,path=''):
 if isinstance(obj,dict):
  yield obj,path
  for k,v in obj.items():
   if k in ['originalRange','completeWitness','completeWitnesses','routeSource','sourceBindings','legacyClassificationBackupOnly'] or 'witness' in k.lower():continue
   yield from objects(v,path+'/'+k)
 elif isinstance(obj,list):
  for i,v in enumerate(obj):yield from objects(v,path+'/'+str(i))
def explicit(o,path):
 v=o.get('rangeId') or o.get('id')
 if isinstance(v,str) and v.startswith('M2-'):return v
 tail=path.rsplit('/',1)[-1]
 return tail if tail in ids else None
# All current JSON is inspected. Only schema-qualified fields tied to this chapter can change.
paths=[]
for prefix in [P,B/'方案/覆盖与容量',B/'资料/数据']:
 for p in prefix.rglob('*.json'):
  if any(s in p.as_posix() for s in ['来源副本/','整理记录/','核验记录/','核源记录/','学习记录/']):continue
  paths.append(p)
# 1. Flat members have their own complete canonical task and methods; motherRangeId is never read here.
for p in [P/'同型训练索引.json',B/'方案/覆盖与容量/题型母题逐日分配.json']:
 d=grab(p)
 for i,row in enumerate(d['ranges']):
  rid=row['rangeId']
  if rid not in ids:continue
  r=canon[rid];at='/ranges/'+str(i)
  for k in ['why','firstAction','conditions','steps','checks','pitfalls','methodNames','typeFramework','effectiveAnswerFramework']:
   if k in row:change(row,k,r[k],p,at,'本记录rangeId绑定本成员；母例不是成员内容的来源')
  if isinstance(row.get('rangeSpecificFramework'),str):change(row,'rangeSpecificFramework',r['typeFramework'],p,at,'范围专用文本逐成员核；布尔标记不改类型')
  if isinstance(row.get('requiredOutputs'),str):change(row,'requiredOutputs',r['target'],p,at,'恢复本原问完整所求，不用母例所求盖成员')
# 2. Real gate edges. Runtime complete() does not recurse, so explicit consumer lists need the required tool too.
newedges={'D17-concept-02':['D12-concept-02'],'D18-concept-02':['D09-concept-01'],'D23-question-04':['D18-concept-01']}
# Q06's general explanation actually consumes the same-day construction lesson; the special example alone remains a quick branch.
extra_by_range={'M2-2016-Q21-P02':['D18-concept-01'],'M2-2020-Q06-WHOLE':['D18-concept-02','D09-concept-01']}
need={}
for rid in ids:
 old=canon[rid].get('knowledgePrerequisiteEventIds',[]);n=list(old)
 for x in extra_by_range.get(rid,[]):
  if x not in n:n.append(x)
 if 'D17-concept-02' in n:
  for x in ['D12-concept-01','D12-concept-02']:
   if x not in n:n.append(x)
 if 'D18-concept-02' in n:
  for x in ['D18-concept-01','D12-concept-02','D09-concept-01']:
   if x not in n:n.append(x)
 if n!=old:need[rid]=n
# Mutate all actual per-range prerequisite fields; no generic inherited context and no invented source schemas.
for p in paths:
 d=grab(p)
 for o,at in list(objects(d)):
  rid=explicit(o,at)
  if rid in need:
   for k in ['knowledgePrerequisiteEventIds','prerequisites','prerequisiteEventIds']:
    if k in o and isinstance(o[k],list):change(o,k,list(dict.fromkeys(o[k]+need[rid])),p,at,'当前本范围真实前置；运行入口逐项核，不能靠概念完成标志代替未声明工具')
   if p==P/'有效备课修订.json':change(o,'knowledgePrerequisiteEventIds',need[rid],p,at,'有效来源保留新增必要门控')
  # A23 section is a literal heading, not prose aliases.
  if rid=='M2-2023-Q21-P02':
   for subkey in ['failureReturn','failure']:
    sub=o.get(subkey)
    if isinstance(sub,dict) and 'section' in sub:change(sub,'section','## M2-2023-Q21-P02',p,at+'/'+subkey,'按当前教师正文实际标题定位')
  # Derived mother release follows the actual answer event; not the old ID prefix.
  if rid in ids and all(k in o for k in ['eventId','answerAndFrameworkReleaseEventId','releaseDay']):
   release=em[o['answerAndFrameworkReleaseEventId']]['day'];change(o,'releaseDay',release,p,at,'实际核答事件日，修派生引用，不搬原事件')
  eid=o.get('id') or o.get('eventId')
  if eid in newedges:
   for k in ['knowledgePrerequisiteEventIds','budgetDependsOnEventIds','requiredPriorEventIds']:
    if k in o and isinstance(o[k],list):change(o,k,list(dict.fromkeys(o[k]+newedges[eid])),p,at,'新主法需要的真实前置门控')
   if eid=='D23-question-04' and 'earliestDay' in o:change(o,'earliestDay',18,p,at,'Lagrange第18天才首教；最早可用日随新前置同步，实际day23不动')
 # Group lists distinguish mother prerequisite from all-member union.
 for key in ['groups','types']:
  for i,g in enumerate(d.get(key,[])):
   if not isinstance(g,dict) or g.get('typeId') not in {canon[x]['typeId'] for x in ids}:continue
   mr=g.get('motherExample',{}).get('rangeId') or g.get('motherRangeId');at='/'+key+'/'+str(i)
   if mr in need and 'knowledgePrerequisiteEventIds' in g:change(g,'knowledgePrerequisiteEventIds',list(dict.fromkeys(g['knowledgePrerequisiteEventIds']+need[mr])),p,at,'仅母例本身前置，不把成员并集倒灌母例')
   if 'allMemberPrerequisiteEventIds' in g:
    add=[v for member in g.get('members',[]) for v in need.get(member['rangeId'],[])]
    change(g,'allMemberPrerequisiteEventIds',list(dict.fromkeys(g['allMemberPrerequisiteEventIds']+add)),p,at,'仅全部成员登记并集；非母例准入列表')
# Event direct range gate must include Q06 and actual newly declared dependencies for its own source event.
p=B/'方案/覆盖与容量/逐日执行事件.json';d=grab(p)
for i,e in enumerate(d['events']):
 these=[rid for rid in e.get('rangeIds',[]) if rid in need]
 if not these or e['kind']!='question':continue
 add=[v for rid in these for v in need[rid]]
 for k in ['knowledgePrerequisiteEventIds','budgetDependsOnEventIds']:change(e,k,list(dict.fromkeys(e.get(k,[])+add)),p,'/events/'+str(i),'本原问实际逐项门控，保留原合法依赖')
# 3. Ordinary failures and S2 source budgets follow already-correct member sequence budgets, not old type slots.
# Sequence mathematical text is verified and retained. Only its new prerequisite lists changed above.
tr=grab(P/'N1训练与补救/训练执行索引.json');actual_seq={s['rangeId']:s for t in tr['types'] for s in t['sequence'] if s['rangeId'] in ids}
for p in paths:
 d=grab(p)
 for o,at in objects(d):
  # A type's ordinaryFailureReturn intentionally uses that type's mother, unlike flat members.
  if 'ordinaryFailureReturn' in o:
   mr=o.get('motherRangeId')
   if mr in ids:
    sub=o['ordinaryFailureReturn'];r=canon[mr]
    for k in ['firstAction','conditions']:
     if k in sub:change(sub,k,r[k],p,at+'/ordinaryFailureReturn','该槽只绑定本类型母例；从母例当前逐题正文取值')
    if 'slot' in sub:change(sub,'slot',actual_seq[mr]['failureReturn']['budget'],p,at+'/ordinaryFailureReturn','复用本成员已核实际同日失败资源，不回用过去日期')
  rid=explicit(o,at)
  if rid in ids and 'taughtSourceEventId' in o and 'earliestDelayedDay' in o:
   src=em[o['taughtSourceEventId']];earliest=src['day']+1
   change(o,'earliestDelayedDay',earliest,p,at,'派生跨自然日下限；31仅表示本30天内无位置，不新增第31天')
   cs=[x for x in o.get('candidates',[]) if x['day']>=earliest]
   change(o,'candidates',cs,p,at,'清除源任务之前/同日不能作异日保持的名义候选')
   if not cs:change(o,'noCandidateReason','原源任务实际第30天，跨日门槛为31；本30天计划内没有合法异日候选。此数值只标明不可启用，不新增第31天、事件或容量；同日1分钟不能冒充完整保持。',p,at,'如实保留未安排，不用不存在的足额槽')
   if isinstance(o.get('failure'),dict) and 'sourceBudget' in o['failure']:change(o['failure'],'sourceBudget',actual_seq[rid]['failureReturn']['budget'],p,at+'/failure','训练失败来源预算与本成员实际源事件一致')
# Preserve JSON original BOM, and original line endings of unchanged lines, including mixed files.
def write_bytes(p,s):
 raw=before.get(p,p.read_bytes());original=raw.decode('utf-8-sig');bom=raw.startswith(b'\xef\xbb\xbf');lines=original.splitlines(keepends=True);old=[x.replace('\r\n','\n') for x in lines];new=s.replace('\r\n','\n').splitlines(keepends=True);nl='\r\n' if original.count('\r\n')>original.count('\n')/2 else '\n';out=[]
 for tag,a,z,c,e in difflib.SequenceMatcher(None,old,new,autojunk=False).get_opcodes():
  if tag=='equal':out.extend(lines[a:z])
  elif tag in ['replace','insert']:out.extend(x.replace('\n',nl) for x in new[c:e])
 dst=(b'\xef\xbb\xbf' if bom else b'')+''.join(out).encode();p.write_bytes(dst)
modified=[]
for p,doc in docs.items():
 raw=before[p];new=json.dumps(doc,ensure_ascii=False,indent=2)+'\n'
 if json.loads(raw.decode('utf-8-sig'))==doc:continue
 rel=p.relative_to(ROOT);snapshot=SNAP/rel;snapshot.parent.mkdir(parents=True,exist_ok=True);snapshot.write_bytes(raw);write_bytes(p,new);modified.append(p)
# Text prerequisite consumers only. Mathematical bodies, original stems and net questions are not rewritten.
for p in [P/'同型训练索引.md',B/'方案/覆盖与容量/题型母题逐日分配.md']:
 original=p.read_bytes();s=original.decode('utf-8-sig');lines=s.splitlines(keepends=True)
 for i,line in enumerate(lines):
  if not line.startswith('|M2-'):continue
  rid=line.split('，',1)[0][1:]
  if rid not in need:continue
  parts=line.split('|');parts[3]='、'.join(list(dict.fromkeys(parts[3].split('、')+need[rid])));lines[i]='|'.join(parts)
 ns=''.join(lines)
 if ns!=s:before[p]=original;sp=SNAP/p.relative_to(ROOT);sp.parent.mkdir(parents=True,exist_ok=True);sp.write_bytes(original);write_bytes(p,ns);modified.append(p)
# Actual question-source prerequisite headers and exact audit release strings mirror the changed lists.
for rid,n in need.items():
 seq=actual_seq[rid];p=B/seq['answer'];original=p.read_bytes();s=original.decode('utf-8-sig').replace('\r\n','\n');h='## '+rid+'\n'
 if h not in s:raise AssertionError((rid,'missing source section'))
 a=s.index(h);z=s.find('\n## ',a+len(h));z=len(s) if z<0 else z;part=s[a:z]
 formatted='、'.join('`'+x+'`（第'+str(em[x]['day'])+'天·序'+str(em[x]['order'])+'）' for x in n)
 if '排程前置：' in part:part=re.sub(r'(?m)^排程前置：[^\n]*',lambda _:'排程前置：'+formatted,part,count=1)
 elif '相关前置：' in part:part=re.sub(r'(?m)^相关前置：[^\n]*',lambda _:'相关前置：'+'、'.join(n),part,count=1)
 else:part=part.replace(h,h+'\n实际必要前置：'+formatted+'；按真实完成门控，不把日号当已教。\n',1)
 ns=s[:a]+part+s[z:]
 ns=re.sub(r'(### '+re.escape(rid)+r'｜[^\n]*\n[^\n]*\n)所需前置事件：[^\n]*',lambda m:m.group(1)+'所需前置事件：'+formatted,ns,count=1)
 if ns!=s:
  if p not in before:before[p]=original;sp=SNAP/p.relative_to(ROOT);sp.parent.mkdir(parents=True,exist_ok=True);sp.write_bytes(original)
  write_bytes(p,ns)
  if p not in modified:modified.append(p)
# Gates on concepts are in the event ledger, state that concrete prerequisite at the existing source entry.
for fn,txt in [('图形-D17-凹凸渐近线与曲率.md','本段渐近线展开实际需要第12天D12-concept-02有限展开（含保留抵消精度），与D12-concept-01一般极限共同核真实完成；未通先补本段所需动作，不把事件ID当已学。'),('微分应用-D18-中值与构造.md','D18-concept-02第2轮复用积分因子之前，须真实完成第9天D09-concept-01；本事件的罗尔/余项同时依D18-concept-01与D12-concept-02。事件与下游当前范围已列必要门控，不以日期或准备稿冒充已教。')]:
 p=P/'M1概念实做'/fn;raw=p.read_bytes();s=raw.decode('utf-8-sig');marker='## D17-concept-02 三类渐近线' if fn.startswith('图形') else '## D18-concept-02 泰勒余项及目标构造';ns=s.replace(marker,marker+'\n\n'+txt,1)
 before[p]=raw;sp=SNAP/p.relative_to(ROOT);sp.parent.mkdir(parents=True,exist_ok=True);sp.write_bytes(raw);write_bytes(p,ns);modified.append(p)
# No repository acceptance or source-hash synchronization here.
report={'phase':'作者r2修正，待未施工方复核','root':str(ROOT),'rangeScope':sorted(ids),'directMemberRule':'own rangeId/id > explicit dictionary range key；motherRangeId仅普通母例失败槽使用','changedFields':changes,'modifiedFiles':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in modified},'prerequisiteRanges':need,'runtimeFinding':'T1.prepare依赖并集后逐项调用S2.complete；complete不递归，因此当前范围直列本次新增必需工具，保留原有效前置。','immutableEventProjection':['id','day','order','kind','minutes','rangeIds'],'notTouched':['真实学习','原问净题与保护','历史与completeWitness','SHA/nar/版本/activeMaintenance'],'firstFreezeFailureReportPreserved':'/tmp/K5-properties-blocking-01.json'}
Path('/tmp/K5-properties-r2-changes.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print('实际变更文件',len(modified),'结构字段',len(changes),'前置范围',len(need));print('\n'.join(report['modifiedFiles']))
