"""生成自包含完整包；从空根实际解包、逐文件读回并运行本轮检查。"""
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
   if rel not in (rel_receipt,'EV5完整清单.json'):out[rel]=sha(p)
 return out
def narrative(root):
 s=importlib.util.spec_from_file_location('narrative_t4',root/'方案/系统维护/当前叙述核验.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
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
 m=narrative(R);assert m.check(R)['passed']
 w=R/'方案/系统维护/恢复验证/20261109-EV5';w.mkdir(parents=True,exist_ok=True)
 token=uuid.uuid4().hex;t=w/('恢复副本-'+token);t.mkdir()
 initial=inventory(R)
 # 未接受阶段先在独立副本核当前全部内容；此处不冒称从归档恢复。
 for rel,h in initial.items():
  dest=t/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(R/rel,dest)
 assert inventory(t)==initial
 print('独立候选副本全部字节读回一致，开始运行本批检查。',flush=True)
 targeted(t,w/('候选检查-'+token+'.json'));assert m.check(t)['passed']
 assert inventory(R)==initial,'恢复期间源文件变化'
 print('候选内容与运行通过；准备内置回执和自包含完整包。',flush=True)
 state=read(R/'学习记录/系统状态.json');a=state['activeMaintenance']
 a.update(overallAccepted=True,status='EV5本批全范围内容及执行审查、实际恢复通过；以本批最终回执为准',remainingWork=[],knownOpenPreparationDefects=[])
 state['mode']='准备已实修复核；正式未开课';state['phase']='preparation_ready'
 state['currentTask']['status']='试课暂停E017；EV5适配与可靠交付已实修复核，正式未开课'
 state['currentTask']['nextAction']='等待用户明确正式开课；按现行第一天完整教学，试课不抵扣。'
 write(R/'学习记录/系统状态.json',state);m.sync(R)
 final=inventory(R);delta=w/('EV5自包含完整系统-'+token+'.zip')
 for rel,h in final.items():
  if initial.get(rel)!=h:shutil.copyfile(R/rel,t/rel)
 assert inventory(t)==final
 targeted(t,w/('最终候选检查-'+token+'.json'));assert inventory(R)==final
 receipt=dict(batch=BATCH,passed=True,completedAt=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
  acceptedInputDigest=m.input_digest(R),verificationSha256=sha(O/'定向验收结果.json'),
  currentFilesReadBack=len(final),restoreRoot=str(t),deltaArchive=str(delta),deltaSHA256=None,prerequisiteArchives=[],
  selfContained=True,archiveHashResolvedAfterExtraction=False,
  portability='本包内含全部原文件、清单、接受凭据及单包恢复读回工具；不依赖旧归档。内置回执不循环嵌入本包哈希，实际解包后由工具补入。仍非异地备份事实。',
  independentReview=str(O/'astra-审查.json'),notLearningEvidence=True,formalStarted=False,crossSystemDelivery='已取消')
 write(t/rel_receipt,receipt);assert narrative(t).check(t,ready=True)['passed']
 with zipfile.ZipFile(delta,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for rel in final:z.write(R/rel,rel)
  z.writestr(rel_receipt,json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
  z.writestr('EV5完整清单.json',json.dumps(dict(batch=BATCH,sourceManifest=final,selfContained=True,prerequisites=[]),ensure_ascii=False))
 print('自包含完整包已生成，开始从空目录实际解包。',flush=True)
 restored=w/('单包恢复副本-'+token);restored.mkdir()
 extract(delta,restored,set(final)|{rel_receipt,'EV5完整清单.json'});assert inventory(restored)==final
 helper=restored/O.relative_to(R)/'单包恢复读回.py'
 proc=subprocess.run([sys.executable,'-B','-X','utf8',str(helper),'--archive',str(delta)],capture_output=True,text=True,encoding='utf-8')
 assert proc.returncode==0,proc.stdout+proc.stderr
 targeted(restored,w/('单包最终检查-'+token+'.json'));assert inventory(R)==final
 receipt=read(restored/rel_receipt);write(RECEIPT,receipt)
 require_source=m.check(R,ready=True);require_restore=narrative(restored).check(restored,ready=True)
 assert require_source['passed'] and require_restore['passed'],(require_source,require_restore)
 print(json.dumps(dict(passed=True,files=len(final),selfContained=True,sourceReady=True,restoredReady=True,restoreRoot=str(restored)),ensure_ascii=False))
except Exception as exc:
 state=read(R/'学习记录/系统状态.json');state['activeMaintenance']['overallAccepted']=False
 state['activeMaintenance']['status']='EV5恢复或验收未通过，待修；不得开课'
 state['activeMaintenance']['remainingWork']=['查明并修复本批恢复验收失败，再执行当前全范围核验及从空目录完整恢复；不得据临时接受启动教学']
 open_items=state['activeMaintenance'].setdefault('knownOpenPreparationDefects',[])
 open_items[:]=[item for item in open_items if item.get('id')!='EV5-RESTORE']
 open_items.append(dict(id='EV5-RESTORE',status='confirmed_unfixed',summary='本批实际恢复或验收失败，尚未接受',error=repr(exc)))
 state['currentTask']['status']='本批恢复验收待修；试课仍暂停E017，不得正式开课'
 state['currentTask']['nextAction']='先查本批最终恢复结果，修复失败并重跑全范围核验和完整恢复；保留原答、帮助和lastEvidence'
 if state.get('lastCompletedMaintenance',{}).get('batch')==BATCH:
  state['lastCompletedMaintenance']=state['previousMaintenanceBeforeEV5']
 state['phase']='preparation_revision';state['mode']='EV5恢复验收待修；正式未开课';write(R/'学习记录/系统状态.json',state)
 narrative(R).sync(R);write(RECEIPT,dict(batch=BATCH,passed=False,error=repr(exc),notLearningEvidence=True));raise
