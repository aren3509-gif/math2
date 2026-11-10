"""D1F 批次施工：按正式第1天的学习与教学反馈实修系统（只追加/插入说明，不改数学、日序、分钟、题目、学习事实）。
用法：python3 -I d1f_batch.py <系统原件目录> <新图片路径>
"""
import hashlib, json, shutil, sys
from pathlib import Path

ROOT = Path(sys.argv[1]); IMG = Path(sys.argv[2])
BATCH = '20261111-D1F-首日教学反馈实修'
BD = ROOT / '方案/系统维护/整理记录' / BATCH
SRC = '资料/教学备课母本/概念与方法/基本初等函数与求导输入.md'
NEWIMG = '资料/图解/教学准备/正切-转半圈坐标同时变号.png'
CHANGED = ['AGENTS.md', '方案/教学规则.md', SRC, '资料/教学备课母本/逐日实施稿/第01天.md',
           '资料/教学备课母本/分阶段课堂/T3概念分段映射.json', '方案/系统维护/当前版本清单.json',
           '学习记录/系统状态.json', '方案/课堂执行/N1窄屏公式呈现.json']
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

if BD.exists():
    raise SystemExit('批次目录已存在，停止，避免覆盖')
for rel in CHANGED:
    dst = BD / '修改前' / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / rel, dst)

def _nl(t):
    return '\r\n' if '\r\n' in t else '\n'

def edit(rel, old, new, count=1):
    p = ROOT / rel
    raw = p.read_bytes()
    bom = raw.startswith(b'\xef\xbb\xbf')
    t = raw.decode('utf-8-sig')
    nl = _nl(t)
    old, new = old.replace('\n', nl), new.replace('\n', nl)
    if t.count(old) != count:
        raise SystemExit(f'定位失败：{rel} 出现{t.count(old)}次')
    p.write_bytes((b'\xef\xbb\xbf' if bom else b'') + t.replace(old, new).encode('utf-8'))

def append(rel, text):
    p = ROOT / rel
    raw = p.read_bytes()
    bom = raw.startswith(b'\xef\xbb\xbf')
    t = raw.decode('utf-8-sig')
    nl = _nl(t)
    body = text.strip('\n').replace('\n', nl)
    p.write_bytes((b'\xef\xbb\xbf' if bom else b'') + (t.rstrip('\r\n') + nl + nl + body + nl).encode('utf-8'))

def wjson(p, d):
    raw = p.read_bytes()
    nl = '\r\n' if b'\r\n' in raw else '\n'
    p.write_bytes((json.dumps(d, ensure_ascii=False, indent=2).replace('\n', nl) + nl).encode('utf-8'))

# 1 教学规则：手机Claude端执行约定
append('方案/教学规则.md', '''## D1F｜手机Claude端执行约定（2026-11-10—11用户确认，正式第1天反馈）

以下约定来自正式第1天的真实课堂反馈，适用于手机Claude端日常教学；不改数学、日序、题目或分钟。

- 语言：全程简体中文，不夹英文句子。发送配图后续写的正文最容易混入英文，配图前后正文一律先写成中文分段发出，发前自查。
- 排版：手机分块、短句、一次讲一件事；矩阵、列向量、上下标一律用LaTeX公式，矩阵用一个大括号整体括起，列向量竖排，不用代码框，不用上标T表示列；每个展示公式不超过一屏宽，长式拆行，不需横向滑动。
- 配图：用系统现成图，按“前文→图→后文”顺序发送，图出现在说“看图”的位置；系统没有而用户要求时再画，画后实看再发，并收入资料/图解。
- 严谨：每个“所以”前把全部条件写全（例：周期须同时写出函数值相等与平移后仍在定义域）。看不准的手写符号先向用户核实再判。
- 讲法即时调整：讲法、措辞、例子、排版可按用户当场反馈调整，不中断教学去改系统文件。
- 记录与系统更新时机：学习记录、个人档案、卡点表、阶段小结与系统文件修改一律在一天学习全部结束后统一做；记录不能只存原话和照片，须结合三方卡点逐项闭环表分析学习规律与教学问题，再据此修改系统；小改直接做并在收口“今天改了什么”中告知，大改（增删范围、整天挪动、动预留整卷、改30天或总时长）先问用户。
- 必教续讲：T3阶段若映射中continuationRequired为真，提交与反馈后必须实际讲完续讲段，才能进入下一段；遗漏时记教师问题并作为欠账在下次开场补讲。
- 会话：上下文过长需要换会话时提前告诉用户，只在两天之间或两段内容之间换，不在讲题中途换。系统本体存于用户私有仓库，日末推送。
- 模型：手机Claude端每日默认Claude Opus 5.5·High；难证明批改、整卷讲评（第26/29天）、校准日（第3/8/13/17/22/24天）及修改系统规则时，当天开场或当场提醒用户是否切换。''')

# 2 AGENTS：入口提示
append('AGENTS.md', '''## D1F｜手机Claude端补充

手机Claude端不能自称运行Sol：日常默认Claude Opus 5.5·High，按方案/教学规则.md“D1F｜手机Claude端执行约定”执行语言、排版、配图、严谨表述、必教续讲、日末记录分析与系统更新、换会话及模型提醒。系统本体在用户私有GitHub仓库，日末提交推送。''')

