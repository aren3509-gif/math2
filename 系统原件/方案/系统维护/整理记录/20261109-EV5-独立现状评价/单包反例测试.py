"""真实临时目录的拒绝恢复反例；不向真实状态或回执写入。"""
from pathlib import Path
import hashlib,importlib.util,json,tempfile,zipfile
O=Path(__file__).resolve().parent;R=O.parents[3]
s=importlib.util.spec_from_file_location('portable_negative',O/'单包恢复读回.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
watched=[R/'学习记录/系统状态.json',O/'最终恢复结果.json']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
before={str(p):sha(p) for p in watched};cases=[]
for mode in ('changed_byte','extra_file','missing_file','failed_receipt','wrong_batch','manifest_tampered','ready_rejected','ready_changes_after_write'):
 with tempfile.TemporaryDirectory(prefix='EV5恢复反例-',dir=O) as tmp:
  parent=Path(tmp);root=parent/'根';root.mkdir();(root/'snapshot.txt').write_text('frozen',encoding='utf-8')
  expected={'snapshot.txt':sha(root/'snapshot.txt')}
  if mode in ('ready_rejected','ready_changes_after_write'):
   checker=root/'方案/系统维护/当前叙述核验.py';checker.parent.mkdir(parents=True)
   code="def check(root,ready=False): return {'passed':False,'errors':['TEST_ONLY-ready-rejected']}\n"
   if mode=='ready_changes_after_write':
    code="calls=0\ndef check(root,ready=False):\n global calls\n calls+=1\n return {'passed':calls==1,'errors':['TEST_ONLY-ready-changed']}\n"
   checker.write_text(code,encoding='utf-8')
   expected[checker.relative_to(root).as_posix()]=sha(checker)
  receipt={'batch':O.name,'passed':mode!='failed_receipt','selfContained':True}
  if mode=='wrong_batch':receipt['batch']='旧批次'
  rp=root/m.REL;rp.parent.mkdir(parents=True);rp.write_text(json.dumps(receipt),encoding='utf-8')
  receipt_before=rp.read_bytes()
  archive=parent/'包.zip'
  manifest_text=json.dumps({'batch':O.name,'selfContained':True,'prerequisites':[],'sourceManifest':expected})
  (root/'EV5完整清单.json').write_text(manifest_text,encoding='utf-8')
  with zipfile.ZipFile(archive,'w') as z:
   z.writestr('EV5完整清单.json',manifest_text)
   for rel in expected:z.write(root/rel,rel)
   z.write(rp,m.REL)
  if mode=='changed_byte':(root/'snapshot.txt').write_text('changed',encoding='utf-8')
  elif mode=='extra_file':(root/'extra.txt').write_text('new',encoding='utf-8')
  elif mode=='missing_file':(root/'snapshot.txt').unlink()
  elif mode=='manifest_tampered':(root/'EV5完整清单.json').write_text('changed',encoding='utf-8')
  m.R=root
  try:m.restore_receipt(archive)
  except ValueError:pass
  else:raise AssertionError('应拒绝的单包恢复被接受：'+mode)
  assert rp.read_bytes()==receipt_before,'失败恢复改写了内置回执'
  cases.append(mode)
assert before=={str(p):sha(p) for p in watched},'改写了真实状态或回执'
print(json.dumps({'passed':True,'cases':cases,'realStateAndReceiptUnchanged':True,'temporaryDirectoriesRemoved':True},ensure_ascii=False))
