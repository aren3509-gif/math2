"""只读核验：GitHub 仓库里的系统原件，除允许随学习变化的文件外，与迁移原件逐字节一致。
用法（在仓库根目录）：python3 -I 工具/仓库续接核验.py
随后还须运行：python3 -B 接收核验.py --resume --out 续接运行回执.json 与 python3 -B phone_runtime.py ready
"""
import hashlib
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE / '系统原件'
# 允许随真实学习变化的文件：学习记录目录全部，以及 ready --sync 维护的首日接续投影
ALLOWED_CHANGED_PREFIX = ('学习记录/',)
ALLOWED_CHANGED_FILES = {
    '方案/课堂执行/课前证据复用与正式首日接续.json',
    '方案/课堂执行/课前证据复用与正式首日接续.md',
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def allowed(rel):
    return rel.startswith(ALLOWED_CHANGED_PREFIX) or rel in ALLOWED_CHANGED_FILES


manifest = json.loads((BASE / '原件清单.json').read_text(encoding='utf-8'))
# 经维护批次正式改动的准备文件：当前版本清单登记的字节为准；维护记录目录只追加
version = json.loads((ROOT / '方案/系统维护/当前版本清单.json').read_text(encoding='utf-8'))
prep = version['preparationFiles']
RECORD_PREFIX = '方案/系统维护/整理记录/'


def sanctioned(rel, path):
    # 当前版本清单不能登记自身字节；其批次与回执由 phone_runtime.py ready 核验
    if rel == '方案/系统维护/当前版本清单.json':
        return True
    return rel in prep and sha(path) == prep[rel]


missing, unexpected_changed, changed, maintained = [], [], [], []
for rel, entry in manifest['files'].items():
    path = ROOT / rel
    if not path.is_file():
        missing.append(rel)
    elif sha(path) != entry['sha256']:
        if allowed(rel):
            changed.append(rel)
        elif sanctioned(rel, path):
            maintained.append(rel)
        else:
            unexpected_changed.append(rel)
extra = sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*')
               if p.is_file() and p.relative_to(ROOT).as_posix() not in manifest['files'])
unexpected_extra = [rel for rel in extra if not (allowed(rel) or rel.startswith(RECORD_PREFIX)
                                                 or sanctioned(rel, ROOT / rel))]
# 当前版本清单登记的每个准备文件必须与登记字节一致
prep_mismatch = [rel for rel, h in prep.items() if not (ROOT / rel).is_file() or sha(ROOT / rel) != h]
passed = not (missing or unexpected_changed or unexpected_extra or prep_mismatch)
print(json.dumps(dict(passed=passed, manifestFiles=len(manifest['files']), currentBatch=version['currentBatch'],
                      missing=missing, unexpectedChanged=unexpected_changed,
                      unexpectedExtra=unexpected_extra, preparationMismatch=prep_mismatch,
                      maintenanceChanged=maintained,
                      learningChanged=changed, learningExtra=[r for r in extra if allowed(r)]),
                 ensure_ascii=False, indent=1))
sys.exit(0 if passed else 1)
