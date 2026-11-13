from pathlib import Path
import json,re,hashlib,sys
W=Path('/workspace/math2-k4b-release')
sha=lambda b:hashlib.sha256(b).hexdigest()
def point(d,p):
 parts=[x.replace('~1','/').replace('~0','~') for x in p.split('/')[1:]]
 for k in parts[:-1]:d=d[int(k)] if isinstance(d,list) else d[k]
 return d,int(parts[-1]) if isinstance(d,list) else parts[-1]
def write_format(old,d):
 text=old.decode('utf-8-sig');lines=text.splitlines();m=re.match(r'^( +)',lines[1]) if len(lines)>1 else None
 nl='\r\n' if b'\r\n' in old else '\n';s=json.dumps(d,ensure_ascii=False,indent=len(m[1]) if m else None)
 if text.endswith('\n'):s+='\n'
 return (b'\xef\xbb\xbf' if old.startswith(b'\xef\xbb\xbf') else b'')+s.replace('\n',nl).encode()
mode=sys.argv[1]
changes={};olds={};report=[]
if mode=='limits':
 patches=json.loads(Path('/tmp/K5-limits-shared-fixes.json').read_text())['patches'];assert len(patches)==37
 for x in patches:
  rel=x['file'];p=W/rel
  if rel not in changes:olds[rel]=p.read_bytes();changes[rel]=json.loads(olds[rel].decode('utf-8-sig'))
  parent,k=point(changes[rel],x['pointer']);assert parent[k]==x['old'],(rel,x['pointer'],parent[k],x['old']);parent[k]=x['new']
  report.append({'file':rel,'pointer':x['pointer'],'old':x['old'],'new':x['new']})
 for rel,d in changes.items():changes[rel]=write_format(olds[rel],d)
elif mode=='public':
 x=json.loads(Path('/tmp/K5-D30-stale-return-conditions.json').read_text());assert x['count']==390
 for e in x['items']:
  rel=e['path'];p=W/rel
  if rel not in changes:olds[rel]=p.read_bytes();changes[rel]=json.loads(olds[rel].decode('utf-8-sig'))
  par,k=point(changes[rel],e['pointer']);assert par[k]==e['old'],(rel,e['pointer'])
  obj,_=point(changes[rel],e['pointer']);assert obj['eventId']=='D30-review_spare-01' and obj['minutes']==25
  par[k]=e['suggestedNew'];report.append({'file':rel,'pointer':e['pointer'],'old':e['old'],'new':e['suggestedNew']})
 for rel,d in changes.items():changes[rel]=write_format(olds[rel],d)
 oldcond=x['items'][0]['old'];newcond=x['items'][0]['suggestedNew']
 obs=json.loads(Path('/tmp/K5-D30-current-md-observation.json').read_text());hits=0
 for e in obs['items']:
  rel=e['path'];p=W/rel;old=p.read_bytes();assert e['allD30Requested25']
  n=old.count(oldcond.encode());assert n==len(e['hits']),(rel,n,len(e['hits']))
  olds[rel]=old;changes[rel]=old.replace(oldcond.encode(),newcond.encode());hits+=n
  report.append({'file':rel,'conditionReplacements':n})
 assert hits==28
 rel='系统原件/方案/覆盖与容量/题型母题逐日分配.md';old=(W/rel).read_bytes();lines=old.decode('utf-8-sig').splitlines(keepends=True)
 target=[i for i,line in enumerate(lines) if '保护后讲练/A09.md)' in line and '共 26 分钟估计' in line];assert len(target)==1,target
 i=target[0];before=lines[i];lines[i]=lines[i].replace('共 26 分钟估计','共 27.5 分钟估计');olds[rel]=old
 changes[rel]=(b'\xef\xbb\xbf' if old.startswith(b'\xef\xbb\xbf') else b'')+''.join(lines).encode()
 report.append({'file':rel,'line':i+1,'old':before,'new':lines[i]})
else:raise ValueError(mode)
# 全部精确前置通过后才开始写，保存此阶段原始字节供独审逆应用核对。
bd=Path('/tmp/K5-'+mode+'-apply-before')
for rel,old in olds.items():
 q=bd/rel;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(old)
for rel,new in changes.items():(W/rel).write_bytes(new)
result={'passed':True,'mode':mode,'mutations':report,'files':{rel:{'before':sha(olds[rel]),'after':sha(new)} for rel,new in changes.items()},'beforeSnapshot':str(bd)}
Path('/tmp/K5-'+mode+'-applied.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(mode,len(report),len(changes))
