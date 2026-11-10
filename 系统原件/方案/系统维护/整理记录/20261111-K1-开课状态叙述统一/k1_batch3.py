"""K1 第三部分（用户：“你要改就都改了吧”）：备课母本、覆盖与容量、教学内容记录、入口说明、核验工具固定文字中的现在时“未开课”旧叙述。
不改学习记录既有文字（只在文末追加注记），不改会话交接、整理记录、核验记录等历史；程序里“未开课则拒绝”的保护报错保留。
用法：python3 -I k1_batch3.py <系统原件目录>"""
import hashlib, json, re, shutil, sys
from pathlib import Path
ROOT = Path(sys.argv[1]); BD = ROOT / '方案/系统维护/整理记录/20261111-K1-开课状态叙述统一'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
K = '正式已于2026-11-10开课'
PAIRS = [
 ('"未知：正式未开课，所有项均为执行机会，不是已发生证据"', '"未知：所有项均为执行机会，不是已发生证据；真实证据只记学习记录"'),
 ('正式未开课，本页没有学生作答事实。', '本页是教师准备，没有学生作答事实；真实作答只记学习记录。'),
 ('正式未开课，不把这句话记成已教学或已掌握。', '不把这句话记成已教学或已掌握。'),
 ('正式未开课；本稿是教师准备，不能整篇发学生。', K + '；本稿是教师准备，不能整篇发学生。'),
 ('2026-11-06最新口径：正式未开课，正式30自然日尚未启动，起止日期不设置；此前全部讲解、作答和评课保留课前试教身份。',
  '2026-11-06口径：此前全部讲解、作答和评课保留课前试教身份；用户已于2026-11-10明确正式开课，30自然日至2026-12-09。'),
 ('正式仍日0、日期空、E017试课史保留；当前是否接受只读activeMaintenance同批实际回执。',
  K + '，当前日次与停点读系统状态currentTask；E017等试课史保留且不抵扣；当前是否接受只读activeMaintenance同批实际回执。'),
 ('正式未开课，本文没有学习完成事实。', '本文是教师准备，没有学习完成事实；真实完成只记学习记录。'),
 ('正式未开课，试课不抵扣正式内容；831同步已取消。', K + '，试课不抵扣正式内容；831同步已取消。'),
 ('正式未开课；用户已撤销此前开课身份。正式30自然日尚未启动，起止日期为空；本轮升级及审计完成后等用户明确说“正式开课”。',
  '用户2026-11-06撤销此前开课身份后，于2026-11-10明确正式开课；正式30自然日为2026-11-10至2026-12-09，当前日次与停点读系统状态。'),
 ('正式未开课，“已备”不等于学生已学会；', '“已备”不等于学生已学会；'),
 ('正式未开课，日期未设置。', K + '，30自然日至2026-12-09。'),
 ('正式未开课，用时、独立与保持效果未实测。', '用时、独立与保持效果以正式课真实记录为准，本稿不预填。'),
 ('正式未开课，分钟、独立与保持效果未实测。', '分钟、独立与保持效果以正式课真实记录为准，本稿不预填。'),
 ('正式未开课，用时与学习效果均未实测。', '用时与学习效果以正式课真实记录为准，本稿不预填。'),
 ('正式未开课，时间未实测。', '时间以正式课真实记录为准，本稿不预填。'),
 ('正式未开课，完成用时与学习效果未实测。', '完成用时与学习效果以正式课真实记录为准，本稿不预填。'),
 ('正式未开课，时间与学习效果均未实测。', '时间与学习效果以正式课真实记录为准，本稿不预填。'),
 ('主控统一接入；正式未开课；数学与图在所列范围核验，教学效果和容量未实测', '主控统一接入；数学与图在所列范围核验，教学效果和容量以正式课真实记录为准'),
 ('短桥、受助接手与整题独立完成分别记录，正式未开课。', '短桥、受助接手与整题独立完成分别记录。'),
 ('试课暂停，正式未开课；E011复合接手已正确，下次恢复从有界性开始。', '（试课期记录）当时试课暂停、正式未开课；E011复合接手已正确。正式课已于2026-11-10开始，当前停点读系统状态。'),
 ('实改与审计进行中，正式未开课。', '实改与审计进行中，当时正式未开课。'),
 ('正式开课仍等用户明确说，不发送831。', '当时正式开课仍等用户明确说；不发送831。'),
 ('按本轮审计维护；正式未开课，保留全部课前事实', '按本轮审计维护；' + K + '，保留全部课前事实'),
 ('全量真题覆盖规划正式未开课。', '全量真题覆盖规划' + K + '。'),
 ('正式未开课，起止日期为空，试课暂停E017；831取消，不发送。准备完成后仍等待用户明确正式开课。', K + '，30自然日至2026-12-09，试课停于E017；831取消，不发送。'),
 ('正式未开课，日期空，试课暂停E017；', K + '，当前日次与停点读系统状态currentTask；试课停于E017；'),
 ('教师执行映射；全部待正式执行，不是新的学习事实或通过证据', '教师执行映射；正式首日已于2026-11-10执行，本文件不是新的学习事实或通过证据'),
 ("'用户明确正式开课才设日历；正式状态与试课停点读取学习记录/系统状态.json，不由准备接受自动启动。'",
  "'用户于2026-11-10明确正式开课并设日历；正式状态与停点读取学习记录/系统状态.json，准备接受不改变开课状态。'"),
 ('用户明确正式开课才设日历；正式状态与试课停点读取学习记录/系统状态.json，不由准备接受自动启动。',
  '用户于2026-11-10明确正式开课并设日历；正式状态与停点读取学习记录/系统状态.json，准备接受不改变开课状态。'),
 ("'。正式未开课，不把这句话记成已教学或已掌握。'", "'。不把这句话记成已教学或已掌握。'"),
]
P = re.compile(r"正式未开课|正式仍日0|正式开课仍等|开课等用户明确口令|等待用户明确口令|日期为空|日期空|正式30自然日尚未启动|待正式执行|才设日历")
EXCL = ('学习记录/', '方案/会话交接/', '方案/系统维护/整理记录/', '方案/系统维护/三方问题闭环.json', '方案/准备验收/', '方案/系统维护/当前版本清单.json')
cands = []
for p in ROOT.rglob('*'):
    rel = p.relative_to(ROOT).as_posix()
    if not p.is_file() or rel.startswith(EXCL) or '修改前' in rel or p.suffix not in ('.md', '.json', '.txt', '.py'):
        continue
    t = p.read_bytes().decode('utf-8-sig', 'replace')
    if P.search(t):
        cands.append(rel)
