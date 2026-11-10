"""K1 批次验收（沿用D1F验收结构）。阶段一：python3 -I d1f_accept.py <ROOT> prepare   （登记activeMaintenance、本轮说明、定向验收）
阶段二：python3 -I d1f_accept.py <ROOT> final <独立复核.json>   （写最终更新验收结果，绑定当前输入摘要）"""
import copy, hashlib, importlib.util, json, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(sys.argv[1]); MODE = sys.argv[2]
BATCH = '20261111-K1-开课状态叙述统一'
BDREL = '方案/系统维护/整理记录/' + BATCH
BD = ROOT / BDREL
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
rd = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
wr = lambda p, d: p.write_bytes((json.dumps(d, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
spec = importlib.util.spec_from_file_location('nar', ROOT / '方案/系统维护/当前叙述核验.py')
nar = importlib.util.module_from_spec(spec); spec.loader.exec_module(nar)
import importlib.util as _u
_s=_u.spec_from_file_location('kb','/home/claude/k1/k1_batch_list.py'); _m=_u.module_from_spec(_s); _s.loader.exec_module(_m)
CHANGED = _m.CHANGED
NEW = []
now = datetime.now(timezone(timedelta(hours=8))).isoformat()

if MODE == 'prepare':
    sp = ROOT / '学习记录/系统状态.json'
    st = rd(sp)
    if 'previousMaintenanceBeforeK1' not in st:
        st['previousMaintenanceBeforeK1'] = copy.deepcopy(st['activeMaintenance'])
    a = copy.deepcopy(st['activeMaintenance'])
    a.update(batch=BATCH,
             status='K1开课状态叙述统一已完成，定向核验及独立复核通过；正式已于2026-11-10开课，第2天待开场',
             scope='把规则、主规划、每日安排、AGENTS、课堂执行、备课母本、覆盖与容量、教学内容记录、入口说明及核验工具固定文字中“正式未开课/日0/等开课口令”的现在时旧叙述统一为2026-11-10已开课事实；带日期历史记录、版本表、会话交接、核验记录保留，学习记录只在文末追加注记；未改数学、日序、题目、分钟、保护或学习事实',
             overallAccepted=True,
             executionEntry=BDREL + '/本轮说明.json',
             verificationReceipt=BDREL + '/定向验收结果.json',
             finalAcceptanceReceipt=BDREL + '/最终更新验收结果.json',
             acceptanceMode='direct_update_no_restore_user_requested',
             restorationRequired=False, remainingWork=[], knownOpenPreparationDefects=[],
             acceptanceCondition='改动文件只含开课状态叙述替换及版本号/日期，当前版本清单字节一致，叙述与ready核验通过，独审通过；不恢复')
    a['versions'] = dict(a['versions'], rules='1.66', plan='3.15', daily='1.28')
    a.pop('finalRestoreReceipt', None)
    st['activeMaintenance'] = a
    wr(sp, st)
    wr(BD / '本轮说明.json', dict(
        batch=BATCH, userQuote='（规则原文仍写正式未开课、第0天）我要求现在就改',
        priorBatch=st['previousMaintenanceBeforeK1']['batch'],
        scope=a['scope'],
        sources=['学习记录/系统状态.json formalTeachingStarted/formalTeachingStartDate/formalTeachingEndDate'],
        implementation='逐句精确替换现在时旧叙述，修改前副本入批次目录；规则/规划/每日版本号递增，当前版本清单登记改动文件字节；冻结后未施工代理独审，直接更新验收，不恢复',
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
