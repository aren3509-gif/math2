"""数学二开课简报：新会话接手时一次读完的精简入口。只读，仅标准库。结构与 831 开课简报一致。

用法（仓库根目录）：
  python3 -B 开课简报.py                                        输出简报（每次从真实数据现场生成）
  python3 -B 开课简报.py --核入口                               实际运行当天每项入口，报告能否取到材料
  python3 -B 开课简报.py --摘要已更新 --actor 本端 "说明" 文件…   改了规则的一端：已按改动更新摘要（或说明无需改）
  python3 -B 开课简报.py --复核摘要 --actor 另一端 "说明"         另一端对照原文复核摘要后，才把改动并入复核基准
  python3 -B 开课简报.py --用户确认采用 --actor 本端 "依据" "用户原话"  用户明确同意不做另一端复核时，以用户确认代替（须写依据和原话）

协作同步.py start 成功后会自动打印本简报。
规则文件与“经另一端复核的摘要覆盖版本”不同，新会话就必须读改动部分；只有非作者复核才能消除提醒。
新会话从未读过任何文件，所以基准记录的是“摘要覆盖到哪个版本”，不是“谁读过”。
确认码只标识本次简报内容，不证明阅读或遵守；题面、讲稿、核答从系统入口现取，简报不是放行。
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.dont_write_bytecode = True
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')  # 子程序也不写缓存，核验真正只读
ROOT = Path(__file__).resolve().parent
SYS = ROOT / '系统原件'
BASELINE = ROOT / '开课简报基准.json'
EXEC = '系统原件/方案/课堂执行/'
RULE_FILES = [
    'AGENTS.md', 'CLAUDE.md', '协作入口.md', '开课简报.py', '进度/进度说明.md', '进度/讲课框架.md',
    '发送闸门/说明.md', '发送闸门/规则.json',
    '系统原件/AGENTS.md', '系统原件/方案/教学规则.md',
    '系统原件/方案/30天带学规划.md', '系统原件/方案/每日教学安排.md', '系统原件/方案/冲刺段方案.md',
] + [EXEC + f for f in (
    '正式教学新会话交接.md', '课堂发送前核对.md', '教学执行与接续检查.md', '已认可讲解与课堂组织基准.md',
    '课堂启动与提交约定.md', '复验调度与欠账处置.md', '实施与个人档案口径.md', '同类训练组织.md',
    '个性化持续改进闭环.md', '讲解执行卡与跨章节防错例.md', 'T1训练与课堂落实.md', 'T3应试深化与课堂执行.md',
    'T2训练与可靠执行.md', 'RF7重点完整复练与课堂执行.md', '逐日配图与展示.md',
)]

# 2026-11-11 用户要求：新会话先读懂系统再教（课前必读／边上课边读分层，由 Claude 按用户授权判断）
PRE_READ = ['AGENTS.md', 'CLAUDE.md', '协作入口.md', '发送闸门/说明.md', '进度/进度说明.md', '系统原件/AGENTS.md', '系统原件/方案/教学规则.md', '系统原件/方案/课堂执行/正式教学新会话交接.md', '系统原件/方案/课堂执行/课堂发送前核对.md', '系统原件/方案/课堂执行/已认可讲解与课堂组织基准.md', '系统原件/方案/课堂执行/讲解执行卡与跨章节防错例.md', '系统原件/方案/课堂执行/教学执行与接续检查.md', '系统原件/方案/课堂执行/课堂启动与提交约定.md', '系统原件/方案/课堂执行/复验调度与欠账处置.md', '交接状态.md', '系统原件/学习记录/个人学习档案.md', '系统原件/学习记录/学习事件记录.md', '系统原件/学习记录/阶段学习小结.md', '系统原件/学习记录/三方卡点逐项闭环表.md', '系统原件/学习记录/教学问题与改进记录.md', '系统原件/学习记录/教师问题与整改表.md', '系统原件/资料/完整卡点表.md']
DURING_READ = [
    ('系统原件/方案/每日教学安排.md', '当天这一节：开讲当天第一项前读完；挪动、跳过、补欠账时读相关天'),
    ('系统原件/方案/30天带学规划.md', '容量、挪动、欠账返回、整卷日安排时读相关节；日结前读完一遍'),
    ('系统原件/方案/课堂执行/T1训练与课堂落实.md', '当天第一个 T1 原题事件开讲前'),
    ('系统原件/方案/课堂执行/T3应试深化与课堂执行.md', '当天第一个概念分段事件开讲前'),
    ('系统原件/方案/课堂执行/T2训练与可靠执行.md', '第一次纸卷/T2 日之前'),
    ('系统原件/方案/课堂执行/RF7重点完整复练与课堂执行.md', '第一个 RF7 完整复练事件之前'),
    ('系统原件/方案/课堂执行/同类训练组织.md', '第一次发同类训练或补救练习之前'),
    ('系统原件/方案/课堂执行/逐日配图与展示.md', '第一次发图之前'),
    ('系统原件/方案/课堂执行/实施与个人档案口径.md', '第一次日结写档案之前'),
    ('系统原件/方案/课堂执行/个性化持续改进闭环.md', '第一次日结分析卡点之前'),
    ('系统原件/学习记录/系统状态.json', '课前读 currentTask；其余字段用到时读，日结前读完'),
    ('系统原件/方案/冲刺段方案.md', '条件性中期小卷或第31天起冲刺段执行之前'),
]
FULL_READ_RULE = (
    '**先判断本会话类型（用户2026-11-11要求：新会话要先读懂系统，按系统教）**：\n'
    '- **新会话**（本聊天此前没有读过系统，不论 Claude 还是 GPT）：不论下面规则变化检查结果如何，'
    '开讲前先完整读“课前必读”原文：' + '、'.join(PRE_READ) + '。长文件分段读完，不能只读简报或摘要。'
    '其余规则文件“边上课边读”，在所列时机之前读完原文：'
    + '；'.join(f'{f}（{w}）' for f, w in DURING_READ) + '。\n'
    '- **固定授课会话之间换端**（用户固定的那一个 Claude 授课会话与那一个 GPT 授课会话互相换手，且本会话此前已按上条读过系统）：'
    '只读本简报，并按下面列出的读法读改动的规则文件。'
)

DIGEST = """\
1. 授权：已正式开课（2026-11-10 为第1天），用户说开第几天就按该课次的真实未完位置接续；没有指定日号则接最后真实停点。不按自然日期追赶，不因缺课催赶、自动跳日或压缩；已保存的学习事实不重置。用户说的N与保存的待续日不同，先用一句话告诉用户待续日和未完项，再按用户指定的N教。授课权在另一端就停下问用户。应试期（2026-12-04至12-19，用户2026-12-04要求）三层协同：日期、容量、任务先后、274原问用途和保护卷按17天应试系统（课前跑17天执行台），每次课堂做哪种教学动作按实测验收/教师运行.md的新教师机制，原30课次提供知识范围、前置、原题和方法，本简报第五节只作取材入口；日期不推进课次，进度只认真实作答；质量标准和闸门不降；闸门拦截就停下报告（详见 AGENTS.md、CLAUDE.md“应试期三层职责与规则优先级”）。跨原课次调用、搁置与恢复等作答段用 发送闸门.py 应试调度（须用户原话，17天事件的讲解和净题要两份独审）；某日一次性加时写进每日实际用时“一次性容量授权”，只对该日有效。之前没学完的内容按课程顺序接着学：每天开始学习时若有未学完的，先问用户先补还是直接开始当天课程（影响当天内容时说明建议先补），没有就直接开始；接续片段标“接续前日”、容量槽“前日接续”，不计入当天正式学习时间、不设上限（用户2026-12-05）。
2. 模型：模型和推理强度由用户自选，不作限制（用户2026-12-05明确要求，见 AGENTS.md、CLAUDE.md“模型与推理强度”）；Claude端建议 Claude Opus 5.5·高，GPT/Codex端建议见系统状态 teachingModelPolicy（第六节），都只是建议。低于建议不阻止开课，不须另发切换提醒，审查不以此判不过。按实际所用模型如实说明，不冒称。
3. 顺序：开场5分钟说今天在30天里的位置、上次真实停点、今天顺序和欠账，不长测；然后从第一节“恢复位置”起，严格按第五节 order 逐项推进（应试期见第1条）。必要前置没通过，先补最早断点，暂停真正依赖它的后继。时间不够停在完整任务处，不线性压缩；用户已确认的Y2削减按复验调度与欠账处置执行，C档不跳、复测先核两次无提示独立通过、反馈按随复测；同日同型后续题须当天同型首题已无提示独立做对才可跳，RF7固定完整复练、保护题首次独立与C档前置闭包不跳；超出已授权削减的挪动、增删范围、整天移动先问用户。
4. 取材：每项开讲前读第五节所列日稿节和正文原文，用所列命令现取题面、讲稿、核答和图；不凭记忆复述题目、答案或图。入口报错就停下诊断，不靠记忆发材料。选方法以第五节所列“主干方法”及其主干方法表为准；逐题备课等处旧写法与主干方法表不一致时，按主干方法表讲；主干方法表同一格写明的逐题例外，按例外执行。并在日结时记下待改处。
5. 每段次序：分段的事件逐段走“讲解示范→用户接手作答→提交→教师核答反馈→（标了必讲续讲的，讲完续讲）”，这一段核清才进下一段；不把多段合并成一次讲完再一起做，也不跳过核答。第五节列出每个分段事件的段数、各段估计分钟和必讲续讲段。
6. 教法：一轮只给一个完整小目标，够用户接手才交回；不灌整章，也不每笔碎问。每段按第四节 D1F“讲课框架”组织：段首三句→题目与条件（题干和要讲的那一问给完整原文，注明出处，不删不改写；用不上的其他小问可不写但注明讲第几问；自编改编须明说）→思路（只讲为什么，不列步骤、不写结论）→步骤（照思路做）→接手作答→规范答卷（照步骤写，核完接手后给）→小总结按本段任务与逻辑组织（项目/顺序随内容，条件先于使用，每条配本段例子）→段尾；学生先做的题交卷前只发中性标题、题目和作答要求。选择填空讲评：用户已用主干方法独立做对过同型题后，加问“快法三问”（原文见 进度/讲课框架.md），快法只作检查提速、不替代主法；保护题和模拟卷交卷前不讲任何方法。示例见 进度/讲课框架.md。另守该文件“第2天整改：讲法硬规则”11条（2026-11-16用户要求前面出现过的讲课问题不再出现）：先用本题具体数演示再命名；行列式一律框＋灰色划掉图示，不用数值表格举例；一个概念只一种说法和算法（展开＝每个数×代数余子式全部相加，符号只在代数余子式里按行号+列号）；每个操作先说目的和找法；工具一次讲全适用范围；提问具体一次一件；短句、增量记Δx；快法三问仅确有快法且先演示；段尾下一段照段表写；只用基础LaTeX（禁用等号上方写字的扩展命令）。三份表合用：读《三方卡点逐项闭环表》末节，60项卡点＋教师J表（复发J01、J03、J05、J07、J09、J11、J17、J22，新增J47—J55）＋系统S表（S27、S33、S34、S45、S46，候选S50、S51）逐项对照，已发生的必须避免，日结按三表核复发；学生新增61凑答案。三表时机：开讲前读闭环表末节；学生卡住先定60项编号，原因在讲法记J、在材料记S；日结逐项写闭环表，J直接写，S走维护（详见讲课框架第18条）。另守第19—22条：每降一层重选最优路线（主干方法逐层贯彻）、一段一个新东西、未说“开始”不开讲、收口只提一次。开讲前先读讲课框架“三表速用卡”的高频复发前5；课上按环节、按学生信号查该卡，不翻三张原表。另守第23—25条：课中维护本次已讲清单、总结只对照清单；重讲发完整一段、固定一个规则版本；矩阵行列式逐步配图；第26—27条：发前按自定规则自走示范与接手、规范答卷一条线结论只写一次。第28—30条：复盘按时间顺序逐条过全部用户反馈、接手每问先示范同类一步、学生说乱先查讲法不归因疲劳。另读讲课框架末节“用户第2天提出的要求”前20条（教学要求与落实条号），每段都要满足。第31条：复盘要全（问题、要求、学生情况、时间进度、流程系统、有效做法、待办）。第32—35条（第3天用户要求）：讲最简单最不易错的路线并讲怎么找；发送前七项自查（词已讲或先定义、前置先一句话加例子复习且出处说准、具体数字先演示、最优路线加找法、小总结只写本段且每条配例、一次一段、重讲从段首完整发），有一项不过不发；一条消息只发一段；小总结每条配本段例子。用户要求表增至23条。另守第36—42条及V09—V11：从实际解题目标串清整天模块与真实前置；整日依赖、段间承接、段内每步三层核查，概念定义与公式依据先于套用，禁止循环论证或借未来术语；并行模块不硬造依赖。按考试用途控制深度：先逆的含义与用途、可逆判断，再讲增广求逆的意义、选行计算与乘回；完整累计/撤回证明和B记录不作求法前置。一般定理准确交代条件和短理由后可用，不强迫重证；同题默认一条完整主路，第二法按需。旧五组和本轮LM正确、AY用户指定略过未答均保留，不强迫重抄；B仍未答，改普通求逆练习，在选行示范后发。按未学过给足定义、条件与必要理由，保留后续考试有用的初等矩阵、通解、特征性质，不把完整理论证明列为学生欠账。图紧接引导，文字讲目的理由，减法完整减数行配总减号，除法写除数，新旧行箭头说清；不写星号、无关英文与乱码；课堂正文不夹施工或其他与学习无关的话。未完成实查不得反复保证“逻辑已正确”。T075补充：备课先分清给定对象与所求、倒推必要依据，再正向排课；对最终发言重核量词、前提、推理方向和结论范围，母本或算术已验不能替代。存在不等于必须先算出具体见证，未找到不等于不存在，验证候选不替代一般判定和求解；按J01/J03/J05/J07/J17/J37/J42/J47/J49/J60原项追查。R074（2026-11-27，第3天第17条根因）：一条讲解只教一个新东西，深度不超过母本、不加母本未要求的证明，旧知识按已验证有效做法带回；思路首动作、首图、第1步都做题目第一问；同一事只说一次，重讲以原封存稿为底重新设计；讲解类消息正式审查前先由第三人冷读（只按学生已学词和学生原话逐句读，必须改为零），闸门按回执“冷读”字段强制。
7. 保护：独立题、复验提交前只发净题和作答要求，不给类型、方法、核答点、提示图，也不提醒个人检查点（如“检查lim”），这些留到提交后核答时用；提交后给完整规范答卷、同类框架、小结。正确异解按原题条件逐步评，不按参考路线强改；拿不准先核等价再判。
8. 证据（R035等）：理解解释、提示后完成、当次无提示作答、不同原题迁移、隔日保持、混合选法、限时分开记录；一次做对不授掌握。保持只认真实首教后、有真实间隔、无新增提示的同范围重建，间隔够了本身不算保持；同日刚补教的、补救、同类训练、来源能力说明都不代替原问保持。没发生的留未知；读过、讲过、检查过都不代替学习效果；教师表达造成的困惑不记学生错。
9. 发送前：用户说开始后先运行 `python3 -B 发送闸门.py 开课 --天 N --原话 "用户原话"`（含自检，不过不开讲）。每条发给用户的课堂消息先写成草稿（放在 发送闸门/会话/草稿/第NN天/），`发送闸门.py 核 草稿` 通过才原样发送，一字不改，末行带“✅ 第N天·第M条”；每条课堂消息（含净题、纯判定核答及开课后编号的接手报告和事务）先用 `审查包` 交独立审查者逐项逐处审过（两端同一标准，各用本端独立审查者，须答对两段考核）；从第3天起，当日固定教学材料备齐、各自双审封存后才开课，用 `取` 按实际阶段逐条发。闸门已把第四节《课堂发送前核对》12条、讲课框架全部条目、教学规则R条目、T、J、S问题表逐条落成检查、现行规则文件同时核对节级条目和完整字节（对照见 发送闸门/规则.json 与 对照表.md），细则读 发送闸门/说明.md。手机图版先生成并核对待发图文。每次保存都对账：学习记录、系统进度和当天放行记录对不上不能保存。
10. 日结：当天最后一项核答完、或计划分钟用完停在完整目标处、或用户说“先到这”，不等用户开口，自动：结合三方卡点逐项闭环表分析学习和教学 → 写学习事件记录、个人档案、卡点表、阶段小结（分析后写，不只存原话和照片）→ 小改直接做 → 列出需用户确认的大改 → 更新《交接状态.md》《进度/进度说明.md》，停点与系统状态 currentTask 一致 → 从第3天起填写每日实际用时、未完和实际补回并更新累计欠账与削减档（第1、2天不补写） → 检查点日按六项检查（第28天另列真实失分前5型），收口前3分钟只用当天存在的信号卡，日结附今晚复习卡（真实已学公开题型、≤5行、10分钟以内可不做） → 按《进度/讲课框架.md》“日结三方复盘与次日改进闭环”五步：学生、讲课、系统三方各写好坏并附证据编号；当天证实有效的讲法写进讲课框架“已验证有效做法”；要改讲稿、备课、日稿、题面、工具或规则的，写成七项齐全（编号、路径与位置、问题与证据、改成什么、为什么、验收办法、优先级）的《给GPT的改进指令（第N天）》放进《交接状态.md》当天日结节（2026-12-05起由持权教师自己接收、整理和处理，已授权小修复在下次开课前完成并经独立子代理复核，超授权或重大改动先向用户说明，见日结节“持权教师承接”）；已改过又复发的标“改后复发”并写更具体的指令 → 改过规则文件就同步改本摘要并运行 --摘要已更新 → save --release 推送释放 → 一次性告诉用户：提交号→今天学了什么→三方复盘（每方好坏各一两句；学生不好的即主要卡点）→今天改了什么→给GPT的改进指令（完整原文）→今晚复习卡；save --release 会自动跑闸门日结检查，未过不能释放。用户中途说“先到这”也这样保存释放，并写明没学完的部分。
11. 断线：用户发截图说“另一边断了，接着上”时，用 start --actor 本端 --takeover 接管，先按截图保真补记最后一次保存之后的内容，不确定的问用户，补记推送后从断点接着教。"""

TRIGGERS = """\
| 情况 | 读什么（路径相对 系统原件/） |
|---|---|
| 必要前置失败、要补救 | 方案/课堂执行/复验调度与欠账处置.md；训练执行索引里该事件的 N1FailureRouting |
| 判保持、迁移、独立 | 方案/教学规则.md 的 R035；方案/课堂执行/复验调度与欠账处置.md“先有正式教学，才有保持” |
| 时间、容量、挪动、跳过 | 仓库根目录运行 phone_runtime.py s2 view --day N；方案/30天带学规划.md 相关节；大改先问用户 |
| 用户对讲法有异议、听不懂 | 方案/课堂执行/已认可讲解与课堂组织基准.md、讲解执行卡与跨章节防错例.md |
| 同类训练、加练 | 方案/课堂执行/同类训练组织.md、T1训练与课堂落实.md |
| 发图 | 方案/课堂执行/逐日配图与展示.md 的当天节 |
| 整卷、讲评、RF7复练 | 方案/课堂执行/RF7重点完整复练与课堂执行.md、T2训练与可靠执行.md |
| 日结写记录 | 方案/课堂执行/实施与个人档案口径.md、学习记录/三方卡点逐项闭环表.md、方案/课堂执行/个性化持续改进闭环.md |
| 改系统文件（受哈希约束） | 仓库根目录《协作入口.md》《交接状态.md》的维护批次说明 |
| 上面没写到、拿不准 | 在 方案/教学规则.md 里按关键词查对应条目读原文，不凭印象 |"""


def _monitored():
    """第七节按需必读里出现的每个方案文件也纳入监控，避免对照表与清单脱节。"""
    files = list(RULE_FILES)
    for line in TRIGGERS.splitlines()[2:]:
        for name in re.findall(r'([^\s、；，（）“”|《》]+\.md)', line):
            rel = name if name.startswith('方案/') else '方案/课堂执行/' + name
            full = '系统原件/' + rel
            if (ROOT / full).is_file() and full not in files:
                files.append(full)
    for p in sorted((ROOT / '系统原件/资料/教学备课母本/主干方法').glob('*.md')):
        rel = p.relative_to(ROOT).as_posix()
        if rel not in files:
            files.append(rel)
    return files


RULE_FILES = _monitored()


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha(p):
    return sha_bytes(p.read_bytes())


def load(rel):
    return json.loads((SYS / rel).read_text(encoding='utf-8-sig'))


def text(path):
    return path.read_text(encoding='utf-8-sig')


def git(*args, binary=False):
    r = subprocess.run(['git', '-c', 'core.quotepath=false', '-C', str(ROOT), *args], capture_output=True)
    return r.returncode, (r.stdout if binary else r.stdout.decode('utf-8', 'replace').strip())


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')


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


# ---------- 规则变化检查 ----------

def read_baseline():
    if not BASELINE.is_file():
        return {'reviewed': {'files': {}, 'commit': None}, 'pending': []}
    return json.loads(BASELINE.read_text(encoding='utf-8'))


def rule_changes():
    """返回 [(文件, 读法, 作者是否已登记摘要更新)]；读法为 git diff 命令或完整读。"""
    base = read_baseline()
    rev = base['reviewed']
    pending = {f: h for p in base.get('pending', []) for f, h in p['files'].items()}
    out = []
    for f in RULE_FILES:
        p = ROOT / f
        cur = sha(p) if p.is_file() else None
        old = rev['files'].get(f)
        if cur == old:
            continue
        how = '完整读原文'
        c = rev.get('commit')
        if old and c:
            rc, blob = git('show', f'{c}:{f}', binary=True)
            if rc == 0 and sha_bytes(blob) == old:  # 基准提交里的字节确是复核版本，差分才可靠
                how = f'只读改动：git diff {c[:12]} -- {f}，改动涉及的条目回原文读完整条'
        if cur is None:
            how = '文件缺失：开讲前先查明是误删还是有意删除，不能当作无变化'
        out.append((f, how, cur is not None and f in pending and pending[f] == cur))
    return out


def write_baseline(base):
    base['note'] = ('reviewed=经非作者复核、摘要已覆盖的规则版本；pending=作者已更新摘要、待另一端复核的改动。'
                    '与 reviewed 不同的规则文件，新会话都须读改动部分。')
    BASELINE.write_text(json.dumps(base, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def require_lock(actor):
    """登记、复核都须由本检出里持有授课权的一端执行，防止一端冒用另一端身份。"""
    try:
        lock = json.loads((ROOT / '授课权.json').read_text(encoding='utf-8'))
        rc, gdir = git('rev-parse', '--absolute-git-dir')
        token = (Path(gdir) / 'math2-teaching-session').read_text(encoding='utf-8').strip()
    except Exception:
        sys.exit('本检出没有授课权凭据：先运行 python3 -B 协作同步.py start --actor 本端 领取授课权。')
    if lock.get('holder') != actor or lock.get('sessionHash') != hashlib.sha256(token.encode()).hexdigest():
        sys.exit(f'授课权持有者是 {lock.get("holder")}，且须是本检出领取的；--actor {actor} 不符。')


def summary_updated(actor, note, files):
    require_lock(actor)
    base = read_baseline()
    bad = [f for f in files if f not in RULE_FILES or not (ROOT / f).is_file()]
    if not files or bad:
        sys.exit(f'须列出改动过的规则文件（在 RULE_FILES 内）：{bad or "未列文件"}')
    base.setdefault('pending', []).append(dict(by=actor, at=now(), note=note,
                                               files={f: sha(ROOT / f) for f in files}))
    write_baseline(base)
    print(json.dumps({'passed': True, 'pendingFiles': files, 'needsReviewBy': '另一端'}, ensure_ascii=False))


def review(actor, note, user_quote=None):
    """另一端复核；user_quote 非空时为用户明确同意以其确认代替另一端复核。"""
    require_lock(actor)
    base = read_baseline()
    pend = base.get('pending', [])
    authors = {p['by'] for p in pend}
    if user_quote is None and actor in authors:
        sys.exit(f'复核须由非作者完成：待复核改动的作者是 {sorted(authors)}。')
    if user_quote is not None and not user_quote.strip():
        sys.exit('用户确认采用须写用户原话。')
    uncovered = [f for f, _, ok in rule_changes() if not ok]
    if uncovered:
        sys.exit(f'以下改动没有作者登记的摘要更新，先由作者运行 --摘要已更新：{uncovered}')
    missing = [f for f in RULE_FILES if not (ROOT / f).is_file()]
    if missing:
        sys.exit(f'规则文件缺失，不能复核：{missing}。先恢复；有意删除须同时改开课简报.py 的监控清单并登记、复核。')
    rc, head = git('rev-parse', 'HEAD')
    dirty = [f for f in RULE_FILES
             if git('show', f'HEAD:{f}', binary=True)[0] != 0
             or sha_bytes(git('show', f'HEAD:{f}', binary=True)[1]) != sha(ROOT / f)]
    if dirty:
        sys.exit(f'这些规则文件有未提交修改，先提交再复核：{dirty}')
    by = actor if user_quote is None else f'用户确认（{actor}登记）'
    entry = dict(by=by, at=now(), note=note, commit=head,
                 files={f: sha(ROOT / f) for f in RULE_FILES if (ROOT / f).is_file()})
    if user_quote is not None:
        entry.update(mode='用户确认代替另一端复核', userQuote=user_quote, coveredPending=pend)
    base['reviewed'] = entry
    base['pending'] = []
    write_baseline(base)
    print(json.dumps({'passed': True, 'reviewedCommit': head, 'by': by}, ensure_ascii=False))


# ---------- 当天与停点 ----------

def s2(day):
    r = subprocess.run([sys.executable, '-B', 'phone_runtime.py', 's2', 'view', '--day', str(day)],
                       cwd=ROOT, capture_output=True, text=True, env=ENV)
    try:
        view = json.loads(r.stdout)
        ok = (r.returncode == 0 and isinstance(view, dict) and view.get('day') == day
              and isinstance(view.get('events'), list) and view['events']
              and all(isinstance(e, dict) and e.get('day') == day for e in view['events']))
        if ok:
            return view, 'S2实时入口'
        raise ValueError(f'退出码{r.returncode}或输出结构/日号不符')
    except Exception as exc:
        r.stderr = f'{exc}；{r.stderr}'
        ev = load('方案/覆盖与容量/逐日执行事件.json')['events']
        return {'events': sorted([e for e in ev if e.get('day') == day], key=lambda e: e['order'])}, \
            f'事件底账（S2入口失败，开讲前须诊断：{r.stderr.strip()[-200:]}）'


_TRUNK = {}


def trunk_line(ranges):
    """按题型挂靠表给出本题的主干方法（教师用）；没有挂靠就不显示。"""
    if not _TRUNK:
        idx = load('资料/教学备课母本/同型训练索引.json')
        _TRUNK['type'] = {m['rangeId']: g['typeId'] for g in idx['groups'] for m in g['members']}
        p = SYS / '资料/教学备课母本/主干方法/题型挂靠.json'
        _TRUNK['map'] = json.loads(p.read_text(encoding='utf-8'))['题型'] if p.is_file() else {}
    out = []
    for r in ranges:
        tid = _TRUNK['type'].get(r)
        for x in _TRUNK['map'].get(tid, []):
            part = '；'.join(f'{k}{x[k]}' for k in ('小题主法', '大题主法') if x.get(k))
            out.append(f'题型{tid}：{part}（主干方法表 资料/教学备课母本/主干方法/{x["章"]}.md，复习卡在表内）')
    return '；'.join(dict.fromkeys(out))


def entries(e, day, draft, t3map, retests):
    """返回 [(说明, 命令或None)]。日稿节总列出；有专用入口再加命令。"""
    eid, kind, ranges = e['id'], e['kind'], e.get('rangeIds') or []
    rel = f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md'
    out = []
    lines = draft.splitlines()
    hit = next((i for i, l in enumerate(lines) if l.startswith(f'### {eid}')), None)
    if hit is None:
        out.append((f'日稿 {rel} 里找不到“### {eid}”节，开讲前须诊断', None))
    else:
        out.append((f'日稿节：{rel} 第{hit + 1}行“### {eid}”', None))
        body = '\n'.join(lines[hit + 1: hit + 12])
        for link in re.findall(r'\]\(\.\./([^)#]+\.md)', body)[:2]:
            out.append((f'节内正文：资料/教学备课母本/{link}', None))
    if kind == 'concept' and eid in t3map:
        st = t3map[eid]['stages']
        detail = '、'.join(f"第{i + 1}段{s.get('estimateMinutes') or '?'}分" + ('（必讲续讲）' if s.get('continuationRequired') else '')
                           for i, s in enumerate(st))
        out.append((f'分{len(st)}段：{detail}；每段核清才取下一段', None))
        out += [(f'第{i + 1}段', f'phone_runtime.py t3 --prepare --event {eid} --stage {i + 1}') for i in range(len(st))]
    elif kind in ('question', 'bridge') and ranges:
        out += [('取题与教师材料', f'phone_runtime.py t1 prepare --event {eid} --range {r}') for r in ranges]
    elif kind == 'retest' and eid in retests:
        r = retests[eid]
        out.append((f'提交前只发净题 {r["cleanDelivery"]}；提交后核答 {r["teacherAnswer"]}', None))
    if kind in ('question', 'bridge', 'retest') and ranges:
        line = trunk_line(ranges)
        if line:
            out.append((f'主干方法：{line}', None))
    return out


def handoff_resume_context(src):
    """取最后一次显式恢复指令所在节及其后续更新，不因旧标题含“停点”而倒退。

    只认正文明确写出的事件编号；不从“第三天开场”等自然语言猜新事件。
    后续同节/后续节保留给教师核对，编号核验不代替阅读完整交接。
    """
    blocks = re.split(r'(?=^##\s+)', src, flags=re.M)
    marker = re.compile(
        r'(?:当前(?:准确|真实)?停点|真实停点|恢复位置|新教学从|停点[：:]|下一项)'
        r'[^\n。；]*?(?<![A-Za-z0-9_])'
        r'(冲刺D\d{2,}-[^\s-]+-[^\s`*，。；：、]+|D\d{2}-[a-z_]+-\d{2})(?![A-Za-z0-9_])')
    selected, event = None, None
    for index, block in enumerate(blocks):
        for line in block.splitlines():
            for match in marker.finditer(line):
                selected, event = index, match[1]
    if selected is None:
        return section(src, '停点', 2), None
    return ''.join(blocks[selected:]).strip(), event


def conflicts(ct, cur, stop, log_text, handoff_event=None):
    msgs = []
    if cur and handoff_event and cur != handoff_event:
        msgs.append(f'《交接状态.md》最后显式恢复事件是 {handoff_event}，与系统状态 {cur} 不一致。')
    elif cur and stop and cur not in stop:
        msgs.append(f'《交接状态.md》停点节没有写 {cur}，与系统状态 currentEventId 不一致。')
    last = ct.get('lastEvidence') or ''
    ids = re.findall(r'\bF(\d{3})', log_text)
    if ids and re.fullmatch(r'F\d{3}', last) and max(int(i) for i in ids) > int(last[1:]):
        msgs.append(f'学习事件记录里已有 F{max(int(i) for i in ids):03d}，比系统状态最后证据 {last} 新，状态可能没跟上记录。')
    if last and stop and last not in stop:
        msgs.append(f'《交接状态.md》停点节没有写最后证据 {last}。')
    return msgs


def context():
    state = load('学习记录/系统状态.json')
    ct = state['currentTask']
    cur = ct.get('currentEventId')
    sprint = re.match(r'^(?:冲刺)?D(\d+)(?:-|$)', str(cur or ''))
    if sprint and int(sprint[1]) >= 31:
        return state, ct, cur, int(sprint[1])
    events = load('方案/覆盖与容量/逐日执行事件.json')['events']
    by_id = {e['id']: e for e in events}
    day = by_id[cur]['day'] if cur in by_id else (ct.get('naturalDay') or 0) + 1
    return state, ct, cur, day


def sprint_lines(day):
    schedule = load('学习记录/冲刺段排布.json')
    days = schedule.get('日序', [])
    if days and day > max(d['日号'] for d in days):
        return ['冲刺段已结束；12月19日晚发考前清单（冲刺段方案的考前清单节）。']
    current = next((d for d in days if d['日号'] == day), None)
    if current is None:
        return [f'冲刺段排布里没有第{day}天，先和用户确认可用天数并改写排布文件。']
    return [
        f"- 冲刺段第{day}天｜日型{current['日型']}｜内容{current['内容']}",
        f"- 执行：读 系统原件/方案/冲刺段方案.md 的日型{current['日型']}一节和对应流程；题目与答案见 模拟卷用题清单.md 或答案册。",
        '- 主线欠账：读 系统原件/学习记录/每日实际用时.json 的累计欠账，按冲刺段方案的主线欠账位处理。',
    ]


def midterm_line(day):
    which = 1 if day in (14, 15, 16) else 2 if day in (21, 22, 23) else None
    if which is None:
        return None
    status = load('学习记录/中期小卷状态.json')
    if status.get(f'小卷{which}') != '未做':
        return None
    section_name = '一' if which == 1 else '二'
    return ('- 条件性中期小卷（30分，不在计划内）：主线做完剩≥30分钟才做，否则先问用户是否加时；'
            f'题目与答案见 资料/教学备课母本/模拟卷教师备课/模拟卷用题清单.md 第{section_name}节，按页码从PDF截原题图发出。')


def day_inputs(day):
    draft_path = SYS / f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md'
    draft = text(draft_path) if draft_path.is_file() else ''
    t3map = {e['eventId']: e for e in load('资料/教学备课母本/分阶段课堂/T3概念分段映射.json')['events']}
    retests = {r['eventId']: r for r in load('资料/教学备课母本/N1训练与补救/训练执行索引.json')['retests']}
    return draft, t3map, retests


def actual_time_summary():
    """兼容旧字段；显式未知合计不回退成已知小计。只展示，不改真实用时账。"""
    try:
        path = SYS / '学习记录/每日实际用时.json'
        if not path.is_file():
            return '- 用时：尚无记录'
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        days = data['天']
        if not isinstance(days, dict):
            raise ValueError('天必须为对象')
        if not days:
            return '- 用时：尚无记录'
        day = max(days, key=lambda key: int(key))
        record = days[day]
        actual = record['实际合计'] if '实际合计' in record else record.get('实际有效分钟')
        planned = record['计划合计'] if '计划合计' in record else record.get('计划分钟')
        backlog, grade = data['累计欠账分钟'], data['当前削减档']
        subtotal = record.get('实际有效分钟')
        for name, value in (('实际', actual), ('计划', planned), ('欠账', backlog), ('小计', subtotal)):
            if value is None and name in ('实际', '小计'):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value < float('inf'):
                raise ValueError('用时或欠账不是非负有限数')
        if grade not in ('无', 'A档', 'B档'):
            raise ValueError('削减档不合法')
        estimate = '（估计）' if record.get('估计') else ''
        if actual is None:
            time_text = '全天实际未知'
            if subtotal is not None:
                time_text += f'；已知小计{subtotal:g}分{estimate}'
            if 'GPT实际有效分钟' in record and record['GPT实际有效分钟'] is None:
                time_text += '；GPT实际未知'
        else:
            time_text = f'实际{actual:g}分{estimate}'
        if record.get('累计欠账核算状态'):
            debt_text = f'此前已核欠账{backlog:g}分，本课次欠账待核'
        else:
            debt_text = f'累计欠账{backlog:g}分'
        status = '，本课次未完' if record.get('未完成') else ''
        return (f'- 用时：第{day}课次{status}，{time_text}／计划{planned:g}分；{debt_text}；'
                f'削减档：{grade}（依据 系统原件/学习记录/每日实际用时.json）')
    except Exception:
        return '- 用时记录读取失败，开讲前检查'


def build():
    out = []
    state, ct, cur, day = context()
    version = load('方案/系统维护/当前版本清单.json').get('currentBatch')
    lock_path = ROOT / '授课权.json'
    lock = json.loads(lock_path.read_text(encoding='utf-8')) if lock_path.is_file() else {}
    if day >= 31:
        view, source = {'events': []}, '冲刺段方案'
    else:
        view, source = s2(day)
    today = view['events']
    from 发送闸门 import current_session, intake_progress, pending_receipt_status, TEACHING_TYPES
    session = current_session() or {}
    saved = cur
    cur, progress = intake_progress(session, day, saved, today)
    live = (session.get('天') == day and session.get('已开课')
            and any(e.get('类型') in TEACHING_TYPES for e in session.get('放行', [])))

    out.append('# 数学二开课简报（现场生成）')
    out.append('Codex 接手按《发送闸门/说明.md》使用手机展示图；实际学习进度正常保存，收件缺证随放行登记；GPT 任课端在流程审查包和保存时自动重查历次待核记录。')
    out.append('\n## 一、当前状态与恢复位置')
    formal = state.get('formalTeachingStarted') is True
    out.append(f"- 维护版本：{version}；正式课：{'已开始，开始日 ' + str(state.get('formalTeachingStartDate')) if formal else '未开始'}；当前保存待续第{day}天（实际开第几天以用户口令为准，不按自然日期追赶）")
    out.append(f"- 授课权：{lock.get('holder') or '空闲'}（{lock.get('since') or ''}）")
    out.append(f"- **恢复位置（以此为准，不是日表第一项）**：{cur}" + ('' if live else '；' + ct.get('currentTopic', '')))
    out.append('- 本课接续：' + progress)
    live_session = session or {}
    schedule = (live_session.get('应试调度') or {}) if live_session.get('天') == day else {}
    if schedule:
        done = live_session.get('事件已完成', {})
        out.append('- 17天调度（' + schedule['日期'] + '开启，任务先后以此为准；原30课次停点仍为 ' + str(saved) + '）：' + '、'.join(
            f"{r['id']}（原第{r['原课次']}课次·{r['应试日期']}{'·已讲完' if done.get(r['id']) else ''}）" for r in schedule.get('事件', [])))
        for item in live_session.get('搁置', []):
            out.append(f"- 搁置：{item['事件']} 第{item['段']}段（{item['状态']}，原阶段{item['阶段']}）。搁置不等于完成或掌握；"
                       f"后续真题需要时用“发送闸门.py 应试调度 --动作 恢复”接回。")
    try:
        pending = pending_receipt_status()
    except ValueError as exc:
        out.append('- 收件核对发现异常，任课端需查证：' + str(exc))
    else:
        if pending:
            out.append('- 学习进度已单独记录。收件待核：' + '；'.join(pending))
    out.append(f"- 最后真实证据：{ct.get('lastEvidence')}；{ct.get('lastResult', '')}")
    if not live:
        out.append(f"- 下一步与欠账：{ct.get('nextAction', '')}")
    partial, resume = view.get('partialWork') or [], view.get('resumeTasks') or []
    out.append(f"- 已做片段（从这里续，不重置）：{json.dumps(partial, ensure_ascii=False) if partial else '无'}")
    out.append(f"- 续做任务：{json.dumps(resume, ensure_ascii=False) if resume else '无'}")
    handoff = text(ROOT / '交接状态.md')
    stop, handoff_event = handoff_resume_context(handoff)
    if not stop:
        out.append('- **缺失：《交接状态.md》没有“停点”节，无法核对恢复位置，开讲前先问用户。**')
    log_text = text(SYS / '学习记录/学习事件记录.md')
    for msg in conflicts(ct, saved, stop, log_text, handoff_event):
        out.append(f'- **冲突：{msg}开讲前先核对学习事件记录末尾和交接，拿不准问用户。**')
    out.append('- 冲突检查只比对事件编号和最后证据编号；同一事件内讲到第几段，以学习事件记录末尾和S2已做片段为准，开讲前亲自对一遍。')
    records = [section(handoff, '正式记录', 2), stop]
    log = log_text.rstrip().splitlines()
    records.append('### 学习事件记录末尾（最近真实记录）\n' + '\n'.join(log[-12:]))
    if live:
        out.append('下列交接及学习记录引文作历史对账。引文的“发开场”安排限于本轮开场尚未放行时；此次以本课接续为准。')
    for block in filter(None, records):
        quote = '\n'.join('> ' + line for line in block.splitlines()) if live else block
        out.append('\n' + quote)

    out.append(actual_time_summary())

    changed = rule_changes()
    out.append('\n## 二、规则变化检查')
    out.append(FULL_READ_RULE)
    out.append('规则文件全列：' + '、'.join(RULE_FILES))
    if changed:
        out.append('以下规则文件与“经另一端复核的摘要覆盖版本”不同，**开讲前按所列读法读完**；摘要可能没覆盖这些改动，冲突时以原文为准：')
        for f, how, ok in changed:
            out.append(f"- {f}：{how}{'（作者已更新摘要，待另一端复核）' if ok else '（作者未登记摘要更新）'}")
    else:
        rev = read_baseline()['reviewed']
        how = f"（{rev.get('by')}，{rev.get('at')}）" if rev.get('by') else ''
        out.append(f'规则文件与经复核的摘要覆盖版本一致{how}，按本简报执行；摘要与原文冲突时以原文为准。')

    out.append('\n## 三、必守规则摘要')
    if live:
        out.append('本节的首次开场安排限于本轮尚未放行开场时。')
    out.append(DIGEST)

    out.append('\n## 四、用户约定与发送前核对（原文全文，优先执行）\n')
    d1f = section(text(SYS / '方案/教学规则.md'), r'^D1F', 2)
    out.append(d1f or '**缺失：教学规则.md 里找不到“D1F”用户约定节，开讲前先查明原因并读教学规则原文。**')
    out.append('\n' + text(SYS / '方案/课堂执行/课堂发送前核对.md').strip())

    if day >= 31:
        out.append('\n## 五、冲刺段安排')
        out.extend(sprint_lines(day))
    else:
        draft, t3map, retests = day_inputs(day)
        total = sum(e['minutes'] for e in today)
        out.append(f'\n## 五、第{day}天日表（来源：{source}；各项合计{total}分，含开场、补救、收口、短休）')
        if day in (4, 8, 14, 21, 28):
            out.append('今天是检查点日：日结时按 复验调度与欠账处置.md 检查点一节做六项检查。')
        out.append('命令在仓库根目录用 python3 -B 运行，文件路径相对 系统原件/；输出只给教师。')
        for e in today:
            done = '（已完成）' if e.get('alreadyActuallyCompleted') else ''
            here = '  ← 恢复位置' if e['id'] == cur else ''
            out.append(f"{e['order']}. {e['id']}｜{e['minutes']}分｜{e['label'][:34]}{done}{here}")
            if e['kind'] == 'closing':
                card_rel = f'资料/教学备课母本/信号识别卡/第{day:02d}天.md'
                if (SYS / card_rel).is_file():
                    out.append(f'   - 信号识别：{card_rel}（收口前3分钟；只发题面，答完再发教师答案）')
                out.append('   - 今晚复习卡（提醒）：日结取今天、3天前、7天前真实学过的公开题型复习卡，合计不超过5行；10 分钟以内，可不做。保护题和模拟卷相关题型不列。')
            if not done:
                for desc, cmd in entries(e, day, draft, t3map, retests):
                    out.append(f'   - {desc}' + (f'：{cmd}' if cmd else ''))
        conditional = midterm_line(day)
        if conditional:
            out.append(conditional)

    out.append('\n## 六、学习状态')
    if live:
        out.append('- 当期教学停点：' + progress)
    else:
        out.append(f"- 已完成：{ct.get('status', '')}")
    out.append(f"- 待验证：{'、'.join(ct.get('pendingValidation') or [])}")
    mp = state.get('teachingModelPolicy', {}).get('mainTeacher', {})
    out.append(f"- 模型约定：GPT/Codex端 {mp.get('model')}·{mp.get('reasoningEffort')}；Claude端见第四节 D1F")
    use = section(text(SYS / '学习记录/个人学习档案.md'), '接下来怎么用', 3)
    if use:
        out.append('\n**以下是教师侧检查点：只在用户提交后核答、反馈时使用。复验和独立题提交前不提醒、不暗示，'
                   '档案原文写“交卷前请用户检查”的，以复验规则为准改到提交后核。**（复验调度与欠账处置：提交前只完整净题，无公式、条件提醒或方法图）')
        out.append(use)
    out.append('- 卡点依据：系统原件/资料/完整卡点表.md、系统原件/学习记录/三方卡点逐项闭环表.md（日结时读；开讲前只筛本项适用条目）')

    out.append('\n## 七、按需必读（用到才读，不一次读完）')
    out.append(TRIGGERS)

    body = '\n'.join(out) + '\n'
    code = hashlib.sha256(body.encode()).hexdigest()[:8]
    need = '、'.join(f for f, _, _ in changed) or '无'
    body += (f'\n## 八、接手报告（必须照做）\n确认码：{code}（只标识本次简报内容，不证明已读或已遵守）\n'
             f'首条回复向用户报告一行：确认码 {code}｜第{day}天｜恢复位置 {cur}｜本会话类型：新会话已读课前必读／固定会话换端仅读简报｜需读改动的规则文件：{need}。'
             '用发送闸门的接手报告模板分别填写本人真实主讲模型、推理强度、会话类型和读完的材料，确认码原样连写。第二行报“闸门：自检通过｜课前成品：有N条／无”（据 发送闸门.py 开课 的输出）。'
             '第三行报“昨日改进：共X条，已落实Y条，未落实Z条”，须先逐条读对应提交和文件核实，未落实的按旧材料上课并告诉用户。用户明确说“开始第N天”的按指定第N天真实未完处接续，不按日期改日号；只说“开始”的接最后真实停点。授课权在另一端或学习记录本身有冲突，先核清再教。\n')
    return body


def check_entries():
    """实际运行当天每项入口命令、核对文件存在，报告结果；只读。"""
    state, ct, cur, day = context()
    if day >= 31:
        print(json.dumps({'passed': True, 'day': day, 'source': '冲刺段方案', 'note': '冲刺段，按冲刺段方案执行'}, ensure_ascii=False, indent=1))
        sys.exit(0)
    view, source = s2(day)
    draft, t3map, retests = day_inputs(day)
    bad = []
    if source != 'S2实时入口':
        bad.append(('S2', source))
    if not section(text(SYS / '方案/教学规则.md'), r'^D1F', 2):
        bad.append(('简报', '教学规则.md 缺 D1F 用户约定节'))
    if not section(text(ROOT / '交接状态.md'), '停点', 2):
        bad.append(('简报', '交接状态.md 缺停点节'))
    missing = [f for f in RULE_FILES if not (ROOT / f).is_file()]
    if missing:
        bad.append(('规则文件缺失', missing))
    if not view.get('events'):
        bad.append(('S2', f'第{day}天没有取到任何事件'))
    for e in view['events']:
        for desc, cmd in entries(e, day, draft, t3map, retests):
            if '须诊断' in desc:
                bad.append((e['id'], desc))
            for path in re.findall(r'(资料/[^\s；：，“”]+\.md)', desc):
                if not (SYS / path).is_file():
                    bad.append((e['id'], f'文件不存在：{path}'))
            if cmd:
                r = subprocess.run([sys.executable, '-B', *cmd.split()], cwd=ROOT, capture_output=True, text=True,
                                   env=ENV)
                if r.returncode != 0:
                    bad.append((e['id'], f'{cmd} 失败：{r.stderr.strip()[-160:]}'))
    print(json.dumps({'passed': not bad, 'day': day, 'source': source, 'problems': bad}, ensure_ascii=False, indent=1))
    sys.exit(0 if not bad else 1)


def arg_after(flag):
    i = sys.argv.index(flag)
    return sys.argv[i + 1] if len(sys.argv) > i + 1 else ''


if __name__ == '__main__':
    argv = sys.argv[1:]
    if '--核入口' in argv:
        check_entries()
    elif '--摘要已更新' in argv or '--复核摘要' in argv or '--用户确认采用' in argv:
        actor = arg_after('--actor')
        if actor not in ('GPT', 'Claude'):
            sys.exit('须写 --actor GPT 或 --actor Claude')
        rest = [a for a in argv if a not in ('--摘要已更新', '--复核摘要', '--用户确认采用', '--actor', actor)]
        if not rest:
            sys.exit('须写说明')
        if '--摘要已更新' in argv:
            summary_updated(actor, rest[0], rest[1:])
        elif '--用户确认采用' in argv:
            if len(rest) < 2:
                sys.exit('须写依据和用户原话')
            review(actor, rest[0], rest[1])
        else:
            review(actor, rest[0])
    else:
        sys.stdout.write(build())
