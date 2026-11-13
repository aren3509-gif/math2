"""在独立发布检出中按真实独审和核验结果登记维护；不生成学习事实。"""
import argparse,copy,hashlib,importlib.util,json,subprocess
from datetime import datetime,timedelta,timezone
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument('work');ap.add_argument('batch');ap.add_argument('mode',choices=['prepare','final']);ap.add_argument('--reviews',nargs='*',default=[]);ap.add_argument('--regression');ap.add_argument('--invariants');ap.add_argument('--scope',required=True);ap.add_argument('--base',required=True);a=ap.parse_args()
w=Path(a.work).resolve();r=w/'系统原件';bdrel='方案/系统维护/整理记录/'+a.batch;bd=r/bdrel
assert len(a.batch.split('-'))>1 and a.batch.split('-')[1]=='K5AuditFix','本工具只接受K5AuditFix批次身份'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
rd=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
def wr(p,d):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 old=p.read_bytes() if p.exists() else b'';nl='\r\n' if b'\r\n' in old else '\n';s=json.dumps(d,ensure_ascii=False,indent=2)+'\n'
 p.write_bytes((b'\xef\xbb\xbf' if old.startswith(b'\xef\xbb\xbf') else b'')+s.replace('\n',nl).encode())
def git(*args):return subprocess.check_output(['git','-C',str(w),*args])
spec=importlib.util.spec_from_file_location('package_nar',r/'方案/系统维护/当前叙述核验.py');nar=importlib.util.module_from_spec(spec);spec.loader.exec_module(nar)
now=lambda:datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

import math2_evidence as ev

def verify_reports(reg,inv):
 current=ev.manifest(w)
 for report in [reg,inv]:
  evidence=report.get('executionEvidence',{})
  assert evidence.get('executedWorkdir')==str(w),'核验执行目录不一致'
  assert evidence.get('sourceDigest')==ev.digest(evidence.get('sourceManifest')), '核验源摘要不符'
  required='k4_invariants.py' if report is inv else '全量入口回归.py'
  assert any(str(x).endswith(required) for x in evidence.get('command',[])), '核验执行命令不符'
  assert evidence.get('baseline')==a.base, '核验报告基线不一致'
  assert evidence.get('sourceManifest')==current, '核验报告已过期或来源不一致'
  assert evidence.get('learningFactsDigest')==ev.digest(ev.facts(w)), '核验后真实学习状态变化'
 return current


def sync_preserving_format():
 formats={}
 for rel in nar.document_views(r):
  q=r/rel;b=q.read_bytes();formats[q]=b
 nar.sync(r)
 for q,old in formats.items():
  text=q.read_bytes().decode('utf-8-sig').replace('\r\n','\n');before=old.decode('utf-8-sig').replace('\r\n','\n')
  if text==before:q.write_bytes(old)
  else:q.write_bytes((b'\xef\xbb\xbf' if old.startswith(b'\xef\xbb\xbf') else b'')+text.replace('\n','\r\n' if b'\r\n' in old else '\n').encode())


archive_spec=importlib.util.spec_from_file_location('package_archive_check',r/'方案/系统维护/维护归档核验.py');archive_check=importlib.util.module_from_spec(archive_spec);archive_spec.loader.exec_module(archive_check)
def verify_archive():
 result=archive_check.check(w,a.batch,a.base)
 assert result['passed'],('维护包不得再次全量复制业务大文件',result['extraLargeSourceCopies'])
 result['measuredBeforeWritingThisReport']=True
 wr(bd/'归档体积核验.json',result)
 return result

