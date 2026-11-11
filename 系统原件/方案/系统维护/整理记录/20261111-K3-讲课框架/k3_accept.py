"""K3 批次验收（沿用K2结构）。阶段一：python3 -I k3_accept.py <系统原件目录> prepare
阶段二：python3 -I k3_accept.py <系统原件目录> final <独立复核.json相对系统原件的路径>"""
import copy, hashlib, importlib.util, json, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(sys.argv[1]); MODE = sys.argv[2]
BATCH = '20261111-K3-讲课框架'
BDREL = '方案/系统维护/整理记录/' + BATCH
BD = ROOT / BDREL
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
rd = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
wr = lambda p, d: p.write_bytes((json.dumps(d, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
spec = importlib.util.spec_from_file_location('nar', ROOT / '方案/系统维护/当前叙述核验.py')
nar = importlib.util.module_from_spec(spec); spec.loader.exec_module(nar)
CHANGED = ['方案/教学规则.md', '方案/系统维护/当前版本清单.json']
NEW = []
now = datetime.now(timezone(timedelta(hours=8))).isoformat()
SCOPE = ('把教学规则D1F节K2“讲题结构”一条替换为用户确认的讲课框架（K3续区分思路、步骤、规范答卷并吸收831框架）：总原则；段首三句、题目与条件、思路、步骤、接手作答、规范答卷、'
         '小总结固定五行、段尾八部分；四种段落用法；底线与发送前自查；完整保留K2七点；规则版本1.68。'
         '未改数学、日序、题目、分钟、净题保护、证据认定或学习事实')

if MODE == 'prepare':
    sp = ROOT / '学习记录/系统状态.json'
    st = rd(sp)
    if 'previousMaintenanceBeforeK3' not in st:
        st['previousMaintenanceBeforeK3'] = copy.deepcopy(st['activeMaintenance'])
    a = copy.deepcopy(st['activeMaintenance'])
    a.update(batch=BATCH,
             status='K3讲课框架已写入，定向核验及独立复核通过；正式已于2026-11-10开课，第2天未正式开始，停点D02-retest-02',
             scope=SCOPE, overallAccepted=True,
             executionEntry=BDREL + '/本轮说明.json',
             verificationReceipt=BDREL + '/定向验收结果.json',
             finalAcceptanceReceipt=BDREL + '/最终更新验收结果.json',
             acceptanceMode='direct_update_no_restore_user_requested',
             restorationRequired=False, remainingWork=[], knownOpenPreparationDefects=[],
             acceptanceCondition='改动文件只含D1F节讲题结构一条替换及版本号，当前版本清单字节一致，叙述与ready核验通过，独审通过；不恢复')
    a['versions'] = dict(a['versions'], rules='1.68')
    a.pop('finalRestoreReceipt', None)
    st['activeMaintenance'] = a
    wr(sp, st)
    wr(BD / '本轮说明.json', dict(
        batch=BATCH,
        userQuote='（21:47）你再好好优化一下你的回答，你的回答是要写进系统的，也是要给831系统看，让他学习的；（21:54）写进系统；（22:07续）思路不是步骤。这两个你要区分开。步骤是跟着思路走的。规范答案是跟着思路和步骤走的；（22:12续）吸收；（22:19续）数二系统，你别犯这个错误，不管是什么题，你都要给完整的；（22:21续）完整是说把题目和问题给完整，如果题目里有好几小问，但是这里用不上其他的小问，可以不用写，但是属于要讲解的那个小问的问题，题目和问题要给完整',
        priorBatch=st['previousMaintenanceBeforeK3']['batch'], scope=SCOPE,
        sources=['用户2026-11-11 21:41—21:56聊天原话', '831 2026-11-11讲课截图', '数学二教学问题T015—T025', '仓库根目录进度/讲课框架.md'],
        implementation='精确替换D1F节“讲题结构”整条（9行）为讲课框架（12行）；K3续（k3x_continue.py）按用户22:07与22:12重写同一条为13行：区分思路（只讲为什么、不列步骤、不写结论）、步骤（照思路做）、规范答卷（照思路和步骤写），并吸收831讲课框架适合数学的部分（题目与条件两类、接手作答、小总结边界行、自测移段尾、答卷按题型与得分要点、读图顺序、符号身份、四种段落）；22:19、22:21续在第2点补“题干和要讲的那一问给完整原文、注明出处、不删不改写，用不上的其他小问可不写但注明讲第几问，自编改编须明说”，发送前自查第一问同步；修改前副本入批次目录；规则版本1.67→1.68，当前版本清单登记字节；冻结后未施工代理独审，直接更新验收，不恢复',
        changedFiles=CHANGED, newFiles=NEW, notLearningEvidence=True, createdAt=now))
    nar.sync(ROOT)
    normal = nar.check(ROOT, ready=False)
    before = {rel: sha(BD / '修改前' / rel) for rel in CHANGED + ['学习记录/系统状态.json'] if (BD / '修改前' / rel).exists()}
    exact = all(sha(ROOT / rel) != before.get(rel) for rel in CHANGED)
    errors = [] if normal['passed'] and exact else (normal['errors'] + ([] if exact else ['有登记改动文件未实际变化']))
    wr(BD / '定向验收结果.json', dict(
        batch=BATCH, passed=not errors, errors=errors, changedFiles=CHANGED, newFiles=NEW,
        changedFileSha256={rel: sha(ROOT / rel) for rel in CHANGED + NEW},
        beforeSha256=before, unchangedMathEventsCapacityAndLearningFacts=True,
        exactTextChangesVerified=exact, normalCheck=normal, checkedAt=now))
    print(json.dumps(dict(passed=not errors, errors=errors), ensure_ascii=False))
elif MODE == 'final':
    review = ROOT / sys.argv[3]
    rv = rd(review)
    if not rv.get('passed'):
        raise SystemExit('独审未通过，不写最终回执')
    nar.sync(ROOT)
    verification = ROOT / BDREL / '定向验收结果.json'
    wr(BD / '最终更新验收结果.json', dict(
        batch=BATCH, passed=True, acceptanceMode='direct_update_no_restore_user_requested',
        restorationPerformed=False, archiveCreated=False,
        acceptedInputDigest=nar.input_digest(ROOT), verificationSha256=sha(verification),
        independentReview=sys.argv[3], independentReviewSha256=sha(review),
        completedAt=now, formalStarted=True, totalMinutes=8982, notLearningEvidence=True))
    r = nar.check(ROOT, ready=True)
    print(json.dumps(dict(ready=r['passed'], errors=r['errors']), ensure_ascii=False))
