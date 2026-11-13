import argparse,hashlib,json,subprocess
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument('work');ap.add_argument('--base',required=True);args=ap.parse_args();w=Path(args.work)
def git(*a):return subprocess.check_output(['git','-C',str(w),*a])
paths=git('ls-tree','-rz','--name-only',args.base,'--','系统原件').decode().strip('\0').split('\0')
hist=('系统原件/方案/系统维护/整理记录/','系统原件/方案/准备验收/核验记录/','系统原件/方案/会话交接/','系统原件/资料/核源记录/','系统原件/资料/来源副本/','系统原件/资料/教学备课母本/来源副本/')
errors=[];checked=0;mins=0;styles=[]
def minute_values(o,p=''):
 out={}
 if isinstance(o,dict):
  for k,v in o.items():
   q=p+'/'+k
   if 'inute' in k and isinstance(v,(int,float)) and not isinstance(v,bool):out[q]=v
   out.update(minute_values(v,q))
 elif isinstance(o,list):
  for i,v in enumerate(o):out.update(minute_values(v,p+'/'+str(i)))
 return out
for rel in paths:
 p=w/rel;old=git('show',args.base+':'+rel)
 if not p.is_file():errors.append('原文件缺失：'+rel);continue
 new=p.read_bytes()
 if old==new:continue
 checked+=1
 if rel.startswith(hist) or (rel.startswith('系统原件/学习记录/') and rel!='系统原件/学习记录/系统状态.json'):
  errors.append('既有历史/学习证据被修改：'+rel)
 if rel=='系统原件/学习记录/系统状态.json':
  a=json.loads(old.decode('utf-8-sig'));b=json.loads(new.decode('utf-8-sig'))
  for k in set(a)|set(b):
   if k in ['activeMaintenance','preparation','lastCompletedMaintenance','previousMaintenanceBeforeK5AuditFix']:continue
   if a.get(k)!=b.get(k):errors.append('真实学习字段改变：'+k)
 if rel.endswith(('.md','.json','.py')):
  if old.startswith(b'\xef\xbb\xbf')!=new.startswith(b'\xef\xbb\xbf'):styles.append('BOM变化：'+rel)
  if b'\r\n' in old and b'\r\n' not in new:styles.append('CRLF转LF：'+rel)
 if rel.endswith('.json'):
  try:a=json.loads(old.decode('utf-8-sig'));b=json.loads(new.decode('utf-8-sig'))
  except ValueError:errors.append('JSON解析失败：'+rel);continue
  ma=minute_values(a);mb=minute_values(b)
  for k,v in ma.items():
   if k not in mb:errors.append('已有分钟字段缺失：'+rel+k);continue
   if k in mb:
    mins+=1
    if mb[k]!=v:errors.append('计划分钟改变：'+rel+k+f' {v}→{mb[k]}')
 if rel=='系统原件/方案/覆盖与容量/逐日执行事件.json':
  a=json.loads(old.decode('utf-8-sig'));b=json.loads(new.decode('utf-8-sig'))
  proj=lambda x:[{k:e.get(k) for k in ['id','day','order','minutes','rangeIds','kind','coversOriginalRange']} for e in x['events']]
  if proj(a)!=proj(b):errors.append('事件日序/分钟/原问范围改变')
print(json.dumps({'passed':not errors,'errors':errors,'changedOriginalFiles':checked,'comparedMinuteFields':mins,'formatWarnings':styles},ensure_ascii=False,indent=2))
raise SystemExit(bool(errors))
