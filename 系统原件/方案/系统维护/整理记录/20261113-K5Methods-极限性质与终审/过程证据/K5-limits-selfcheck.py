import json,subprocess,re,hashlib,collections
from pathlib import Path
root=Path('/workspace/math2-limits');b=root/'系统原件';base='17ebba484091289540e525d4b6b9edb61391f707'
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
changes=subprocess.check_output(['git','-C',str(root),'diff','--name-only','-z']).decode().split('\0');changes=[x for x in changes if x]
errors=[];witnesses=0;numeric_diff=[];sha_diff=[];eol=[];all_diffs=[]
def diff(a,c,p=''):
 if isinstance(a,dict)and isinstance(c,dict):
  for k in a:
   if k not in c:yield p+'/'+k,a[k],None
   else:yield from diff(a[k],c[k],p+'/'+k)
  for k in c.keys()-a.keys():yield p+'/'+k,None,c[k]
 elif isinstance(a,list)and isinstance(c,list):
  if len(a)!=len(c):yield p+'/length',len(a),len(c)
  for i,(x,y)in enumerate(zip(a,c)):yield from diff(x,y,p+'/'+str(i))
 elif a!=c:yield p,a,c

def witness(raw):
 text=raw.decode('utf-8-sig');decoder=json.JSONDecoder();out=[]
 for m in re.finditer(r'"completeWitness"\s*:\s*',text):
  _,n=decoder.raw_decode(text,m.end());out.append(text[m.start():n])
 return out
for rel in changes:
 old=subprocess.check_output(['git','-C',str(root),'show',base+':'+rel]);new=(root/rel).read_bytes()
 if old.startswith(b'\xef\xbb\xbf')!=new.startswith(b'\xef\xbb\xbf'):errors.append('BOM变化 '+rel)
 if old.count(b'\r\n')and not new.count(b'\r\n'):errors.append('CRLF丢失 '+rel)
 if old.count(b'\n')>old.count(b'\r\n')and new.count(b'\n')==new.count(b'\r\n'):errors.append('原混合LF丢失 '+rel)
 eol.append({'path':rel,'beforeCRLF':old.count(b'\r\n'),'beforeLF':old.count(b'\n')-old.count(b'\r\n'),'afterCRLF':new.count(b'\r\n'),'afterLF':new.count(b'\n')-new.count(b'\r\n')})
 if rel.endswith('.json'):
  a=json.loads(old.decode('utf-8-sig'));c=json.loads(new.decode('utf-8-sig'));ws=witness(old);wn=witness(new);witnesses+=len(ws)
  if ws!=wn:errors.append('completeWitness原文字节变动 '+rel)
  for p,v,z in diff(a,c):
   all_diffs.append((rel,p))
   if isinstance(v,(int,float))and not isinstance(v,bool)and v!=z and not p.endswith('/length'):
    if '考纲子项对应.json'not in rel:numeric_diff.append((rel,p,v,z))
   if re.search('sha|hash',p,re.I)and v is not None and v!=z:sha_diff.append((rel,p))
   if p.endswith('/protected')and v is not None and v!=z:errors.append('保护改变 '+rel+p)
 if rel.startswith(('系统原件/学习记录/','系统原件/资料/课堂题面/','系统原件/方案/系统维护/整理记录/','系统原件/资料/核源记录/')):errors.append('越界改动 '+rel)
if numeric_diff:errors.append('非元数据数字变化 '+str(numeric_diff[:8]))
if sha_diff:errors.append('工作员改SHA '+str(sha_diff[:8]))
# Teacher range scope and original text are unchanged outside this chapter's 13 missing types.
targets={f'L{i:02d}'for i in range(1,10)}|{'L15','L16','C01','C02'}
rel='系统原件/资料/教学备课母本/逐题教师备课.json';old=json.loads(subprocess.check_output(['git','-C',str(root),'show',base+':'+rel]));new=load(root/rel);ranges={}
for op,np in zip(old['parents'],new['parents']):
 for x,y in zip(op['ranges'],np['ranges']):
  if x.get('typeId')not in targets and x!=y:errors.append('别章范围变动 '+x['id'])
  if x['originalRange']!=y['originalRange']:errors.append('原问变动 '+x['id'])
  if x.get('typeId')in targets:ranges[x['id']]=y
