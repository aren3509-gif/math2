"""建“方法联动图”：每个题型、真题范围、方法条目在系统里出现的全部文件（只读）。"""
import json, re, sys
from pathlib import Path
from collections import defaultdict
SYS = Path('/tmp/m2/系统原件'); ROOT = SYS.parent
SKIP = ('方案/系统维护/整理记录/', '资料/教学备课母本/来源副本/', '学习记录/', '课堂题面/', '资料/真题', '资料/答案解析')
files = [p for p in SYS.rglob('*') if p.is_file() and p.suffix in ('.md', '.json')
         and not p.relative_to(SYS).as_posix().startswith(SKIP)]
texts = {p.relative_to(SYS).as_posix(): p.read_text(encoding='utf-8-sig', errors='replace') for p in files}
idx = json.loads((SYS / '资料/教学备课母本/同型训练索引.json').read_text(encoding='utf-8-sig'))
mcodes = re.findall(r'^## (M-[A-Z0-9-]+)', (SYS / '资料/教学备课母本/概念与方法/方法选择与边界.md').read_text(encoding='utf-8-sig'), re.M)
out = {'types': {}, 'methods': {}, 'fileSizes': {k: len(v) for k, v in texts.items()}}
for g in idx['groups']:
    keys = {g['typeId']} | {m['rangeId'] for m in g['members']} | {m['rangeId'].rsplit('-', 1)[0] for m in g['members']}
    hits = defaultdict(list)
    for rel, t in texts.items():
        for k in keys:
            if k in t:
                hits[rel].append(k)
    out['types'][g['typeId']] = dict(name=g['name'], family=g['family'],
        members=[(m['rangeId'], m['plannedDay'], m['protected']) for m in g['members']],
        files={r: sorted(set(v)) for r, v in sorted(hits.items())})
for c in mcodes:
    out['methods'][c] = sorted(r for r, t in texts.items() if c in t)
Path('/tmp/方法审查/联动/联动图.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
allf = defaultdict(int)
for t in out['types'].values():
    for r in t['files']: allf[r] += 1
print('扫描文件', len(texts), '题型', len(out['types']), '方法条目', len(mcodes))
print('被题型引用的文件数', len(allf))
for r, n in sorted(allf.items(), key=lambda x: -x[1])[:25]: print(n, r)
