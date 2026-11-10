"""单包解压到干净目录后，核全部原字节并补入该包的实际位置与哈希。

只写本批恢复回执，不写原答、学习状态或正式授权。无需任何旧归档。
"""
from pathlib import Path
import argparse,hashlib,importlib.util,json,os,zipfile
O=Path(__file__).resolve().parent;R=O.parents[3]
REL=(O/'最终恢复结果.json').relative_to(R).as_posix()
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def restore_receipt(archive):
 archive=Path(archive).resolve()
 with zipfile.ZipFile(archive) as z:
  manifest_bytes=z.read('T4完整清单.json')
  manifest=json.loads(manifest_bytes.decode('utf-8'))
 transport=R/'T4完整清单.json'
 if not transport.is_file() or transport.read_bytes()!=manifest_bytes:
  raise ValueError('解压根的完整清单缺失或与包内字节不一致')
 expected=manifest['sourceManifest'];actual={}
 for here,dirs,files in os.walk(R):
  here=Path(here);dirs[:]=[d for d in dirs if d!='__pycache__' and here/d!=R/'方案/系统维护/恢复验证']
  for name in files:
   p=here/name;rel=p.relative_to(R).as_posix()
   if rel not in (REL,'T4完整清单.json'):actual[rel]=sha(p)
 if actual!=expected:raise ValueError('解压目录的全部字节与本包不一致；停止，不覆盖任何学习状态')
 receipt=json.loads((R/REL).read_text(encoding='utf-8-sig'))
 if receipt.get('batch')!=O.name or not receipt.get('passed') or not receipt.get('selfContained'):
  raise ValueError('不是本批完整包的内置通过回执')
 s=importlib.util.spec_from_file_location('portable_narrative',R/'方案/系统维护/当前叙述核验.py')
 m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
 preflight=m.check(R,ready=True)
 if not preflight['passed']:raise ValueError('解压后的当前准备未通过：'+str(preflight))
 receipt.update(deltaArchive=str(archive),deltaSHA256=sha(archive),restoreRoot=str(R),
                independentReview=str(O/'astra-审查.json'),archiveHashResolvedAfterExtraction=True)
 before_receipt=(R/REL).read_bytes()
 (R/REL).write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 try:
  result=m.check(R,ready=True)
  if not result['passed']:raise ValueError(str(result))
 except BaseException:
  (R/REL).write_bytes(before_receipt)
  raise
 return {'passed':True,'filesReadBack':len(actual),'selfContained':True,'oldArchivesRequired':False,'ready':True}
if __name__=='__main__':
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--archive',required=True)
 a=ap.parse_args();print(json.dumps(restore_receipt(a.archive),ensure_ascii=False))
