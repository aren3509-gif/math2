from pathlib import Path
import ast,copy,hashlib,json,subprocess,sys,tempfile
script=Path('/tmp/math2-K5-tools/k4_invariants.py');raw=script.read_bytes();code=raw.decode();tree=ast.parse(code)
mapping=ast.literal_eval(next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='DERIVED_REFERENCE_CORRECTIONS' for t in n.targets)))
er='系统原件/方案/覆盖与容量/逐日执行事件.json';sr='系统原件/学习记录/系统状态.json';hr='系统原件/方案/系统维护/整理记录/previous/receipt.md';extra='系统原件/其他容量引用.json';first=next(iter(mapping));firstptr=mapping[first]
def put(o,path,val):
 parts=path.split('/')[1:];cur=o
 for i,k in enumerate(parts):
  last=i==len(parts)-1;nxt=parts[i+1] if not last else ''
  if isinstance(cur,list):
   n=int(k)
   while len(cur)<=n:cur.append(None)
   if last:cur[n]=val;return
   if cur[n] is None:cur[n]=[] if nxt.isdigit() else {}
   cur=cur[n]
  else:
   if last:cur[k]=val;return
   if k not in cur:cur[k]=[] if nxt.isdigit() else {}
   cur=cur[k]
def run_case(name,change=None,oldchange=None,expect=False):
 with tempfile.TemporaryDirectory(prefix='K5-invariant-review-') as td:
  w=Path(td);olds={}
  for rel,ptr in mapping.items():
   q={};put(q,ptr,15);put(q,ptr.rsplit('/',1)[0]+'/eventId','D17-repair-01');olds[rel]=q
  olds[first]['fixtureOther']={'capacityMinutes':15}
  olds[extra]={'capacityMinutes':15}
  olds[er]={'events':[{'id':'D17-repair-01','day':17,'order':1,'minutes':15,'kind':'repair','rangeIds':[],'coversOriginalRange':False},{'id':'D30-review_spare-01','day':30,'order':1,'minutes':1,'kind':'shared_spare','rangeIds':[],'coversOriginalRange':False}]}
  olds[sr]={'formalTeachingStarted':True,'currentTask':{'day':2},'activeMaintenance':{'batch':'old'},'previousMaintenanceBeforeK4cRest':{'batch':'Spectrum'}}
  if oldchange:oldchange(olds)
  def write(data):
   for rel,q in data.items():
    p=w/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,ensure_ascii=False))
  write(olds);(w/hr).parent.mkdir(parents=True,exist_ok=True);(w/hr).write_text('historical evidence kept')
  subprocess.run(['git','init','-q',str(w)],check=True);subprocess.run(['git','-C',str(w),'add','.'],check=True);subprocess.run(['git','-C',str(w),'-c','user.name=Isolated Review','-c','user.email=review@example.invalid','commit','-qm','fixture baseline'],check=True)
  base=subprocess.check_output(['git','-C',str(w),'rev-parse','HEAD']).decode().strip();new=copy.deepcopy(olds)
  for rel,ptr in mapping.items():put(new[rel],ptr,1);put(new[rel],ptr.rsplit('/',1)[0]+'/eventId','D30-review_spare-01')
  if change:change(new)
  write(new)
  if name=='historical_raw_bytes_changed':(w/hr).write_text('changed historical evidence')
  p=subprocess.run([sys.executable,'-B',str(script),str(w),'--base',base],capture_output=True,text=True);q=json.loads(p.stdout);ok=(q['passed'] is expect and (p.returncode==0) is expect)
  return {'name':name,'expectedPassed':expect,'observedPassed':q['passed'],'exitCode':p.returncode,'acceptedCorrections':len(q['derivedCapacityReferenceCorrections']),'errors':q['errors'],'testPassed':ok}
results=[run_case('all_four_exact_D17_15_to_D30_1',expect=True)]
results.append(run_case('one_capacity_left_at_old_15',lambda q:put(q[first],firstptr,15)))
results.append(run_case('one_current_capacity_wrong_2',lambda q:put(q[first],firstptr,2)))
results.append(run_case('one_current_event_wrong_D29',lambda q:put(q[first],firstptr.rsplit('/',1)[0]+'/eventId','D29-review_spare-01')))
results.append(run_case('one_old_event_wrong_D16',oldchange=lambda q:put(q[first],firstptr.rsplit('/',1)[0]+'/eventId','D16-repair-01')))
results.append(run_case('one_old_capacity_wrong_14',oldchange=lambda q:put(q[first],firstptr,14)))
results.append(run_case('capacity_change_outside_whitelisted_pointer',lambda q:put(q[first],'/fixtureOther/capacityMinutes',1)))
results.append(run_case('capacity_change_outside_whitelisted_file',lambda q:put(q[extra],'/capacityMinutes',1)))
results.append(run_case('real_D30_minutes_changed',lambda q:q[er]['events'][1].update(minutes=2)))
results.append(run_case('real_D30_day_changed',lambda q:q[er]['events'][1].update(day=29)))
results.append(run_case('real_D17_minutes_changed',lambda q:q[er]['events'][0].update(minutes=16)))
results.append(run_case('real_D30_order_changed',lambda q:q[er]['events'][1].update(order=2)))
results.append(run_case('learning_state_changed',lambda q:q[sr]['currentTask'].update(day=3)))
results.append(run_case('old_maintenance_backup_changed',lambda q:q[sr]['previousMaintenanceBeforeK4cRest'].update(batch='changed')))
results.append(run_case('historical_raw_bytes_changed'))
missing=subprocess.run([sys.executable,'-B',str(script),'/workspace/math2-k4b-release'],capture_output=True,text=True)
assert missing.returncode==2 and '--base' in missing.stderr
assert script.read_bytes()==raw,'script changed during isolated tests'
report={'passed':all(x['testPassed'] for x in results),'scriptRawSHA256':hashlib.sha256(raw).hexdigest(),'executionMode':'Complete frozen invariants script executed against separate temporary Git fixtures; no repository mutation','caseCount':len(results),'cases':results,'requiredBaseArgumentRejected':True}
Path('/tmp/K5-admin-reference-countertests.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'passed':report['passed'],'scriptRawSHA256':report['scriptRawSHA256'],'caseCount':len(results),'unexpected':[x for x in results if not x['testPassed']],'result':'/tmp/K5-admin-reference-countertests.json'},ensure_ascii=False,indent=2))