# Existing ownership is unchanged.
rel='系统原件/资料/教学备课母本/主干方法/题型挂靠.json';old=json.loads(subprocess.check_output(['git','-C',str(root),'show',base+':'+rel]));new=load(root/rel)
for k,v in old['题型'].items():
 if new['题型'][k]!=v:errors.append('既有主挂变化 '+k)
if set(new['题型'])-set(old['题型'])!=targets:errors.append('新增主挂范围不符')
# All live T3 locators still exist. Hash fields are deliberately left to the parent.
markers=0
for e in load(b/'资料/教学备课母本/分阶段课堂/T3概念分段映射.json')['events']:
 for st in e['stages']:
  text=(b/st.get('source',e['source'])).read_text(encoding='utf-8-sig')
  for k in ['start','end','answerStart','answerEnd','handoffMarker']:
   if st.get(k):
    markers+=1
    if st[k]not in text:errors.append('T3定位不存 '+e['eventId']+' '+k)
# Check every actual copy of a problem's prepared steps, first action and conditions.
copies=collections.Counter()
for rel in ['资料/教学备课母本/同型训练索引.json','方案/覆盖与容量/题型母题逐日分配.json','资料/教学备课母本/N1训练与补救/训练执行索引.json','资料/教学备课母本/N1训练与补救/S2训练任务.json']:
 def walk(x,rid=None,p=''):
  if isinstance(x,dict):
   direct=x.get('rangeId',x.get('id'))
   if isinstance(direct,str)and direct.startswith('M2-'):rid=direct if direct in ranges else None
   for k in ['teacherText','source','answer','teacherAnswer']:
    z=x.get(k)
    if isinstance(z,str)and z.endswith('.md')and (Path(z).stem+'-WHOLE')in ranges:rid=Path(z).stem+'-WHOLE'
   if rid in ranges:
    for k in ['preparedSteps','actualFirstAction','firstAction','specificStart','conditions']:
     if k in x:
      expect=ranges[rid]['steps' if k=='preparedSteps'else 'firstAction'if k in ['actualFirstAction','specificStart']else k]
      copies[k]+=1
      if x[k]!=expect:errors.append('副本不一致 '+rel+p+'/'+k)
    if 'section'in x:
     copies['section']+=1
     if x['section']!='参考推导与答卷依据（教师使用）':errors.append('定位旧 '+rel+p+'/section')
   for k,v in x.items():
    if k not in ['completeWitness','originalRange']:walk(v,rid,p+'/'+k)
  elif isinstance(x,list):
   for i,y in enumerate(x):walk(y,rid,p+'/'+str(i))
 walk(load(b/rel))
# Only four authorized syllabus JSON records changed.
rel='系统原件/资料/教学备课母本/概念与方法/考纲子项对应.json';old=json.loads(subprocess.check_output(['git','-C',str(root),'show',base+':'+rel]));new=load(root/rel)
for x,y in zip(old['items'],new['items']):
 if x!=y and x['id']not in {'S06-03','S06-04','S10-01','S10-02'}:errors.append('考纲越界 '+x['id'])
report={'作者自检':True,'不是独立复核或发布':True,'passed':not errors,'errors':errors,'changedTrackedFiles':len(changes),'completeWitnessRawUnchanged':witnesses,'allT3LocatorsFound':markers,'consumerCopiesChecked':dict(copies),'existingOwnershipUnchanged':True,'minuteAndDayOrderProtectedNumbersUnchanged':not numeric_diff,'sourceSHAFieldsUnchangedPendingParentRebind':not sha_diff,'eol':eol}
Path('/tmp/K5-limits-selfcheck.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='eol'},ensure_ascii=False,indent=2));raise SystemExit(bool(errors))
