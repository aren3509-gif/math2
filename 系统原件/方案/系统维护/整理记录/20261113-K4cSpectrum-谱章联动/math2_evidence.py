import hashlib,json,subprocess,re
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
def manifest(work):
 w=Path(work).resolve();r=w/'系统原件';out={}
 skip=('学习记录/','方案/系统维护/整理记录/')
 cfg=json.loads((r/'方案/系统维护/当前叙述绑定.json').read_text(encoding='utf-8-sig'))['documents']
 for p in sorted(r.rglob('*')):
  if not p.is_file():continue
  rel=p.relative_to(r).as_posix()
  if rel.startswith(skip) or rel=='方案/系统维护/当前版本清单.json':continue
  b=p.read_bytes()
  if rel in cfg:
   text=b.decode('utf-8-sig')
   for block in cfg[rel]:
    name=block.get('id',block.get('name'));pattern=r'<!-- FACT:'+re.escape(name)+r' -->.*?<!-- /FACT:'+re.escape(name)+r' -->'
    assert len(re.findall(pattern,text,re.S))==1,(rel,name)
    text=re.sub(pattern,lambda m:'<!-- FACT:'+name+' -->DERIVED<!-- /FACT:'+name+' -->',text,flags=re.S)
   b=text.encode()
  out['系统原件/'+rel]=sha(b)
 for rel in ['phone_runtime.py','开课简报.py','协作同步.py','工具/仓库续接核验.py','接收核验.py']:
  out[rel]=sha((w/rel).read_bytes())
 return out
def facts(work):
 s=json.loads((Path(work)/'系统原件/学习记录/系统状态.json').read_text(encoding='utf-8-sig'))
 state={k:v for k,v in s.items() if k not in ['activeMaintenance','preparation','lastCompletedMaintenance'] and k!='previousMaintenanceBeforeK4cSpectrum'}
 records={p.relative_to(Path(work)).as_posix():sha(p.read_bytes()) for p in (Path(work)/'系统原件/学习记录').rglob('*') if p.is_file() and p.name!='系统状态.json'}
 return {'state':state,'learningRecordFiles':records}
def digest(o):return sha(json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())
def envelope(work,base,command,before):
 after=manifest(work);assert before==after,'执行期间源文件变化'
 return {'baseline':base,'executedWorkdir':str(Path(work).resolve()),'command':command,'sourceManifest':after,'sourceDigest':digest(after),'learningFactsDigest':digest(facts(work))}