sp=r/'学习记录/系统状态.json';vp=r/'方案/系统维护/当前版本清单.json'
if a.mode=='prepare':
 assert a.reviews and a.regression and a.invariants,'必须提供实际独审和实际运行证据'
 reports=[]
 for path in a.reviews:
  q=rd(path);assert q.get('passed') is True,(path,'独审未通过')
  for rel,h in q.get('reviewedFiles',{}).items():assert sha(w/rel)==h,('审后字节变化',rel)
  assert q.get('reviewedFiles'),'独审须有实际已读文件校验值'
  reports.append(q)
 assert {'method_change_and_consumer_review','public_cleanup_and_archive_review'} <= {q.get('reviewKind') for q in reports}, '须具备本批两项方法/实际消费者及公共清理/归档工具的真实独审，不能冒用旧全体系审查'
 reg=rd(a.regression);inv=rd(a.invariants)
 assert reg.get('passed') is True and inv.get('passed') is True,'实际回归/不变项核验未过'
 verified_manifest=verify_reports(reg,inv);verified_facts=ev.digest(ev.facts(w))
 statuses=[' M '+p for p in git('diff','--name-only','-z',a.base).decode().strip('\0').split('\0') if p]+['?? '+p for p in git('ls-files','--others','--exclude-standard','-z').decode().strip('\0').split('\0') if p]
 changed=[]
 for s in statuses:
  if s and s[3:].startswith('系统原件/') and (w/s[3:]).is_file():
   rel=s[3:][len('系统原件/'):]
   if not rel.startswith(bdrel+'/'):changed.append(rel)
 assert changed,'没有需要登记的准备改动'
 # 每个本批业务源只在修改前保存一份基线原字节；不复制中间整文件快照。
 snapshot=sorted(set(changed+['学习记录/系统状态.json','方案/系统维护/当前版本清单.json']))
 for rel in snapshot:
  p=bd/'修改前'/rel;p.parent.mkdir(parents=True,exist_ok=True)
  proc=subprocess.run(['git','-C',str(w),'show',a.base+':系统原件/'+rel],capture_output=True)
  if proc.returncode==0:
   if p.exists():assert p.read_bytes()==proc.stdout,('修改前已有不同内容，禁止覆盖',rel)
   else:p.write_bytes(proc.stdout)
 for i,q in enumerate(reports,1):wr(bd/f'独立复核-{i}.json',q)
 wr(bd/'独立复核.json',dict(batch=a.batch,passed=True,reviewCount=len(reports),reports=[f'{bdrel}/独立复核-{i}.json' for i in range(1,len(reports)+1)],notLearningEvidence=True))
 wr(bd/'全量入口回归.json',reg);wr(bd/'不变项核验.json',inv)
 verify_archive()
 s=rd(sp);assert 'previousMaintenanceBeforeK5AuditFix' not in s,'本批备份键已存在，不覆盖'
 assert not s['activeMaintenance'].get('remainingWork') and not s['activeMaintenance'].get('knownOpenPreparationDefects'), '上一批未完项须先显式处理，不得清空';s['previousMaintenanceBefore'+a.batch.split('-')[1]]=copy.deepcopy(s['activeMaintenance'])
 active=copy.deepcopy(s['activeMaintenance']);active.update(batch=a.batch,status=a.batch+'独立复核及全量入口回归通过，等待最终就绪核验',scope=a.scope,overallAccepted=False,executionEntry=bdrel+'/本轮说明.json',verificationReceipt=bdrel+'/定向验收结果.json',finalAcceptanceReceipt=bdrel+'/最终更新验收结果.json',acceptanceMode='direct_update_no_restore_user_requested',restorationRequired=False,remainingWork=[],knownOpenPreparationDefects=[],owners={'root':'本包施工汇总、亲核及维护收口','independent':'未参与本包正文施工的只读独审代理'},acceptanceCondition='本包实际数学与方法联动独审通过、全量入口回归通过；计划分钟与既有学习事实保持，绑定与版本及最终就绪核验通过。')
 # 继承既有后续身份，不据本批小改清空未知待办。
 active.pop('finalRestoreReceipt',None)
 s['activeMaintenance']=active;wr(sp,s)
 v=rd(vp);old=rd(bd/'修改前/方案/系统维护/当前版本清单.json');v['previousAcceptedBatch']=old['currentBatch'];v['currentBatch']=a.batch;v['auditEvidenceBoundary']=a.scope
 for rel in changed:
  if rel not in ['学习记录/系统状态.json','方案/系统维护/当前版本清单.json'] and not rel.startswith('学习记录/'):v['preparationFiles'][rel]=sha(r/rel)
 wr(vp,v)
 wr(bd/'本轮说明.json',dict(batch=a.batch,scope=a.scope,userAuthorization='用户转发Claude全审八项修改清单，并明确2024Q21第一问改动点泰勒、只合点时另核连续介值；2019Q09保课堂洛必达、核答后补等价考场快法。新包只留修改前一份及差分/哈希/报告；保持原计划分钟、原问保护、历史与真实学习事实。二次函数只核放宽条件系数，不声称满足端点导数相等的原题取等。',changedFiles=changed,notLearningEvidence=True,createdAt=now(),actualTeacher=None))
 sync_preserving_format();result=nar.check(r,ready=False)
 wr(bd/'定向验收结果.json',dict(batch=a.batch,passed=result['passed'],errors=result['errors'],normalCheck=result,sourceManifest=verified_manifest,learningFactsDigest=verified_facts,archivedEvidenceSha256={p.relative_to(r).as_posix():sha(p) for p in list(bd.glob('独立复核*.json'))+[bd/'全量入口回归.json',bd/'不变项核验.json']},fullRegressionPassed=reg['passed'],invariantsPassed=inv['passed'],changedFileSha256={x:sha(r/x) for x in changed if x not in ['学习记录/系统状态.json','方案/系统维护/当前版本清单.json']},checkedAt=now()))
 print(json.dumps({'passed':result['passed'],'errors':result['errors']},ensure_ascii=False));assert result['passed']
