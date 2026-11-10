"""K1 补修（依独立复核未通过项）：R004末句、课堂启动首句、规划两处、DOT一处、首日接续一处。用法：python3 -I k1_batch2.py <系统原件目录>"""
import hashlib, json, shutil, sys
from pathlib import Path
ROOT = Path(sys.argv[1]); BD = ROOT / '方案/系统维护/整理记录/20261111-K1-开课状态叙述统一'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
EDITS = {
 '方案/教学规则.md': [('本轮升级及审计完成后，只有用户明确说“正式开课”才设置当日为第1自然日；不能据旧“开始第一天”、维护完成或跨会话接收自行开课，不重复确认已明确的预算与目标。',
   '开课由该口令启动，不能据旧“开始第一天”、维护完成或跨会话接收重开或另设第1天，不重复确认已明确的预算与目标。')],
 '方案/课堂执行/课堂启动与提交约定.md': [('本轮升级审计完成后，只有用户明确说“正式开课”，才将当天亚洲上海日期设为第1自然日；用户只是讨论、审阅、检查准备时不启动。说明准备就绪不等于已经开课。',
   '用户于2026-11-10明确说“正式开课”，当天（亚洲上海日期）为第1自然日；之后讨论、审阅、检查准备或换会话都不重开或另设第1天。')],
 '方案/30天带学规划.md': [('日程是待正式口令启动的30天安排，不是学习完成事实。', '日程是2026-11-10已启动的30天安排，不是学习完成事实。'),
   ('本轮完成后由用户明确说正式开课才设置第1自然日，不因文件保存而自动开始。', '第1自然日已由用户2026-11-10明确正式开课设定，文件保存或维护不改变日次。')],
 '方案/课堂执行/DOT云端运行与维护约定.md': [('报告真实版本、未认可/未开课状态及下一任务', '报告真实版本、认可与开课状态（正式已于2026-11-10开课）及下一任务')],
 '方案/课堂执行/课前证据复用与正式首日接续.md': [('只有用户明确“正式开课”才启动正式第1自然日。', '用户已于2026-11-10明确“正式开课”，启动正式第1自然日。')],
}
for rel, pairs in EDITS.items():
    dst = BD / '修改前' / rel
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ROOT / rel, dst)
    p = ROOT / rel; raw = p.read_bytes(); bom = raw.startswith(b'\xef\xbb\xbf'); t = raw.decode('utf-8-sig')
    for old, new in pairs:
        if t.count(old) != 1: raise SystemExit(f'定位失败：{rel}')
        t = t.replace(old, new)
    p.write_bytes((b'\xef\xbb\xbf' if bom else b'') + t.encode('utf-8'))
def wjson(p, d):
    raw = p.read_bytes(); nl = '\r\n' if b'\r\n' in raw else '\n'
    p.write_bytes((json.dumps(d, ensure_ascii=False, indent=2).replace('\n', nl) + nl).encode('utf-8'))
vp = ROOT / '方案/系统维护/当前版本清单.json'; v = json.loads(vp.read_text(encoding='utf-8'))
for rel in EDITS:
    if rel != '方案/课堂执行/课前证据复用与正式首日接续.md':
        v['preparationFiles'][rel] = sha(ROOT / rel)
wjson(vp, v)
sp = ROOT / '学习记录/系统状态.json'; st = json.loads(sp.read_text(encoding='utf-8'))
st['rules']['sha256'] = sha(ROOT / '方案/教学规则.md'); wjson(sp, st)
print('ok')
