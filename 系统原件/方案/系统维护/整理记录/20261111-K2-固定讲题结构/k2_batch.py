"""K2：把用户2026-11-11 19:16要求的固定讲题结构写入教学规则D1F节（开课简报第四节原文打印）。用法：python3 -I k2_batch.py <系统原件目录>"""
import hashlib, json, shutil, sys
from pathlib import Path
R = Path(sys.argv[1]); BATCH = '20261111-K2-固定讲题结构'; BD = R / '方案/系统维护/整理记录' / BATCH
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
if BD.exists(): raise SystemExit('批次目录已存在')
for rel in ['方案/教学规则.md', '学习记录/系统状态.json', '方案/系统维护/当前版本清单.json']:
    d = BD / '修改前' / rel; d.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(R / rel, d)
p = R / '方案/教学规则.md'; raw = p.read_bytes(); bom = raw.startswith(b'\xef\xbb\xbf'); t = raw.decode('utf-8-sig')
nl = '\r\n'
anchor = '- 模型：手机Claude端每日默认Claude Opus 5.5·High；'
assert t.count(anchor) == 1 and t.count('版本：1.66') == 1
add = ('- 讲题结构（2026-11-11 用户要求，以后所有讲课固定执行；用户原话：逻辑顺序要非常清晰顺畅，否则会被搞晕）：' + nl +
 '  1. 先给出完整题目，说清楚要求什么、最后要交出什么。' + nl +
 '  2. 用一句话写出“思路”，列出一共几步，如“先……→再……→最后……”。' + nl +
 '  3. 按第1步、第2步……一条线推到底。每步小标题直接写这一步做什么，不用“为什么……”当标题；正文先说这一步的理由，再给式子，结论交给下一步。' + nl +
 '  4. 最后一步回到原题，检查结果，并说明为什么这个答案成立。' + nl +
 '  5. 一次只引入一个新概念或新工具，不同时抛出好几个新符号；要举例时先说这个例子用来说明什么。' + nl +
 '  6. 排版用短块、多留白；所有分式都用横线分式，包括指数里的分式；用文字说运算时，旁边同时写出数学式。' + nl +
 '  概念讲解同样按“要解决什么→思路几步→逐步推→回到用途检查”组织。独立作答净题仍只发题面与作答要求，不附思路；本结构用于讲解、接手前示范和提交后的规范讲评。' + nl)
t = t.replace(anchor, add + anchor).replace('版本：1.66', '版本：1.67')
p.write_bytes((b'\xef\xbb\xbf' if bom else b'') + t.encode('utf-8'))
def wjson(p, d):
    raw = p.read_bytes(); n = '\r\n' if b'\r\n' in raw else '\n'
    p.write_bytes((json.dumps(d, ensure_ascii=False, indent=2).replace('\n', n) + n).encode('utf-8'))
sp = R / '学习记录/系统状态.json'; st = json.loads(sp.read_text(encoding='utf-8'))
st['rules'].update(sha256=sha(p), version='1.67', updatedDate='2026-11-11'); wjson(sp, st)
vp = R / '方案/系统维护/当前版本清单.json'; v = json.loads(vp.read_text(encoding='utf-8'))
v['preparationFiles']['方案/教学规则.md'] = sha(p); v['versions']['rules'] = '1.67'
v['previousAcceptedBatch'] = v['currentBatch']; v['currentBatch'] = BATCH
v['auditEvidenceBoundary'] = 'K2仅在教学规则D1F节新增用户固定讲题结构一条并改版本1.67；未改数学、日序、题目、分钟、保护或学习事实；其余准备字节复用K1已验依据'
wjson(vp, v); print('ok')