# 3 基本函数源稿：反三角开头补“方向相反”；正切半圈图
src_old_lines = (ROOT / SRC).read_bytes().decode('utf-8-sig').split('\n')
edit(SRC, '## 第三段：反求角度为什么要规定唯一范围\n\n例如',
     '## 第三段：反求角度为什么要规定唯一范围\n\n先说清方向：三角函数是“给角，得到一个数”，例如\\(\\sin\\frac\\pi6=\\frac12\\)；反三角函数反过来，“给一个数，问是哪个角”，例如arcsin\\(\\frac12\\)问的是哪个角的正弦等于\\(\\frac12\\)。这就是上一段续讲里说的反函数：从输出找回输入。\n\n例如')
edit(SRC, '因此tan的最小正周期是π。其输出可以取任意实数。\n',
     '因此tan的最小正周期是π。其输出可以取任意实数。\n\n![正切转半圈：横纵坐标同时变号，比值不变](D:/ChatGPT/数二手册/带学系统/' + NEWIMG + ')\n\n图中角x的终点与角x+π的终点关于原点对称，两个坐标都变成相反数，相除后负号抵消；两点也落在同一条过原点的直线上。sin、cos转半圈后变成相反数，要转整圈才重复。\n')
(ROOT / NEWIMG).parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(IMG, ROOT / NEWIMG)

# 4 第01天：考场演练压缩做法
edit('资料/教学备课母本/逐日实施稿/第01天.md',
     '一次真实完成后不重复收费；此前未完成则整段按公共准备条件分支迁移，同一事件只占一次20分钟。',
     '一次真实完成后不重复收费；此前未完成则整段按公共准备条件分支迁移，同一事件只占一次20分钟。\n\n手机端压缩做法（2026-11-10正式第1天，用户反馈“好麻烦”后选择跳过）：补做时不再逐项讲开始停笔、标记、暂放返回、页序拍照五个操作，只请用户在已写过的一页旁写一行“题号｜停在哪｜演练计时”并拍这一页；记时、暂放返回和页码在第一次限时练习中顺带说明。仍只验操作，不验数学，不记成绩。')

# 5 T3映射：源稿哈希
mp = ROOT / '资料/教学备课母本/分阶段课堂/T3概念分段映射.json'
m = json.loads(mp.read_text(encoding='utf-8-sig'))
hits = [e for e in m['events'] if e['source'] == SRC]
for e in hits:
    e['sourceSHA256'] = sha(ROOT / SRC)
wjson(mp, m)
print('T3映射更新事件', [e['eventId'] for e in hits])

# 6 N1窄屏公式：源稿哈希与行号（仅插入说明行，公式本身未改）
import difflib
src_new_lines = (ROOT / SRC).read_bytes().decode('utf-8-sig').split('\n')
linemap = {}
for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, src_old_lines, src_new_lines, autojunk=False).get_opcodes():
    if tag == 'equal':
        for k in range(i2 - i1):
            linemap[i1 + k + 1] = j1 + k + 1
    elif tag != 'insert':
        raise SystemExit('源稿出现非插入改动，停止')
n1p = ROOT / '方案/课堂执行/N1窄屏公式呈现.json'
n1 = json.loads(n1p.read_text(encoding='utf-8'))
moved = 0
for inst in n1['instances']:
    if inst['sourcePath'] == SRC:
        inst['sourceSHA256'] = sha(ROOT / SRC)
        new = [linemap[x] for x in inst['currentMatchLines']]
        moved += new != inst['currentMatchLines']
        inst['currentMatchLines'] = new
        variant = next(v for v in n1['uniqueVariants'] if v['id'] == inst['variantId'])
        if variant['originalLatex'] not in (ROOT / SRC).read_text(encoding='utf-8-sig'):
            raise SystemExit('公式原式丢失')
wjson(n1p, n1)
print('N1实例行号更新', moved)

# 7 系统状态：规则哈希；当前版本清单：改动文件哈希、新图、批次
sp = ROOT / '学习记录/系统状态.json'
st = json.loads(sp.read_text(encoding='utf-8'))
st['rules']['sha256'] = sha(ROOT / '方案/教学规则.md')
st['rules']['updatedDate'] = '2026-11-11'
wjson(sp, st)
vp = ROOT / '方案/系统维护/当前版本清单.json'
v = json.loads(vp.read_text(encoding='utf-8'))
for rel in ['AGENTS.md', '方案/教学规则.md', SRC, '资料/教学备课母本/逐日实施稿/第01天.md',
            '资料/教学备课母本/分阶段课堂/T3概念分段映射.json', '方案/课堂执行/N1窄屏公式呈现.json']:
    if rel not in v['preparationFiles']:
        raise SystemExit('不在当前版本清单：' + rel)
    v['preparationFiles'][rel] = sha(ROOT / rel)
v['preparationFiles'][NEWIMG] = sha(ROOT / NEWIMG)
v['previousAcceptedBatch'] = v['currentBatch']
v['currentBatch'] = BATCH
v['auditEvidenceBoundary'] = 'D1F仅按正式第1天学习与教学反馈补手机端执行约定、反三角开头方向说明、正切半圈配图与考场演练压缩做法；未改数学结论、日序、题目、分钟或学习事实；其余准备字节复用MP1已验依据'
wjson(vp, v)
print('完成施工；批次目录', BD)
