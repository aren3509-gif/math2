"""数学二开课简报：新会话接手时一次读完的精简入口。只读，仅标准库。

用法（仓库根目录）：
  python3 -B 开课简报.py                      输出简报（每次从真实数据现场生成，不会过期）
  python3 -B 开课简报.py --记录已读 "读了哪些"  规则文件改动后，会话已读过改动部分，更新基准

协作同步.py start 成功后会自动打印本简报，新会话不必另记命令。
简报不替代原规则：规则文件相对基准有改动时，简报列出改动的文件及只看改动的命令；
题面、讲稿、核答仍从系统入口现取，简报不是放行。结构与 831 开课简报一致。
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
SYS = ROOT / '系统原件'
BASELINE = ROOT / '开课简报基准.json'
RULE_FILES = [
    'AGENTS.md', 'CLAUDE.md', '协作入口.md', '开课简报.py',
    '系统原件/AGENTS.md', '系统原件/方案/教学规则.md',
    '系统原件/方案/30天带学规划.md', '系统原件/方案/每日教学安排.md',
    '系统原件/方案/课堂执行/正式教学新会话交接.md',
    '系统原件/方案/课堂执行/课堂发送前核对.md',
    '系统原件/方案/课堂执行/教学执行与接续检查.md',
    '系统原件/方案/课堂执行/已认可讲解与课堂组织基准.md',
    '系统原件/方案/课堂执行/复验调度与欠账处置.md',
    '系统原件/方案/课堂执行/实施与个人档案口径.md',
]

DIGEST = """\
1. 授权：已正式开课（2026-11-10 为第1天），以系统状态和执行账本为准，禁止重开第1天。用户说的日号与系统不一致，先告诉用户再教。授课权在另一端就停下问用户。
2. 顺序：开场5分钟说今天在30天里的位置、上次真实停点、今天顺序和欠账，不长测；然后严格按第五节 order 逐项推进。必要前置没通过，先补最早断点，暂停真正依赖它的后继。时间不够就停在完整任务处，不线性压缩；跳过、挪动、增删范围、整天移动先问用户。
3. 取材：每项开讲前用第五节给的入口现取题面、正文、核答和图，完整读该段教师材料原文；不凭记忆复述题目、答案或图。入口报错就停下诊断，不靠记忆发材料。
4. 教法：一轮只给一个完整小目标，够用户接手才交回；不灌整章，也不每笔碎问。概念课分段讲，每段提交后反馈；映射里 continuationRequired 为真的续讲段必须讲完才进下一段，漏了记教师问题并在下次开场补讲。
5. 保护：独立题、复验提交前只发净题和作答要求，不给类型、方法、核答点、提示图；提交后给完整规范答卷、同类框架、小结。正确异解按原题条件逐步评，不按参考路线强改；拿不准先核等价再判。
6. 证据：受助、撤提示、保持、迁移、限时分开认定；没发生的留未知。读过、讲过、检查过都不代替学习效果。教师表达造成的困惑不记学生错。
7. 发送前：每轮按第四节《课堂发送前核对》12条自查（定位、顺序、任务价值、就地接通、三者对齐、交接、图、真实性、恢复、应试落脚、独立、演练）。
8. 日结：当天最后一项核答完、或计划分钟用完停在完整目标处、或用户说“先到这”，不等用户开口，自动：结合三方卡点逐项闭环表分析学习和教学 → 写学习事件记录、个人档案、卡点表、阶段小结（分析后写，不只存原话和照片）→ 小改直接做 → 列出需用户确认的大改 → 更新《交接状态.md》《进度/进度说明.md》→ 改过规则就运行 开课简报.py --记录已读 → save --release 推送释放 → 一次性简短告诉用户提交号、今天学了什么、主要卡点、改了什么。用户中途说“先到这”也这样保存释放，并写明没学完的部分。
9. 断线：用户发截图说“另一边断了，接着上”时，用 start --actor 本端 --takeover 接管，先按截图保真补记最后一次保存之后的内容，不确定的问用户，补记推送后从断点接着教。"""

TRIGGERS = """\
| 情况 | 读什么（路径相对 系统原件/） |
|---|---|
| 必要前置失败、要补救 | 方案/课堂执行/复验调度与欠账处置.md；训练执行索引里该事件的 N1FailureRouting |
| 时间、容量、挪动、跳过 | 仓库根目录运行 phone_runtime.py s2 view --day N；方案/30天带学规划.md 相关节；大改先问用户 |
| 用户对讲法有异议、听不懂 | 方案/课堂执行/已认可讲解与课堂组织基准.md、讲解执行卡与跨章节防错例.md |
| 发图 | 方案/课堂执行/逐日配图与展示.md 的当天节 |
| 整卷、讲评、RF7复练 | 方案/课堂执行/RF7重点完整复练与课堂执行.md、T2训练与可靠执行.md |
| 日结写记录 | 方案/课堂执行/实施与个人档案口径.md、学习记录/三方卡点逐项闭环表.md、方案/课堂执行/个性化持续改进闭环.md |
| 改系统文件（受哈希约束） | 仓库根目录《协作入口.md》《交接状态.md》的维护批次说明 |
| 上面没写到、拿不准 | 在 方案/教学规则.md 里按关键词查对应条目读原文，不凭印象 |"""


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(rel):
    return json.loads((SYS / rel).read_text(encoding='utf-8-sig'))


def text(path):
    return path.read_text(encoding='utf-8-sig')


def git(*args):
    r = subprocess.run(['git', '-c', 'core.quotepath=false', '-C', str(ROOT), *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def section(src, pattern, level):
    """取标题匹配 pattern 的最后一节（到下一个同级或更高标题为止）。"""
    out, cur, on = [], [], False
    for line in src.splitlines():
        m = re.match(r'^(#+)\s+(.*)', line)
        if m and len(m.group(1)) <= level:
            if on:
                out, on = cur, False
            if len(m.group(1)) == level and re.search(pattern, m.group(2)):
                cur, on = [line], True
                continue
        if on:
            cur.append(line)
    if on:
        out = cur
    return '\n'.join(out).strip()


def rule_changes():
    if not BASELINE.is_file():
        return RULE_FILES, None
    base = json.loads(BASELINE.read_text(encoding='utf-8'))
    files = base['files']
    changed = [f for f in RULE_FILES if not (ROOT / f).is_file() or files.get(f) != sha(ROOT / f)]
    commit = base.get('baseCommit')
    if commit and git('cat-file', '-e', commit + '^{commit}')[0] != 0:
        commit = None  # 浅检出看不到基准提交时，只能完整读
    return changed, commit


def s2_day(day):
    """用系统自己的 S2 入口取当天事件及真实完成情况；取不到退回事件底账并标明。"""
    r = subprocess.run([sys.executable, '-B', 'phone_runtime.py', 's2', 'view', '--day', str(day)],
                       cwd=ROOT, capture_output=True, text=True)
    try:
        return json.loads(r.stdout)['events'], 'S2实时入口'
    except Exception:
        ev = load('方案/覆盖与容量/逐日执行事件.json')['events']
        return sorted([e for e in ev if e.get('day') == day], key=lambda e: e['order']), \
            f'事件底账（S2入口失败，开讲前须诊断：{r.stderr.strip()[-200:]}）'


def entry(e, retests, day):
    kind, eid, ranges = e['kind'], e['id'], e.get('rangeIds') or []
    if kind == 'concept':
        return f'phone_runtime.py t3 --prepare --event {eid} --stage 1（按输出 stageCount 逐段取下一段）'
    if kind in ('question', 'bridge') and ranges:
        return '；'.join(f'phone_runtime.py t1 prepare --event {eid} --range {r}' for r in ranges)
    if kind == 'retest' and eid in retests:
        r = retests[eid]
        return f'提交前只发净题 {r["cleanDelivery"]}；提交后核答 {r["teacherAnswer"]}'
    return f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md 对应项'


def build():
    out = []
    state = load('学习记录/系统状态.json')
    ct = state['currentTask']
    version = load('方案/系统维护/当前版本清单.json').get('currentBatch')
    events = load('方案/覆盖与容量/逐日执行事件.json')['events']
    by_id = {e['id']: e for e in events}
    cur = ct.get('currentEventId')
    day = by_id[cur]['day'] if cur in by_id else (ct.get('naturalDay') or 0) + 1
    lock_path = ROOT / '授课权.json'
    lock = json.loads(lock_path.read_text(encoding='utf-8')) if lock_path.is_file() else {}

    out.append('# 数学二开课简报（现场生成）')
    out.append('\n## 一、当前状态')
    formal = state.get('formalTeachingStarted') is True
    out.append(f"- 维护版本：{version}；正式课：{'已开始，开始日 ' + str(state.get('formalTeachingStartDate')) if formal else '未开始'}；按系统记录今天应教第{day}天")
    out.append(f"- 授课权：{lock.get('holder') or '空闲'}（{lock.get('since') or ''}）")
    handoff = text(ROOT / '交接状态.md')
    for pat in ('正式记录', '停点'):
        sec = section(handoff, pat, 2)
        if sec:
            out.append('\n' + sec)
    notes = section(text(ROOT / '进度' / '进度说明.md'), '收口要点', 2)
    if notes:
        out.append('\n' + notes)

    changed, commit = rule_changes()
    out.append('\n## 二、规则变化检查')
    if changed:
        if commit:
            out.append(f'以下规则文件相对上次基准有改动。**开讲前读完改动部分**（命令：git diff {commit} -- 文件），'
                       '改动涉及的条目回原文读完整条；读完运行 开课简报.py --记录已读 "读了哪些"，基准随下次 save 推送：')
        else:
            out.append('以下规则文件相对上次基准有改动（或尚无基准、或本检出看不到基准提交）。**开讲前完整读这些原文**，'
                       '读完运行 开课简报.py --记录已读 "读了哪些"，基准随下次 save 推送：')
        out += [f'- {f}' for f in changed]
    else:
        out.append('规则文件与基准一致，按本简报执行即可，不必通读 CLAUDE.md 所列全部文件；摘要与原文冲突时以原文为准。')

    out.append('\n## 三、必守规则摘要')
    out.append(DIGEST)

    out.append('\n## 四、用户约定与发送前核对（原文全文，优先执行）\n')
    out.append(section(text(SYS / '方案/教学规则.md'), r'^D1F', 2))
    out.append('\n' + text(SYS / '方案/课堂执行/课堂发送前核对.md').strip())

    today, source = s2_day(day)
    retests = {r['eventId']: r for r in load('资料/教学备课母本/N1训练与补救/训练执行索引.json')['retests']}
    total = sum(e['minutes'] for e in today)
    out.append(f'\n## 五、第{day}天日表（来源：{source}；共{total}分）')
    out.append(f'教师总稿：系统原件/资料/教学备课母本/逐日实施稿/第{day:02d}天.md（开讲某项前读该项）。'
               '命令在仓库根目录用 python3 -B 运行，文件路径相对 系统原件/；输出只给教师。')
    for e in today:
        done = '（已完成）' if e.get('alreadyActuallyCompleted') else ''
        out.append(f"{e['order']}. {e['id']}｜{e['minutes']}分｜{e['label'][:34]}{done}")
        if not done and e['kind'] != 'buffer':
            out.append(f'   入口：{entry(e, retests, day)}')

    out.append('\n## 六、学习状态')
    out.append(f"- 已完成：{ct.get('status', '')}")
    out.append(f"- 最后结果：{ct.get('lastResult', '')}")
    out.append(f"- 下一步与欠账：{ct.get('nextAction', '')}")
    out.append(f"- 停点：{cur}；{ct.get('currentTopic', '')}")
    out.append(f"- 待验证：{'、'.join(ct.get('pendingValidation') or [])}")
    use = section(text(SYS / '学习记录/个人学习档案.md'), '接下来怎么用', 3)
    if use:
        out.append('\n' + use)
    out.append('- 卡点依据：系统原件/资料/完整卡点表.md、系统原件/学习记录/三方卡点逐项闭环表.md（日结时读；开讲前只筛本项适用条目）')

    out.append('\n## 七、按需必读（用到才读，不一次读完）')
    out.append(TRIGGERS)

    body = '\n'.join(out) + '\n'
    code = hashlib.sha256(body.encode()).hexdigest()[:8]
    first = next((e['id'] for e in today if not e.get('alreadyActuallyCompleted')), '无')
    body += (f'\n## 八、接手报告（必须照做）\n确认码：{code}\n'
             f'首条回复向用户报告一行：确认码 {code}｜第{day}天｜停点 {cur}｜今天第一项 {first}｜需重读的规则文件（无则写无）。'
             '用户已说“开始”的，报告后直接开讲；日号不一致或授课权在另一端，先问用户。\n')
    return body


def record_read():
    i = sys.argv.index('--记录已读')
    note = sys.argv[i + 1] if len(sys.argv) > i + 1 else ''
    files = {f: sha(ROOT / f) for f in RULE_FILES if (ROOT / f).is_file()}
    BASELINE.write_text(json.dumps({'note': '会话已读过这些规则文件（或其改动部分）时的版本；改动后须重读再更新',
                                    'readerNote': note, 'baseCommit': git('rev-parse', 'HEAD')[1],
                                    'files': files}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'passed': True, 'recorded': len(files)}, ensure_ascii=False))


if __name__ == '__main__':
    if '--记录已读' in sys.argv[1:]:
        record_read()
    else:
        sys.stdout.write(build())
