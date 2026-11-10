"""Accept the current RF7 installation after independent audit; no restore or archive."""
from pathlib import Path
import datetime
import hashlib
import importlib.util
import json

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).parent
REL = OUT.relative_to(ROOT)


def read(rel):
    return json.loads((ROOT / rel).read_text(encoding='utf-8-sig'))


def write(rel, value):
    (ROOT / rel).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def sha(rel):
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


def load(rel, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def execute():
    state = read('学习记录/系统状态.json')
    active = state['activeMaintenance']
    assert active['batch'] == OUT.name and active['restorationRequired'] is False
    assert active['acceptanceMode'] == 'direct_update_no_restore_user_requested'
    review_rel = REL / 'astra-独立复核.json'
    review = read(review_rel)
    frozen = read(REL / '冻结待独审.json')
    assert review.get('batch') == OUT.name and frozen.get('batch') == OUT.name
    assert review['passed'] and not review.get('remainingIssues'), 'Independent review not passed'
    assert review.get('sourceSHA256') == frozen['sourceSHA256'], 'Independent review scope differs from frozen scope'
    assert review.get('currentVersionManifestSHA256') == frozen['currentVersionManifestSHA256']
    assert sha('方案/系统维护/当前版本清单.json') == frozen['currentVersionManifestSHA256'], 'Current version manifest changed after independent review'
    for rel, expected in review['sourceSHA256'].items():
        assert sha(rel) == expected, 'Current source changed after independent review: ' + rel
    tests = read(REL / '执行入口反例结果.json')
    assert tests['passed'] and tests['configuration'] == 'current RF7 actual files' and not tests['writesRealJournal']
    linked = read(REL / '执行入口最终源联测.json')
    assert linked['passed'] and linked['fixedTaskCount'] == 12 and not linked['writesRealJournal']
    assert linked['tests']['cases'] == tests['count']
    for rel, expected in linked['inputSHA256'].items():
        assert sha(rel) == expected, 'Current execution proof is stale: ' + rel
    verifier = load(REL / '定向核验.py', 'rf7_direct_verification')
    result = verifier.verify(ROOT)
    assert result['passed'], result['errors']
    result.update(independentReview=review_rel.as_posix(), independentReviewSha256=sha(review_rel),
                  executionCases=tests['count'], acceptanceMode=active['acceptanceMode'],
                  restorationPerformed=False, crossSystemDelivery='已取消，不发送')
    write(REL / '定向验收结果.json', result)
    assert state['formalTeachingStarted'] is False and state.get('formalTeachingStartDate') is None
    facts = load('方案/系统维护/当前叙述核验.py', 'rf7_direct_narrative')
    previous_completed = state.get('lastCompletedMaintenance')
    try:
        active.update(overallAccepted=True, remainingWork=[], knownOpenPreparationDefects=[],
                      status='RF7重点完整复练已直接更新；材料、容量、执行、新旧隔离及独立复核通过；本批不恢复')
        active['knownExecutionLimits'] = [
            '固定完整复练保障准备材料及默认足额位置，不是已掌握或任意失败都能在150小时内全部完成的保证',
            'D30共享仅1分钟；旧25/40分钟返回均无默认足额位置，须另获真实容量才允许置换',
            '24个不同完整原问范围不等于全部190细类均完成独立保持；个人实际速度和保持迁移待正式真实作答']
        state.update(mode='准备已直接更新并复核；正式未开课', phase='preparation_ready')
        write('学习记录/系统状态.json', state)
        facts.sync(ROOT)
        receipt = dict(batch=OUT.name, passed=True, acceptanceMode=active['acceptanceMode'],
            restorationPerformed=False, archiveCreated=False,
            archiveMeaning='未新建恢复交接包；修改前原文快照只作追溯保留',
            receiptMeaning='本批唯一最终更新验收；不使用历史恢复回执',
            acceptedInputDigest=facts.input_digest(ROOT), verificationSha256=sha(REL / '定向验收结果.json'),
            independentReview=review_rel.as_posix(), independentReviewSha256=sha(review_rel),
            completedAt=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
            totalMinutes=result['totalMinutes'], maximumMinutes=9000,
            fixedFullPracticeCount=result['fixedFullPracticeCount'],
            distinctFullRetestRanges=result['distinctFullRetestRanges'],
            formalStarted=False, notLearningEvidence=True, currentVersionOnly=True,
            historicalVersionsAreExecutionFallback=False)
        write(REL / '最终更新验收结果.json', receipt)
        ready = facts.check(ROOT, ready=True)
        assert ready['passed'], ready['errors']
        final = verifier.verify(ROOT)
        assert final['passed'], final['errors']
        print(json.dumps(dict(passed=True, batch=OUT.name, directUpdate=True, restored=False,
                              ready=True, totalMinutes=result['totalMinutes'], executionCases=tests['count']), ensure_ascii=False))
    except Exception:
        state = read('学习记录/系统状态.json')
        state['activeMaintenance'].update(overallAccepted=False, status='RF7直接更新验收尚未通过，不使用旧版本放行',
            remainingWork=['修复当前直接更新验收失败，再核当前源；用户已取消恢复，不运行恢复或自动回退'])
        if previous_completed is not None:
            state['lastCompletedMaintenance'] = previous_completed
        state.update(phase='preparation_revision', mode='RF7当前源验收待修；正式未开课')
        write('学习记录/系统状态.json', state)
        facts.sync(ROOT)
        write(REL / '最终更新验收结果.json', dict(batch=OUT.name, passed=False,
              acceptanceMode='direct_update_no_restore_user_requested', restorationPerformed=False))
        raise


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    execute()
