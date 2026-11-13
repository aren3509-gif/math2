"""合并独立章节相对明确共同基线的差异；歧义报告后拒绝写入，不以合并替代数学独审。"""
import sys,json,subprocess,tempfile,copy,os
from pathlib import Path
w=Path(sys.argv[1]).resolve();src=Path(sys.argv[2]).resolve();ref=sys.argv[3] if len(sys.argv)>3 else 'HEAD';base=sys.argv[4] if len(sys.argv)>4 else '1f94fb5a5b3922c9bdaecc086a35ede1a71d6b22'
def git(repo,*args):return subprocess.check_output(['git','-C',str(repo),*args])
def blob(repo,rev,rel):
 p=subprocess.run(['git','-C',str(repo),'show',rev+':'+rel],capture_output=True);return p.stdout if p.returncode==0 else None
resolutions=json.loads(Path(os.environ['MATH2_MERGE_RESOLUTIONS']).read_text()) if os.environ.get('MATH2_MERGE_RESOLUTIONS') else {}
missing=object();conflicts=[]
def merge(b,o,t,p):
 if p in resolutions:return copy.deepcopy(resolutions[p])
 if o==t:return copy.deepcopy(o)
 if o==b:return copy.deepcopy(t)
 if t==b:return copy.deepcopy(o)
 if all(isinstance(x,dict) for x in (b,o,t)):
  d={}
  for k in dict.fromkeys(list(o)+list(t)+list(b)):
   bb=b.get(k,missing);oo=o.get(k,missing);tt=t.get(k,missing)
   if oo is missing and tt is missing:continue
   if bb is missing:
    if oo is missing:d[k]=copy.deepcopy(tt)
    elif tt is missing:d[k]=copy.deepcopy(oo)
    elif oo==tt:d[k]=copy.deepcopy(oo)
    else:d[k]=merge(None,oo,tt,p+'/'+str(k))
   elif oo is missing:
    if tt!=bb:conflicts.append(p+'/'+str(k)+' 删除与修改冲突')
   elif tt is missing:
    if oo!=bb:conflicts.append(p+'/'+str(k)+' 修改与删除冲突')
   else:d[k]=merge(bb,oo,tt,p+'/'+str(k))
  return d
 if all(isinstance(x,list) for x in (b,o,t)):
  key=None
  for k in ['rangeId','typeId','parentId','eventId','routeId','stationId','stageId','taskId','instanceId','id','methodId','sourcePath','path','name']:
   if all(all(isinstance(v,dict) and k in v and isinstance(v[k],(str,int)) for v in a) and len(set(v[k] for v in a))==len(a) for a in (b,o,t)) and (b or o or t):key=k;break
  if key:
   orders=[[v[key] for v in a] for a in (b,o,t)]
   if orders[0]!=orders[1] or orders[0]!=orders[2]:
    conflicts.append(p+'['+key+'] 身份顺序或成员集合同时变更，须人工合并');return copy.deepcopy(o)
   maps=[{v[key]:v for v in a} for a in (b,o,t)];d=merge(*maps,p+'['+key+']');return [d[k] for k in d]
 conflicts.append(p);return copy.deepcopy(o)
for repo,rev in [(src,ref),(w,'HEAD')]:
 if subprocess.run(['git','-C',str(repo),'merge-base','--is-ancestor',base,rev],capture_output=True).returncode:
  raise SystemExit('明确基线不是源或目标的共同祖先，拒绝合并')
files=git(src,'diff','--name-only','-z',base,ref).decode().strip('\0').split('\0');changes={}
for rel in filter(None,files):
 if rel in ['授课权.json'] or rel.startswith(('系统原件/学习记录/','系统原件/方案/系统维护/整理记录/')):raise SystemExit('禁止章节包修改受保护路径：'+rel)
 b=blob(src,base,rel);t=blob(src,ref,rel);p=w/rel;o=p.read_bytes() if p.exists() else None
 if rel in resolutions:
  assert isinstance(resolutions[rel],str),'文本裁定必须是明确全文'
  changes[rel]=resolutions[rel].encode('utf-8');continue
 if '/逐题备课/' in rel and rel.endswith('.md') and all(x is not None for x in (b,o,t)):
  # 本轮已验纯模板句清理先规范化三侧，避免把删套话与章节实质改写误报成同一行冲突。
  phrase='这些检查应让用户做一次实际动作，不只说小心。'.encode()
  b,o,t=[x.replace(phrase,b'') for x in (b,o,t)]
 if o==t or b==t:continue
 if o==b:changes[rel]=t;continue
 if b is None or t is None or o is None:conflicts.append(rel+' 添加/删除冲突');continue
 if rel.endswith('.json'):
  try:bs,os,ts=[json.loads(x.decode('utf-8-sig')) for x in (b,o,t)]
  except Exception:conflicts.append(rel+' JSON解析失败');continue
  before=len(conflicts);v=merge(bs,os,ts,rel)
  if len(conflicts)==before:
   import re
   text=o.decode('utf-8-sig');m=re.search(r'^([ ]+)"',text,re.M);indent=len(m[1]) if m else 2;nl='\r\n' if b'\r\n' in o else '\n';data=(json.dumps(v,ensure_ascii=False,indent=indent)+'\n').replace('\n',nl).encode();changes[rel]=(b'\xef\xbb\xbf' if o.startswith(b'\xef\xbb\xbf') else b'')+data
 else:
  with tempfile.TemporaryDirectory() as td:
   q=Path(td)
   for name,data in [('ours',o),('base',b),('theirs',t)]:(q/name).write_bytes(data)
   proc=subprocess.run(['git','merge-file','-p',str(q/'ours'),str(q/'base'),str(q/'theirs')],capture_output=True)
   if proc.returncode:conflicts.append(rel+' 文本冲突')
   else:changes[rel]=proc.stdout
if conflicts:
 print(json.dumps({'passed':False,'conflicts':conflicts},ensure_ascii=False,indent=2));sys.exit(2)
for rel,data in changes.items():
 p=w/rel
 if data is None:p.unlink()
 else:p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
print(json.dumps({'passed':True,'source':str(src),'ref':ref,'changed':sorted(changes)},ensure_ascii=False,indent=2))