changed = {}
for rel in sorted(cands):
    p = ROOT / rel; raw = p.read_bytes(); bom = raw.startswith(b'\xef\xbb\xbf'); t = raw.decode('utf-8-sig'); t0 = t
    for old, new in PAIRS:
        t = t.replace(old, new)
    # 程序报错里的“正式未开课”是保护拦截，保留
    if t != t0:
        dst = BD / '修改前' / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(p, dst)
        p.write_bytes((b'\xef\xbb\xbf' if bom else b'') + t.encode('utf-8')); changed[rel] = sum(t0.count(o) for o, _ in PAIRS)
# 学习记录：既有文字不动，只在文末追加注记
NOTE = '\n\n（2026-11-11注：文首“2026-11-06最新口径：正式未开课……”是当时口径，已被用户2026-11-10明确正式开课取代；30自然日至2026-12-09，当前状态读系统状态。）\n'
for rel in ['学习记录/教学问题与改进记录.md', '学习记录/阶段学习小结.md', '学习记录/个人学习档案.md']:
    p = ROOT / rel; dst = BD / '修改前' / rel
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(p, dst)
    raw = p.read_bytes(); t = raw.decode('utf-8-sig')
    if '2026-11-11注：文首' not in t:
        p.write_bytes(raw.rstrip(b'\r\n') + NOTE.encode('utf-8'))
def wjson(p, d):
    raw = p.read_bytes(); nl = '\r\n' if b'\r\n' in raw else '\n'
    p.write_bytes((json.dumps(d, ensure_ascii=False, indent=2).replace('\n', nl) + nl).encode('utf-8'))
sp = ROOT / '学习记录/系统状态.json'; st = json.loads(sp.read_text(encoding='utf-8'))
st['latestUserRequirement'] = st['latestUserRequirement'].replace('正式开课等待用户明确口令。', '正式已于2026-11-10开课。')
st['planLocation']['approval'] = st['planLocation']['approval'].replace('正式未开课', '正式已于2026-11-10开课')
u = st['currentTask']['latestUserSteering']
u['userRequirement'] = u['userRequirement'].replace('正式开课等用户明确口令，', '（当时正式开课仍等口令，现已于2026-11-10开课）')
wjson(sp, st)
vp = ROOT / '方案/系统维护/当前版本清单.json'; v = json.loads(vp.read_text(encoding='utf-8'))
ALLOWED = {'方案/课堂执行/课前证据复用与正式首日接续.json', '方案/课堂执行/课前证据复用与正式首日接续.md'}
for rel in changed:
    if rel not in ALLOWED:
        v['preparationFiles'][rel] = sha(ROOT / rel)
wjson(vp, v)
# N1窄屏公式映射：被改源稿的哈希同步（只替换行内文字，不增删行，行号不变）
n1p = ROOT / '方案/课堂执行/N1窄屏公式呈现.json'; n1 = json.loads(n1p.read_text(encoding='utf-8')); hit = 0
for inst in n1['instances']:
    if inst['sourcePath'] in changed:
        inst['sourceSHA256'] = sha(ROOT / inst['sourcePath']); hit += 1
if hit:
    wjson(n1p, n1); v['preparationFiles']['方案/课堂执行/N1窄屏公式呈现.json'] = sha(n1p); wjson(vp, v)
print(json.dumps({'files': len(changed), 'n1Instances': hit, 'list': changed}, ensure_ascii=False))
