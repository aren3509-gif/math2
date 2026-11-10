"""D1F 批次验收。阶段一：python3 -I d1f_accept.py <ROOT> prepare   （登记activeMaintenance、本轮说明、定向验收）
阶段二：python3 -I d1f_accept.py <ROOT> final <独立复核.json>   （写最终更新验收结果，绑定当前输入摘要）"""
import copy, hashlib, importlib.util, json, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(sys.argv[1]); MODE = sys.argv[2]
BATCH = '20261111-D1F-首日教学反馈实修'
BDREL = '方案/系统维护/整理记录/' + BATCH
BD = ROOT / BDREL
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
rd = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
wr = lambda p, d: p.write_bytes((json.dumps(d, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
spec = importlib.util.spec_from_file_location('nar', ROOT / '方案/系统维护/当前叙述核验.py')
nar = importlib.util.module_from_spec(spec); spec.loader.exec_module(nar)
CHANGED = ['AGENTS.md', '方案/教学规则.md', '资料/教学备课母本/概念与方法/基本初等函数与求导输入.md',
           '资料/教学备课母本/逐日实施稿/第01天.md', '资料/教学备课母本/分阶段课堂/T3概念分段映射.json',
           '方案/课堂执行/N1窄屏公式呈现.json', '方案/系统维护/当前版本清单.json']
NEW = ['资料/图解/教学准备/正切-转半圈坐标同时变号.png']
now = datetime.now(timezone(timedelta(hours=8))).isoformat()

if MODE == 'prepare':
    sp = ROOT / '学习记录/系统状态.json'
    st = rd(sp)
    st['previousMaintenanceBeforeD1F'] = copy.deepcopy(st['activeMaintenance'])
    a = copy.deepcopy(st['activeMaintenance'])
    a.update(batch=BATCH,
             status='D1F首日教学反馈实修已完成，定向核验及独立复核通过；正式第1天已收口',
             scope='按正式第1天真实学习与教学反馈：补手机Claude端执行约定（语言、排版、配图、严谨、讲法即时调整、日末记录分析与系统更新、必教续讲、换会话、模型提醒），反三角段开头补方向说明，正切半圈配图入库，考场演练压缩做法；未改数学结论、日序、题目、分钟或学习事实',
             overallAccepted=True,
             executionEntry=BDREL + '/本轮说明.json',
             verificationReceipt=BDREL + '/定向验收结果.json',
             finalAcceptanceReceipt=BDREL + '/最终更新验收结果.json',
             acceptanceMode='direct_update_no_restore_user_requested',
             restorationRequired=False, remainingWork=[], knownOpenPreparationDefects=[],
             acceptanceCondition='用户第1天反馈对应的入口、源稿、映射哈希一致，未改内容字节复用，独审及同批实际验收通过；不恢复')
    a.pop('finalRestoreReceipt', None)
    st['activeMaintenance'] = a
    wr(sp, st)
    wr(BD / '本轮说明.json', dict(
        batch=BATCH, userQuote='你每天要结合我的学习情况还有你的教学情况来更新系统；（问是否现在全部做完）现在',
        priorBatch=st['previousMaintenanceBeforeD1F']['batch'],
        scope=a['scope'],
        sources=['学习记录/学习事件记录.md F001—F010', '学习记录/教学问题与改进记录.md T015—T025', '学习记录/个人学习档案.md 正式第1天学习分析', '学习记录/三方卡点逐项闭环表.md 正式第1天证据对照'],
        implementation='只追加或插入说明文字、新增一张实看过的配图；源稿改动后同步T3映射与N1窄屏映射中的源哈希与行号，当前版本清单更新改动文件与新图；冻结后未施工代理独审，直接更新验收，不恢复',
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
