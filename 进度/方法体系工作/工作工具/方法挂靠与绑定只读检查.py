"""独立读取实际方法挂靠、当前材料绑定与事件预算；不写仓库。"""
import argparse,hashlib,json
from collections import Counter
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('work');p.add_argument('--expect-all',action='store_true');a=p.parse_args();r=Path(a.work)/'系统原件'
read=lambda x:json.loads((r/x).read_text(encoding='utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
idx=read('资料/教学备课母本/同型训练索引.json');trunk=read('资料/教学备课母本/主干方法/题型挂靠.json');events=read('方案/覆盖与容量/逐日执行事件.json')['events'];errors=[]
ids=[x['typeId'] for x in idx['groups']];missing=sorted(set(ids)-set(trunk['题型']));extra=sorted(set(trunk['题型'])-set(ids))
if a.expect_all and missing:errors.append({'未挂靠题型':missing})
if extra:errors.append({'挂靠不存在题型':extra})
if any(v!=1 for v in Counter(ids).values()):errors.append('题型ID重复')
for ch,info in trunk['章节'].items():
 q=r/info['文件']
 if not q.is_file():errors.append({'章节文件缺失':ch,'path':info['文件']})
 for tid,entries in trunk['题型'].items():
  for e in entries:
   if e['章']==ch and not any(e.get(k) for k in ['小题主法','大题主法']):errors.append({'空方法':tid,'章':ch})
byday={}
for e in events:byday[e['day']]=byday.get(e['day'],0)+e['minutes']
if any(v>300 for v in byday.values()):errors.append({'单日超300':byday})
pairs=[('path','sha256'),('relativePath','sha256'),('source','sourceSHA256'),('sourcePath','sourceSHA256'),('methodSourcePath','methodSourceSHA256'),('file','sha256'),('source','sha256'),('t4PriorityPackage','t4PackageSHA256')]
skip=('学习记录/','方案/系统维护/整理记录/','方案/准备验收/核验记录/','方案/会话交接/','资料/核源记录/')
bindings=0
for path in r.rglob('*.json'):
 rel=path.relative_to(r).as_posix()
 if rel.startswith(skip):continue
 try:d=json.loads(path.read_text(encoding='utf-8-sig'))
 except Exception:errors.append({'无效JSON':rel});continue
 def walk(o,at=''):
  global bindings
  if isinstance(o,dict):
   for pk,hk in pairs:
    q=o.get(pk);h=o.get(hk)
    if isinstance(q,str) and isinstance(h,str) and len(h)==64:
     q=q.replace('\\','/');q=q[len('系统原件/'):] if q.startswith('系统原件/') else q
     f=r/q
     if f.is_file():
      bindings+=1
      if sha(f)!=h:errors.append({'绑定不符':rel+at,'source':q,'hashKey':hk})
   for k,v in o.items():walk(v,at+'/'+k)
  elif isinstance(o,list):
   for i,v in enumerate(o):walk(v,at+'/'+str(i))
 walk(d)
print(json.dumps({'passed':not errors,'errors':errors,'typeCount':len(ids),'registeredTypeCount':len(trunk['题型']),'missingTypes':missing,'chapterCount':len(trunk['章节']),'checkedBindings':bindings,'eventCount':len(events),'totalMinutes':sum(e['minutes'] for e in events),'maximumDailyMinutes':max(byday.values())},ensure_ascii=False,indent=2))
raise SystemExit(bool(errors))
