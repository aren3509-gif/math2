"""从已验归档链与T2增量恢复到独立目录；逐文件读回并运行本轮检查。"""
from pathlib import Path
import datetime,hashlib,importlib.util,json,os,shutil,subprocess,sys,uuid,zipfile
O=Path(__file__).resolve().parent;R=O.parents[3];BATCH=O.name
RECEIPT=O/'最终恢复结果.json';rel_receipt=RECEIPT.relative_to(R).as_posix()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def write(p,j):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(j,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def inventory(root):
 out={}
 for here,dirs,files in os.walk(root):
  here=Path(here);dirs[:]=[d for d in dirs if d!='__pycache__' and here/d!=root/'方案/系统维护/恢复验证']
  for name in files:
   p=here/name;rel=p.relative_to(root).as_posix()
   if rel!=rel_receipt:out[rel]=sha(p)
 return out
def narrative(root):
 s=importlib.util.spec_from_file_location('narrative_t2',root/'方案/系统维护/当前叙述核验.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def extract(archive,target,allowed):
 with zipfile.ZipFile(archive) as z:
  for i in z.infolist():
   rel=i.filename.replace('\\','/')
   if i.is_dir() or rel not in allowed:continue
   dest=(target/rel).resolve()
   if target.resolve() not in dest.parents:raise ValueError('归档越界')
   dest.parent.mkdir(parents=True,exist_ok=True)
   with z.open(i) as src,dest.open('wb') as dst:shutil.copyfileobj(src,dst,1024*1024)
def targeted(root,output):
 p=subprocess.run([sys.executable,'-B','-X','utf8',str(root/O.relative_to(R)/'定向核验.py'),'--root',str(root),'--output',str(output)],capture_output=True,text=True,encoding='utf-8')
 if p.returncode:raise AssertionError(p.stdout+p.stderr)

try:
 review=read(O/'astra-审查.json');assert review['passed'],'独审未通过'
 assert read(O/'定向验收结果.json')['passed']
 e1=read(R/'方案/系统维护/整理记录/20261108-T1-训练负荷与教学执行/最终恢复结果.json')
 archives=e1['prerequisiteArchives']+[dict(archive=e1['deltaArchive'],sha256=e1['deltaSHA256'])]
 for x in archives:assert sha(Path(x['archive']))==x['sha256']
 m=narrative(R);assert m.check(R)['passed']
 w=R/'方案/系统维护/恢复验证/20261109-T2';w.mkdir(parents=True,exist_ok=True)
 token=uuid.uuid4().hex;t=w/('恢复副本-'+token);t.mkdir()
 initial=inventory(R)
 for x in archives:extract(Path(x['archive']),t,set(initial))
 print('已从N2、S2、E1和T1归档链实际解包；构建T2差异。',flush=True)
 base={rel:sha(t/rel) for rel in initial if (t/rel).is_file()}
 # 先在未授通过状态下恢复全部当前材料，并独立运行本轮核心检查。
 for rel,h in initial.items():
  if base.get(rel)!=h:
   dest=t/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(R/rel,dest)
 assert inventory(t)==initial
 targeted(t,w/('候选检查-'+token+'.json'));assert m.check(t)['passed']
 assert inventory(R)==initial,'恢复期间源文件变化'
 print('候选恢复逐文件和实际运行通过；准备最终状态与归档。',flush=True)
 state=read(R/'学习记录/系统状态.json');a=state['activeMaintenance']
 a.update(overallAccepted=True,status='T2三项准备改进已实修、限定独审与恢复通过；以本批最终回执为准',remainingWork=[],knownOpenPreparationDefects=[])
 state['mode']='准备已实修复核；正式未开课';state['phase']='preparation_ready'
 state['currentTask']['status']='试课暂停E017；T2准备改进已实修复核，正式未开课'
 state['currentTask']['nextAction']='等待用户明确正式开课；按现行第一天完整教学，试课不抵扣。'
 write(R/'学习记录/系统状态.json',state);m.sync(R)
 final=inventory(R);delta=w/('T2正式增量-'+token+'.zip')
 changed=[rel for rel,h in final.items() if base.get(rel)!=h]
 with zipfile.ZipFile(delta,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for rel in changed:z.write(R/rel,rel)
  z.writestr('T2增量清单.json',json.dumps(dict(batch=BATCH,files=changed,sourceManifest=final,prerequisites=archives,receiptCompanion=rel_receipt),ensure_ascii=False))
 extract(delta,t,set(final));assert inventory(t)==final
 targeted(t,w/('最终检查-'+token+'.json'));assert inventory(R)==final
 receipt=dict(batch=BATCH,passed=True,completedAt=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
  acceptedInputDigest=m.input_digest(R),verificationSha256=sha(O/'定向验收结果.json'),
  currentFilesReadBack=len(final),restoreRoot=str(t),deltaArchive=str(delta),deltaSHA256=sha(delta),prerequisiteArchives=archives,
  changedAgainstT1=len(changed),independentReview=str(O/'astra-审查.json'),notLearningEvidence=True,formalStarted=False,crossSystemDelivery='已取消')
 write(RECEIPT,receipt);write(t/rel_receipt,receipt)
 require_source=m.check(R,ready=True);require_restore=narrative(t).check(t,ready=True)
 assert require_source['passed'] and require_restore['passed'],(require_source,require_restore)
 print(json.dumps(dict(passed=True,files=len(final),changed=len(changed),sourceReady=True,restoredReady=True,restoreRoot=str(t)),ensure_ascii=False))
except Exception as exc:
 state=read(R/'学习记录/系统状态.json');state['activeMaintenance']['overallAccepted']=False
 state['activeMaintenance']['status']='T2恢复或验收未通过，待修；不得开课';write(R/'学习记录/系统状态.json',state)
 narrative(R).sync(R);write(RECEIPT,dict(batch=BATCH,passed=False,error=repr(exc),notLearningEvidence=True));raise
