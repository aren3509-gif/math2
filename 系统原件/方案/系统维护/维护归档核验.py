"""维护包只在修改前保存完整业务源一次；报告/差分不应再次夹带大文件全文。"""
import hashlib,json,subprocess
from pathlib import Path
LIMIT=256*1024
SUFFIXES={'.json','.md','.py'}
def fingerprints(data,suffix=None,descendants=False):
 result={('raw',hashlib.sha256(data).hexdigest())}
 try:obj=json.loads(data.decode('utf-8-sig'))
 except (ValueError,UnicodeError):return result
 def visit(value):
  if isinstance(value,(dict,list)):
   raw=json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
   if len(raw)>=LIMIT:result.add(('json',hashlib.sha256(raw).hexdigest()))
   if descendants:
    for child in (value.values() if isinstance(value,dict) else value):visit(child)
  elif descendants and isinstance(value,str):
   raw=value.encode()
   if len(raw)>=LIMIT:result.add(('raw',hashlib.sha256(raw).hexdigest()))
 visit(obj)
 return result

def check(work,batch,base):
 work=Path(work).resolve();system=work/'系统原件';archive=system/'方案/系统维护/整理记录'/batch
 assert archive.is_dir() and archive.resolve().is_relative_to((system/'方案/系统维护/整理记录').resolve())
 sources={}
 # 只读现行业务文本和该批基线；已封存历史不改、不递归作当前源。
 for p in system.rglob('*'):
  if not p.is_file() or p.stat().st_size<LIMIT:continue
  rel=p.relative_to(system).as_posix()
  if rel.startswith(('方案/系统维护/整理记录/','方案/准备验收/核验记录/','方案/会话交接/','资料/来源副本/','资料/教学备课母本/来源副本/','资料/核源记录/','学习记录/')):continue
  for fp in fingerprints(p.read_bytes(),p.suffix):sources.setdefault(fp,[]).append('current:系统原件/'+rel)
 rows=subprocess.check_output(['git','ls-tree','-r','-l','-z',base,'--','系统原件'],cwd=work).decode().strip('\0').split('\0')
 for row in rows:
  if not row:continue
  meta,rel=row.split('\t',1);size=meta.split()[-1]
  if not size.isdigit() or int(size)<LIMIT:continue
  if any('/'+x+'/' in '/'+rel+'/' for x in ['整理记录','核验记录','会话交接','来源副本','核源记录','学习记录']):continue
  data=subprocess.check_output(['git','show',base+':'+rel],cwd=work)
  for fp in fingerprints(data,Path(rel).suffix):sources.setdefault(fp,[]).append(base+':'+rel)
 duplicates=[];total=before_bytes=0;large_reports=[]
 for p in archive.rglob('*'):
  if not p.is_file():continue
  rel=p.relative_to(archive).as_posix();n=p.stat().st_size;total+=n
  if rel.startswith('修改前/'):
   before_bytes+=n;source='系统原件/'+rel[len('修改前/'):]
   raw=subprocess.run(['git','show',base+':'+source],cwd=work,capture_output=True)
   assert raw.returncode==0 and raw.stdout==p.read_bytes(),('修改前必须精确对应本批Git基线',rel)
   continue
  if n>=LIMIT:
   matches=set()
   for fp in fingerprints(p.read_bytes(),p.suffix,descendants=True):matches.update(sources.get(fp,[]))
   if matches:duplicates.append({'file':rel,'bytes':n,'duplicatesSource':sorted(matches)})
   else:large_reports.append({'file':rel,'bytes':n})
 return {'passed':not duplicates,'batch':batch,'base':base,'totalBytes':total,'singleBeforeBytes':before_bytes,'evidenceBytes':total-before_bytes,'extraLargeSourceCopies':duplicates,'largeReports':large_reports,'historyPolicy':'只读旧包与基线，不重写历史；原字节守恒由同批不变项核验另核'}
