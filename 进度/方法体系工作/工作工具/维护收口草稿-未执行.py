"""在独立发布检出中按真实独审和核验结果登记维护；不生成学习事实。"""
import argparse,copy,hashlib,importlib.util,json,subprocess
from datetime import datetime,timedelta,timezone
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument('work');ap.add_argument('batch');ap.add_argument('mode',choices=['prepare','final']);ap.add_argument('--reviews',nargs='*',default=[]);ap.add_argument('--regression');ap.add_argument('--invariants');ap.add_argument('--scope',required=True);a=ap.parse_args()
w=Path(a.work).resolve();r=w/'系统原件';bdrel='方案/系统维护/整理记录/'+a.batch;bd=r/bdrel
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
rd=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
def wr(p,d):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 old=p.read_bytes() if p.exists() else b'';nl='\r\n' if b'\r\n' in old else '\n';s=json.dumps(d,ensure_ascii=False,indent=2)+'\n'
 p.write_bytes((b'\xef\xbb\xbf' if old.startswith(b'\xef\xbb\xbf') else b'')+s.replace('\n',nl).encode())
def git(*args):return subprocess.check_output(['git','-C',str(w),*args])
spec=importlib.util.spec_from_file_location('package_nar',r/'方案/系统维护/当前叙述核验.py');nar=importlib.util.module_from_spec(spec);spec.loader.exec_module(nar)
now=lambda:datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
sp=r/'学习记录/系统状态.json';vp=r/'方案/系统维护/当前版本清单.json'
if a.mode=='prepare':
 assert a.reviews and a.regression and a.invariants,'必须提供实际独审和实际运行证据'
 reports=[]
 for path in a.reviews:
  q=rd(path);assert q.get('passed') is True,(path,'独审未通过')
  for rel,h in q.get('reviewedFiles',{}).items():assert sha(w/rel)==h,('审后字节变化',rel)
  assert q.get('reviewedFiles'),'独审须有实际已读文件校验值'
  reports.append(q)
 reg=rd(a.regression);inv=rd(a.invariants)
 assert reg.get('passed') is True and inv.get('passed') is True,'实际回归/不变项核验未过'
 statuses=git('status','--porcelain','-z','-uall').decode().strip('\0').split('\0')
 changed=[]
 for s in statuses:
  if s and s[3:].startswith('系统原件/') and (w/s[3:]).is_file():changed.append(s[3:][len('系统原件/'):])
 assert changed,'没有需要登记的准备改动'
 # 留原始HEAD全文，包含维护状态与版本清单；不改已有历史证据。
 snapshot=sorted(set(changed+['学习记录/系统状态.json','方案/系统维护/当前版本清单.json']))
 for rel in snapshot:
  p=bd/'修改前'/rel;p.parent.mkdir(parents=True,exist_ok=True)
  proc=subprocess.run(['git','-C',str(w),'show','HEAD:系统原件/'+rel],capture_output=True)
  if proc.returncode==0:p.write_bytes(proc.stdout)
 for i,q in enumerate(reports,1):wr(bd/f'独立复核-{i}.json',q)
 wr(bd/'独立复核.json',dict(batch=a.batch,passed=True,reviewCount=len(reports),reports=[f'{bdrel}/独立复核-{i}.json' for i in range(1,len(reports)+1)],notLearningEvidence=True))
 wr(bd/'全量入口回归.json',reg);wr(bd/'不变项核验.json',inv)
 s=rd(sp);s['previousMaintenanceBefore'+a.batch.split('-')[1]]=copy.deepcopy(s['activeMaintenance'])
 active=copy.deepcopy(s['activeMaintenance']);active.update(batch=a.batch,status=a.batch+'独立复核及全量入口回归通过，等待最终就绪核验',scope=a.scope,overallAccepted=False,executionEntry=bdrel+'/本轮说明.json',verificationReceipt=bdrel+'/定向验收结果.json',finalAcceptanceReceipt=bdrel+'/最终更新验收结果.json',acceptanceMode='direct_update_no_restore_user_requested',restorationRequired=False,remainingWork=[],knownOpenPreparationDefects=[],owners={'root':'本包施工汇总、亲核及维护收口','independent':'未参与本包正文施工的只读独审代理'},acceptanceCondition='本包实际数学与方法联动独审通过、全量入口回归通过；计划分钟与既有学习事实保持，绑定与版本及最终就绪核验通过。')
 active.pop('finalRestoreReceipt',None);s['activeMaintenance']=active;wr(sp,s)
 v=rd(vp);old=rd(bd/'修改前/方案/系统维护/当前版本清单.json');v['previousAcceptedBatch']=old['currentBatch'];v['currentBatch']=a.batch;v['auditEvidenceBoundary']=a.scope
 for rel in changed:
  if rel not in ['学习记录/系统状态.json','方案/系统维护/当前版本清单.json'] and not rel.startswith('学习记录/'):v['preparationFiles'][rel]=sha(r/rel)
 wr(vp,v)
 wr(bd/'本轮说明.json',dict(batch=a.batch,scope=a.scope,userAuthorization='用户2026-11-12明确接续方法体系K4b，授权按140/150综合选法改整个系统，每包自检与独立复核，计划分钟不改，主线写入须领取授课权后释放。',changedFiles=changed,notLearningEvidence=True,createdAt=now(),actualTeacher=None))
 nar.sync(r);result=nar.check(r,ready=False)
 wr(bd/'定向验收结果.json',dict(batch=a.batch,passed=result['passed'],errors=result['errors'],normalCheck=result,fullRegressionPassed=reg['passed'],invariantsPassed=inv['passed'],changedFileSha256={x:sha(r/x) for x in changed if x not in ['学习记录/系统状态.json','方案/系统维护/当前版本清单.json']},checkedAt=now()))
 print(json.dumps({'passed':result['passed'],'errors':result['errors']},ensure_ascii=False));assert result['passed']
else:
 proof=rd(bd/'定向验收结果.json');review=rd(bd/'独立复核.json');assert proof['passed'] and review['passed']
 for x,h in proof['changedFileSha256'].items():assert sha(r/x)==h,('验收后字节变化',x)
 s=rd(sp);assert s['activeMaintenance']['batch']==a.batch
 s['activeMaintenance'].update(overallAccepted=True,status=a.batch+'已完成：正文联动独审、全量入口与不变项核验通过；最终就绪核验见同批回执');wr(sp,s)
 nar.sync(r)
 # 最终状态镜像会变化，真实学习事实在独立不变项核验中另核。
 normal=nar.check(r,ready=False);assert normal['passed'],normal['errors']
 proof.update(normalCheck=normal,checkedAt=now());wr(bd/'定向验收结果.json',proof)
 wr(bd/'最终更新验收结果.json',dict(batch=a.batch,passed=True,acceptanceMode='direct_update_no_restore_user_requested',restorationPerformed=False,archiveCreated=False,acceptedInputDigest=nar.input_digest(r),verificationSha256=sha(bd/'定向验收结果.json'),independentReview=bdrel+'/独立复核.json',independentReviewSha256=sha(bd/'独立复核.json'),completedAt=now(),formalStarted=s.get('formalTeachingStarted'),totalMinutes=sum(e['minutes'] for e in rd(r/'方案/覆盖与容量/逐日执行事件.json')['events']),notLearningEvidence=True))
 result=nar.check(r,ready=True);print(json.dumps({'passed':result['passed'],'errors':result['errors']},ensure_ascii=False));assert result['passed']