else:
 proof=rd(bd/'定向验收结果.json');review=rd(bd/'独立复核.json');assert proof['passed'] and review['passed'];verify_archive()
 assert ev.manifest(w)==proof['sourceManifest'], '准备后源文件变化'
 assert ev.digest(ev.facts(w))==proof['learningFactsDigest'], '准备后真实学习事实变化'
 for rel,h in proof['archivedEvidenceSha256'].items():assert sha(r/rel)==h,('准备后归档证据变化',rel)
 derived=set(nar.read(r/nar.CONFIG)['documents'])
 for i in range(1,review['reviewCount']+1):
  for rel,h in rd(bd/f'独立复核-{i}.json')['reviewedFiles'].items():
   if sha(w/rel)!=h:
    assert rel.startswith('系统原件/') and rel[len('系统原件/'):] in derived,('独审后源字节变化',rel)
    assert ev.manifest(w)==proof['sourceManifest'],'只允许已核叙述FACT块派生变化'
 for x,h in proof['changedFileSha256'].items():assert sha(r/x)==h,('验收后字节变化',x)
 tracked=[sp,vp,bd/'定向验收结果.json',bd/'最终更新验收结果.json']+[r/x for x in nar.document_views(r)]
 saved={p:p.read_bytes() if p.exists() else None for p in tracked}
 try:
  s=rd(sp);assert s['activeMaintenance']['batch']==a.batch
  s['activeMaintenance'].update(overallAccepted=True,status=a.batch+'已完成：正文联动独审、全量入口与不变项核验通过；最终就绪核验见同批回执');wr(sp,s)
  sync_preserving_format()
  # 最终状态镜像会变化，真实学习事实在独立不变项核验中另核。
  normal=nar.check(r,ready=False);assert normal['passed'],normal['errors']
  proof.update(normalCheck=normal,checkedAt=now());wr(bd/'定向验收结果.json',proof)
  wr(bd/'最终更新验收结果.json',dict(batch=a.batch,passed=True,acceptanceMode='direct_update_no_restore_user_requested',restorationPerformed=False,archiveCreated=False,acceptedInputDigest=nar.input_digest(r),verificationSha256=sha(bd/'定向验收结果.json'),independentReview=bdrel+'/独立复核.json',independentReviewSha256=sha(bd/'独立复核.json'),completedAt=now(),formalStarted=s.get('formalTeachingStarted'),totalMinutes=sum(e['minutes'] for e in rd(r/'方案/覆盖与容量/逐日执行事件.json')['events']),notLearningEvidence=True))
  assert ev.manifest(w)==proof['sourceManifest'], '最终同步改变已审内容'
  assert ev.digest(ev.facts(w))==proof['learningFactsDigest'], '最终同步改变真实学习事实'
  result=nar.check(r,ready=True);print(json.dumps({'passed':result['passed'],'errors':result['errors']},ensure_ascii=False));assert result['passed']
 except BaseException:
  for p,data in saved.items():
   if data is None:p.unlink(missing_ok=True)
   else:p.write_bytes(data)
  raise
