from pathlib import Path
import hashlib,json,subprocess
w=Path('/workspace/math2-k4b-release');r=w/'系统原件';base='819e3d594c6a72ffe6ebe88dadefe20692ce3f83'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
skip=('学习记录/','方案/系统维护/整理记录/','方案/准备验收/核验记录/','方案/会话交接/','资料/核源记录/','资料/来源副本/')
version='方案/系统维护/当前版本清单.json';n1='方案/课堂执行/N1窄屏公式呈现.json'
changed=set()
for s in subprocess.check_output(['git','-C',str(w),'diff','--name-only','-z',base]).decode().split('\0'):
 if s.startswith('系统原件/') and (w/s).is_file():
  rel=s[len('系统原件/'):]
  if not rel.startswith(skip) and rel!=version:changed.add(rel)
for s in subprocess.check_output(['git','-C',str(w),'ls-files','--others','--exclude-standard','-z']).decode().split('\0'):
 if s.startswith('系统原件/') and (w/s).is_file():
  rel=s[len('系统原件/'):]
  if not rel.startswith(skip) and rel!=version:changed.add(rel)
pairs=[('path','sha256'),('relativePath','sha256'),('source','sourceSHA256'),('sourcePath','sourceSHA256'),('methodSourcePath','methodSourceSHA256'),('file','sha256'),('source','sha256'),('t4PriorityPackage','t4PackageSHA256')]
def relpath(p):return p.replace('\\','/').removeprefix('系统原件/')
def wr(p,obj):
 b=p.read_bytes();t=json.dumps(obj,ensure_ascii=False,indent=2)+'\n';p.write_bytes((b'\xef\xbb\xbf' if b.startswith(b'\xef\xbb\xbf') else b'')+t.replace('\n','\r\n' if b'\r\n' in b else '\n').encode())
report={'passed':False,'publicSupportBindings':0,'genericBindings':0,'changedFiles':[],'boundary':'仅当前显式路径原字节绑定；publicSupports须匹配完整schema，不能把复验parts的sourceSHA误改成answer哈希；N1逐式映射和历史/学习文件不动。'}
def walk(o):
 c=0
 if isinstance(o,dict):
  # builder定义的publicSupports：sourceSHA256绑定answer，不是cleanQuestion。
  if all(k in o for k in ['rangeId','cleanQuestion','answer','actualFirstAction','preparedSteps','sourceSHA256']) and isinstance(o['answer'],str):
   p=r/relpath(o['answer']);assert p.is_file(),p;h=sha(p)
   if o['sourceSHA256']!=h:o['sourceSHA256']=h;c+=1;report['publicSupportBindings']+=1
  for pk,hk in pairs:
   p=o.get(pk)
   if isinstance(p,str) and hk in o:
    rel=relpath(p)
    if rel in changed and (r/rel).is_file():
     h=sha(r/rel)
     if o[hk]!=h:o[hk]=h;c+=1;report['genericBindings']+=1
  for v in o.values():c+=walk(v)
 elif isinstance(o,list):
  for v in o:c+=walk(v)
 return c
for round_ in range(6):
 writes=[]
 for p in sorted(r.rglob('*.json')):
  rel=p.relative_to(r).as_posix()
  if rel.startswith(skip) or rel in [version,n1]:continue
  obj=json.loads(p.read_text(encoding='utf-8-sig'));count=walk(obj)
  if count:wr(p,obj);changed.add(rel);writes.append(rel)
 report['changedFiles'].extend(writes)
 if not writes:report['passed']=True;report['rounds']=round_+1;break
assert report['passed'],'绑定未在六轮内收敛，停止并检查，不发布'
p=r/version;obj=json.loads(p.read_text(encoding='utf-8-sig'))
for rel in changed:
 if rel!=version and not rel.startswith(skip):obj['preparationFiles'][rel]=sha(r/rel)
wr(p,obj);report['changedFiles']=sorted(set(report['changedFiles']));Path('/tmp/k4crest-binding-closure.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
