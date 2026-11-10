"""只读当前版本边界，不修改学习事实，不自动回退旧版本。"""
from pathlib import Path
import hashlib,json,importlib.util
ROOT=Path(__file__).resolve().parents[2]
def check(root=ROOT):
 root=Path(root);read=lambda p:json.loads((root/p).read_text(encoding='utf-8-sig'));errors=[]
 m=read('方案/系统维护/当前版本清单.json');s=read('学习记录/系统状态.json')
 if m['currentBatch']!=s['activeMaintenance']['batch']:errors.append('版本清单不是当前维护批次')
 spec=importlib.util.spec_from_file_location('version_current_facts',root/'方案/系统维护/当前叙述核验.py');facts=importlib.util.module_from_spec(spec);spec.loader.exec_module(facts)
 if m['versions']!=facts.actual_versions(root):errors.append('规则/规划/每日/工具版本不符')
 for rel,expected in m['preparationFiles'].items():
  p=(root/rel).resolve()
  if not p.is_relative_to(root.resolve()) or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=expected:errors.append('当前准备字节不符：'+rel)
 for rel,expected in m.get('reusedEvidenceFiles',{}).items():
  p=(root/rel).resolve()
  if rel in m['preparationFiles']:errors.append('历史复用证据与当前执行准备未分离：'+rel)
  if not p.is_relative_to(root.resolve()) or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=expected:errors.append('复用历史证据字节不符：'+rel)
 if m.get('noAutomaticHistoricalFallback') is not True:errors.append('历史版本边界未锁定')
 return dict(passed=not errors,errors=errors,batch=m['currentBatch'],boundPreparationFiles=len(m['preparationFiles']),scope='当前版本隔离，不授正式开课或学习通过')
if __name__=='__main__':
 import sys
 if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
 r=check();print(json.dumps(r,ensure_ascii=False));raise SystemExit(0 if r['passed'] else 1)
