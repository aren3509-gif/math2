from pathlib import Path
import json,hashlib
r=Path('/workspace/math2-k4b-release');back=Path('/tmp/K5-limits-followup-before');back.mkdir(exist_ok=True)
files=[]
def change(rel,old,new,count):
 p=r/rel;raw=p.read_bytes();a=old.encode();z=new.encode();assert raw.count(a)==count,(rel,raw.count(a));q=back/rel;q.parent.mkdir(exist_ok=True,parents=True);q.write_bytes(raw);out=raw.replace(a,z);p.write_bytes(out);files.append({'path':rel,'beforeSHA256':hashlib.sha256(raw).hexdigest(),'afterSHA256':hashlib.sha256(out).hexdigest(),'replacementCount':count,'old':old,'new':new})
rel='系统原件/资料/教学备课母本/教师专用预留题/M2-2020-Q02.md';p=r/rel;raw=p.read_bytes();before=raw;old='JL-6＋JL-3';new='JL-6＋JL-1';assert raw.count(old.encode())==5,raw.count(old.encode());raw=raw.replace(old.encode(),new.encode());raw=raw.replace('JL-6＋JL-1：JL-6＋JL-1：'.encode(),'JL-6＋JL-1：'.encode());q=back/rel;q.parent.mkdir(exist_ok=True,parents=True);q.write_bytes(before);p.write_bytes(raw);files.append({'path':rel,'beforeSHA256':hashlib.sha256(before).hexdigest(),'afterSHA256':hashlib.sha256(raw).hexdigest(),'meaning':'仅本范围标签改JL-6＋JL-1，去本范围重复代号；保新小标题、原问、原公式、原推导、BOM和换行'})
for day,count in [(11,1),(12,3)]:change(f'系统原件/资料/教学备课母本/逐日实施稿/第{day}天.md','按本日先后接通','按既定日序先后接通',count)
# Plan precise JSON leaf edits; never rewrite a shared file here.
rid='M2-2020-Q02-WHOLE';patch=[];skip=('学习记录/','方案/系统维护/整理记录/','方案/准备验收/核验记录/','方案/会话交接/','资料/核源记录/','资料/教学备课母本/来源副本/','资料/来源副本/');reserved={'completeWitness','originalRange','originalScopeTextCandidate','sharedConditionsCandidate','fullParentStemSnapshot','verifiedStem','originalText','stem','options','legacyClassificationBackupOnly','historicalDecisionEvidence','historicalBodyReferences','candidateFullReferences','routeSource','sourceEvidence'}
for p in (r/'系统原件').rglob('*.json'):
 rel=p.relative_to(r).as_posix();rr=p.relative_to(r/'系统原件').as_posix()
 if rr.startswith(skip):continue
 try:d=json.loads(p.read_text(encoding='utf-8-sig'))
 except:continue
 def walk(x,at='',scope=None):
  if isinstance(x,dict):
   direct=x.get('rangeId',x.get('id'))
   if isinstance(direct,str)and direct.startswith('M2-'):scope=direct
   for k in ['teacherText','source','answer','teacherAnswer']:
    v=x.get(k)
    if isinstance(v,str)and v.endswith('.md')and Path(v).stem=='M2-2020-Q02':scope=rid
   for k,v in x.items():
    if k in reserved:continue
    ptr=at+'/'+k.replace('~','~0').replace('/','~1')
    if k.startswith('M2-')and k.endswith('-WHOLE'):walk(v,ptr,k)
    elif scope==rid and isinstance(v,str)and old in v:patch.append({'file':rel,'pointer':ptr,'rangeId':rid,'old':v,'new':v.replace(old,new)})
    else:walk(v,ptr,scope)
  elif isinstance(x,list):
   for i,v in enumerate(x):
    ptr=at+'/'+str(i)
    if scope==rid and isinstance(v,str)and old in v:patch.append({'file':rel,'pointer':ptr,'rangeId':rid,'old':v,'new':v.replace(old,new)})
    else:walk(v,ptr,scope)
 walk(d)
# Audit's range-specific decision is teacher planning, not a type-level candidate change.
p=r/'进度/方法体系工作/极限与连续.json'
if p.exists():
 d=json.loads(p.read_text(encoding='utf-8-sig'))
 for i,x in enumerate(d['覆盖细表']):
  if x['rangeId']==rid and old in x.get('主法',''):patch.append({'file':p.relative_to(r).as_posix(),'pointer':f'/覆盖细表/{i}/主法','rangeId':rid,'old':x['主法'],'new':x['主法'].replace(old,new)})
Path('/tmp/K5-limits-2020Q02-label-patch.json').write_text(json.dumps({'status':'待root顺序应用，未写共享JSON','patches':patch,'preserve':'C02类型容纳2024Q01的JL-3候选不动；原问、推导、数值、分钟、历史见证不动'},ensure_ascii=False,indent=2)+'\n')
# Expose the final source bytes to the independent reviewer after these further authorized edits.
current=[]
for x in json.loads(Path('/tmp/K5-limits-section-repair.json').read_text())['files']:
 current.append({'path':x['path'],'sha256':hashlib.sha256((r/x['path']).read_bytes()).hexdigest()})
for x in files:
 if x['path']not in {z['path']for z in current}:current.append({'path':x['path'],'sha256':x['afterSHA256']})
Path('/tmp/K5-limits-followup-repair.json').write_text(json.dumps({'authorRepairOnly':True,'filesChangedThisStep':files,'finalMarkdownSHA':current,'pendingSharedJSONPatch':'/tmp/K5-limits-2020Q02-label-patch.json','sharedJSONWritten':False},ensure_ascii=False,indent=2)+'\n')
print('MD writes',len(files),'JSON planned leaves',len(patch))
for x in patch:print(x['file'],x['pointer'])
