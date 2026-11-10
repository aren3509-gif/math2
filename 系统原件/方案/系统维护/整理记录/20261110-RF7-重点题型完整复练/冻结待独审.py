"""Freeze changed current preparation for independent audit; never accepts preparation."""
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).parent
REL = OUT.relative_to(ROOT)


def read(rel):
    return json.loads((ROOT / rel).read_text(encoding='utf-8-sig'))


def sha(rel):
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()


def write(rel, value):
    (ROOT / rel).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


spec = importlib.util.spec_from_file_location('rf7_freeze_facts', ROOT / '方案/系统维护/当前叙述核验.py')
facts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(facts)
facts.sync(ROOT)
manifest = read('方案/系统维护/当前版本清单.json')
original = read(REL / '修改前快照索引.json')
paths = set(manifest['preparationFiles'])
paths.update(['方案/课堂执行/RF7完整复练.py', '方案/课堂执行/RF7重点完整复练与课堂执行.md'])
paths.add('方案/覆盖与容量/全量真题覆盖规划.md')
paths.update(f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md' for day in range(1, 31))
training = read('资料/教学备课母本/N1训练与补救/训练执行索引.json')
for row in training['retests']:
    if row.get('RF7FullPractice'):
        paths.update([row['cleanDelivery'], row['teacherAnswer']])
paths.update((REL / name).as_posix() for name in ('定向核验.py', '直接更新与验收.py', '冻结待独审.py',
    'rf7-execution-tests.py', '当前源联测.py'))
paths -= {'学习记录/系统状态.json', '方案/系统维护/当前版本清单.json'}
state = read('学习记录/系统状态.json')
previous_prefix = '方案/系统维护/整理记录/' + state['previousMaintenanceBeforeRF7']['batch'] + '/'
reused_evidence = dict(manifest.get('reusedEvidenceFiles', {}))
for rel in list(paths):
    if rel.startswith(previous_prefix):
        paths.remove(rel)
        if rel.endswith(('本轮实质验据.json', 'astra-审查.json', 'astra-审查.md')):
            reused_evidence[rel] = sha(rel)
# Historical recovery/build/test programs remain traceable in their old batch,
# but are not current executable preparation. Reuse only immutable review evidence.
all_sources = paths | set(reused_evidence)
for rel in all_sources:
    assert (ROOT / rel).is_file(), rel
changed = {p: sha(p) for p in sorted(all_sources) if original.get(p) != sha(p)}
unchanged = {p: original[p] for p in sorted(all_sources) if p in original and original[p] == sha(p)}
assert state['activeMaintenance']['batch'] == OUT.name and not state['formalTeachingStarted']
manifest.update(currentBatch=OUT.name, previousAcceptedBatch=state['previousMaintenanceBeforeRF7']['batch'],
                versions=facts.actual_versions(ROOT), noAutomaticHistoricalFallback=True,
                auditEvidenceBoundary='RF7所有当前变化按本批内容与运行独审；旧匹配字节的实质数学证据复用；正式权限只读activeMaintenance同批回执')
manifest['preparationFiles'] = {p: sha(p) for p in sorted(paths)}
manifest['reusedEvidenceFiles'] = {p: sha(p) for p in sorted(reused_evidence)}
manifest['reusedEvidenceRole'] = '历史已验内容的只读证据；不授当前验收，不是当前教学或维护执行入口'
write('方案/系统维护/当前版本清单.json', manifest)
facts.sync(ROOT)
current = facts.check(ROOT)
assert current['passed'], current
test = read(REL / '执行入口反例结果.json')
assert test['passed'] and test['configuration'] == 'current RF7 actual files' and not test['writesRealJournal']
linked = read(REL / '执行入口最终源联测.json')
assert linked['passed'] and linked['fixedTaskCount'] == 12 and not linked['writesRealJournal']
assert linked['tests']['cases'] == test['count']
assert {p['eventId'] for p in linked['preparedFixedTasks']} == {
    r['eventId'] for r in training['retests'] if r.get('RF7FullPractice')}
for rel, expected in linked['inputSHA256'].items():
    assert sha(rel) == expected, 'Execution proof source changed: ' + rel
write(REL / '冻结待独审.json', dict(batch=OUT.name, status='frozen_pending_independent_review',
    sourceSHA256={p: sha(p) for p in sorted(all_sources)}, changedFiles=changed, unchangedEvidenceFiles=unchanged,
    currentPreparationFiles=sorted(paths), reusedHistoricalEvidenceFiles=sorted(reused_evidence),
    currentVersionManifestSHA256=sha('方案/系统维护/当前版本清单.json'),
    priorEvidence='方案/系统维护/整理记录/20261109-EV6-教学训练与验收实修/本轮实质验据.json',
    overallAccepted=False, formalTeachingStarted=False,
    reviewModel=state['activeMaintenance']['independentReviewModel'],
    reviewReasoningEffort=state['activeMaintenance']['independentReviewReasoningEffort'],
    scope='十二完整复练24MD与全部输出、重点选取合理性、2024Q09前移后的具体秩证明、原题/必要教学保留、8982容量真实取舍与全部受影响位置及失败分支、同一账取题/发送/批改/续做、直接更新验收及唯一当前版本；用户取消恢复，旧相同字节数学复用证据不重复全审'))
print(json.dumps(dict(frozen=True, changed=len(changed), unchangedEvidence=len(unchanged),
                      tests=test['count'], accepted=False), ensure_ascii=False))
