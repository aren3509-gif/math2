import argparse,hashlib,json,subprocess
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument('work');ap.add_argument('--base',required=True);args=ap.parse_args();w=Path(args.work)
def git(*a):return subprocess.check_output(['git','-C',str(w),*a])
paths=git('ls-tree','-rz','--name-only',args.base,'--','系统原件').decode().strip('\0').split('\0')
hist=('系统原件/方案/系统维护/整理记录/','系统原件/方案/准备验收/核验记录/','系统原件/方案/会话交接/','系统原件/资料/核源记录/')
errors=[];checked=0;mins=0;styles=[];referenceCorrections=[];retiredReferences=[]
# A01母例已在D30，校正4个派生槽引用；不是变更事件或容量底账。
DERIVED_REFERENCE_CORRECTIONS={'系统原件/方案/覆盖与容量/题型母题逐日分配.json': '/types/48/N1ExecutionPlan/ordinaryFailureReturn/slot/primary/0/capacityMinutes', '系统原件/资料/教学备课母本/N1训练与补救/S2训练任务.json': '/tasks/48/failure/sourceBudget/primary/0/capacityMinutes', '系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json': '/types/48/ordinaryFailureReturn/slot/primary/0/capacityMinutes', '系统原件/资料/教学备课母本/同型训练索引.json': '/groups/48/N1ExecutionPlan/ordinaryFailureReturn/slot/primary/0/capacityMinutes'}
RETIRED_A01_CANDIDATES=[{'resourceId': 'D18-repair-01', 'day': 18, 'capacityMinutes': 15}, {'resourceId': 'D19-repair-01', 'day': 19, 'capacityMinutes': 15}, {'resourceId': 'D20-repair-01', 'day': 20, 'capacityMinutes': 15}, {'resourceId': 'D21-repair-01', 'day': 21, 'capacityMinutes': 15}, {'resourceId': 'D22-repair-01', 'day': 22, 'capacityMinutes': 15}, {'resourceId': 'D23-repair-01', 'day': 23, 'capacityMinutes': 15}, {'resourceId': 'S2-D23-headroom', 'day': 23, 'capacityMinutes': 25}, {'resourceId': 'D24-repair-01', 'day': 24, 'capacityMinutes': 60}, {'resourceId': 'D30-review_spare-01', 'day': 30, 'capacityMinutes': 1}]
RETIRED_FILE='系统原件/资料/教学备课母本/N1训练与补救/S2训练任务.json'
RETIRED_POINTERS={f'/tasks/48/candidates/{i}/capacityMinutes':x['capacityMinutes'] for i,x in enumerate(RETIRED_A01_CANDIDATES)}
def at_pointer(obj,pointer):
 for key in pointer.split('/')[1:]:obj=obj[int(key)] if isinstance(obj,list) else obj[key]
 return obj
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
   if k in ['activeMaintenance','preparation','lastCompletedMaintenance','previousMaintenanceBeforeK5Methods']:continue
   if a.get(k)!=b.get(k):errors.append('真实学习字段改变：'+k)
 if rel.endswith(('.md','.json','.py')):
  if old.startswith(b'\xef\xbb\xbf')!=new.startswith(b'\xef\xbb\xbf'):styles.append('BOM变化：'+rel)
  if b'\r\n' in old and b'\r\n' not in new:styles.append('CRLF转LF：'+rel)
 if rel.endswith('.json'):
  try:a=json.loads(old.decode('utf-8-sig'));b=json.loads(new.decode('utf-8-sig'))
  except ValueError:errors.append('JSON解析失败：'+rel);continue
  ma=minute_values(a);mb=minute_values(b)
  for k,v in ma.items():
   if k not in mb:
    valid=False
    if rel==RETIRED_FILE and RETIRED_POINTERS.get(k)==v:
     old_task=a['tasks'][48];new_task=b['tasks'][48]
     ledger=json.loads((w/'系统原件/方案/覆盖与容量/逐日执行事件.json').read_text(encoding='utf-8-sig'))['events']
     source=next((e for e in ledger if e['id']=='D17-question-03'),None)
     valid=(old_task.get('candidates')==RETIRED_A01_CANDIDATES and new_task.get('candidates')==[] and new_task.get('typeId')=='A01' and new_task.get('taughtSourceEventId')=='D17-question-03' and source is not None and source['day']==30 and new_task.get('earliestDelayedDay')==31)
    if valid:retiredReferences.append({'file':rel,'pointer':k,'old':v,'reason':'A01真实来源在D30，本30天内无合法跨日保持候选，撤除旧候选引用；未删除事件或分钟'})
    else:errors.append('原分钟数字字段缺失且非已审过期候选撤除：'+rel+k)
    continue
   if k in mb:
    mins+=1
    if mb[k]!=v:
     if DERIVED_REFERENCE_CORRECTIONS.get(rel)==k:
      parent_path=k.rsplit('/',1)[0];oa=at_pointer(a,parent_path);ob=at_pointer(b,parent_path)
      actual=next(e for e in json.loads((w/'系统原件/方案/覆盖与容量/逐日执行事件.json').read_text(encoding='utf-8-sig'))['events'] if e['id']=='D30-review_spare-01')
      valid=(v==15 and mb[k]==1 and oa.get('eventId')=='D17-repair-01' and ob.get('eventId')=='D30-review_spare-01' and actual['day']==30 and actual['minutes']==1)
      if valid:referenceCorrections.append({'file':rel,'pointer':k,'old':v,'new':mb[k],'eventId':ob['eventId']})
      else:errors.append('派生槽引用不符合已审精确纠错：'+rel+k)
     else:errors.append('计划分钟改变：'+rel+k+f' {v}→{mb[k]}')
 if rel=='系统原件/方案/覆盖与容量/逐日执行事件.json':
  a=json.loads(old.decode('utf-8-sig'));b=json.loads(new.decode('utf-8-sig'))
  proj=lambda x:[{k:e.get(k) for k in ['id','day','order','minutes','rangeIds','kind','coversOriginalRange']} for e in x['events']]
  if proj(a)!=proj(b):errors.append('事件日序/分钟/原问范围改变')
if len(retiredReferences)!=9:errors.append('本批9个A01过期候选引用撤除未完整匹配')
if len(referenceCorrections)!=4:errors.append('本批4个派生槽引用纠错未完整匹配')
print(json.dumps({'passed':not errors,'errors':errors,'changedOriginalFiles':checked,'comparedMinuteFields':mins,'formatWarnings':styles,'derivedCapacityReferenceCorrections':referenceCorrections,'retiredCandidateCapacityReferences':retiredReferences},ensure_ascii=False,indent=2))
raise SystemExit(bool(errors))
