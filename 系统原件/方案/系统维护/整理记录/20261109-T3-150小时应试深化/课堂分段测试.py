"""T3概念取用的有界实物测试；临时恢复副本用后删除，不写学习账。"""
from pathlib import Path
import copy
import importlib.util
import json
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[4]
RUNTIME = '方案/课堂执行/T3概念课堂.py'


def load(root):
    spec = importlib.util.spec_from_file_location('t3_stage_runtime', root / RUNTIME)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run():
    m = load(ROOT)
    mapping = m.read(m.MAPPING)
    facts = ['学习记录/系统状态.json', '方案/覆盖与容量/逐日执行事件.json',
             '资料/教学备课母本/N1训练与补救/S2实际占用账.json']
    originals = {p: m.sha(m.local(p)) for p in facts}
    originals.update({e['source']: m.sha(m.local(e['source'])) for e in mapping['events']})
    checks = []
    sizes = []

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)

    def rejected(name, action):
        try:
            action()
        except ValueError:
            checks.append(name)
        else:
            raise AssertionError(name + '：未拒绝')

    semantic = {
        ('D02-concept-02', 1): ['h\\ne0', '左右差商', 'k为0', '可导必连续', '图的横轴'],
        ('D02-concept-02', 2): ['x>0', 'v\\ne0', '乘积的两项', '负输入', '端点'],
        ('D02-concept-02', 3): ['h^2', '线性部分', '不能把近似', '少了输入变化dx'],
        ('D02-concept-02', 4): ['u\\ge1>0', '外层导数', '一阶微分形式不变性', '最后代时刻'],
        ('D18-concept-01', 1): ['不额外要求', '不保证唯一', '没有导数为0', '分开的开区间'],
        ('D18-concept-01', 2): ['不作除法', '两个分母', 'G(b)=G(a)', '准确数值'],
        ('D18-concept-02', 1): ['连续的', '误差界', '有限多项式', '不是剩余项等于0'],
        ('D18-concept-02', 2): ['构造的理由', '相邻等值点', '三个按顺序排列', '还差一个内部零点'],
    }
    for e in mapping['events']:
        eid = e['eventId']
        evidence = []
        for n, stage in enumerate(e['stages'], 1):
            card = m.prepare(eid, n, teacher_prepare=True)
            text = card['studentPayload']['text']
            sizes.append({'eventId': eid, 'stage': n, 'studentCharacters': len(text)})
            check(eid + str(n) + '完整数学/条件/图文', all(t in text for t in semantic[eid, n]))
            check(eid + str(n) + '仅一个原接手', text.count(stage['handoffMarker']) == 1)
            check(eid + str(n) + '教师区隔离', not any(t in text for t in ['教师', '核答', '规范答卷', '失败返回']))
            check(eid + str(n) + '实际全文不是来源链接', len(text) > 500 and '\\[' in text)
            check(eid + str(n) + '核答复盘小节框架俱全', all(card['teacherAfterSubmission'].get(k)
                  for k in ['normativeAnswer', 'review', 'summary', 'framework', 'failureReturn', 'preserveCorrectWork']))
            check(eid + str(n) + '完整失败分支', set(card['teacherAfterSubmission']['failureReturn']) ==
                  {'misunderstanding', 'missing', 'slow'})
            check(eid + str(n) + '原分钟共享一次', card['budget']['originalEventMinutes'] == e['originalEventMinutes']
                  and card['budget']['newSlotCreated'] is False and card['budget']['timeSavingClaimed'] is False)
            check(eid + str(n) + '补救未预授容量', card['teacherAfterSubmission']['overrunRoute']['firstCandidateRepairEvent'] ==
                  e['repairEventId'] and '不作为已获容量' in card['teacherAfterSubmission']['overrunRoute']['availability'])
            if n > 1:
                rejected(eid + str(n) + '乱序拒绝', lambda: m.prepare(eid, n))
                broken = copy.deepcopy(evidence)
                broken[-1]['stageCompleted'] = False
                rejected(eid + str(n) + '未完拒绝', lambda: m.prepare(eid, n, {'stageEvidence': broken}))
                broken = copy.deepcopy(evidence)
                broken[-1]['sourceFingerprint'] = '旧来源'
                rejected(eid + str(n) + '旧来源证据拒绝', lambda: m.prepare(eid, n, {'stageEvidence': broken}))
            actual = m.prepare(eid, n, {'stageEvidence': evidence})
            check(eid + str(n) + '按真实顺序取得同全文', actual['studentPayload'] == card['studentPayload'])
            # 下列均为测试夹具，不向任何实际学习账写入。
            evidence.append({'eventId': eid, 'stage': n, 'sourceFingerprint': card['sourceFingerprint'],
                             'stageCompleted': True, 'submissionEvidenceRef': 'TEST-原答',
                             'feedbackEvidenceRef': 'TEST-教师反馈'})
        rejected(eid + '无效序号拒绝', lambda: m.prepare(eid, 0, teacher_prepare=True))
    d02 = m.prepare('D02-concept-02', 1, teacher_prepare=True)
    rejected('返回不绑定原事件拒绝', lambda: m.prepare('D02-concept-02', 1,
             {'currentReturn': {'eventId': '其他事件', 'stage': 1}}, True))
    check('当前正式许可关闭', d02['formalMayDeliver'] is False)
    # 正式启动为唯一授权事实；维护批历史副本的false不能阻断真实启动。
    # 全部在内存替换读取结果，不创建回执，不改变正式状态。
    real_read = m.read
    formal_state = {'formalTeachingStarted': True, 'activeMaintenance': {
        'batch': 'TEST-current-T3', 'overallAccepted': True,
        'formalStartAuthorized': False, 'finalRestoreReceipt': 'TEST-current-receipt.json'}}
    receipt_result = {'batch': 'TEST-current-T3', 'passed': True}
    try:
        m.read = lambda rel: receipt_result
        check('真实正式启动及本批接受正向放行', m.current_formal_permission(formal_state) is True)
        receipt_result = {'batch': 'TEST-previous-T2', 'passed': True}
        check('旧批passed不能放行', m.current_formal_permission(formal_state) is False)
        receipt_result = {'batch': 'TEST-current-T3', 'passed': False}
        check('本批回执未通过不能放行', m.current_formal_permission(formal_state) is False)
        receipt_result = {'batch': 'TEST-current-T3', 'passed': True}
        unstarted = copy.deepcopy(formal_state)
        unstarted['formalTeachingStarted'] = False
        check('准备接受不自动启动正式课', m.current_formal_permission(unstarted) is False)
        unaccepted = copy.deepcopy(formal_state)
        unaccepted['activeMaintenance']['overallAccepted'] = False
        check('正式事实不替代本批接受', m.current_formal_permission(unaccepted) is False)
        no_receipt = copy.deepcopy(formal_state)
        no_receipt['activeMaintenance'].pop('finalRestoreReceipt')
        check('无本批回执字段不能放行', m.current_formal_permission(no_receipt) is False)
        def missing_receipt(rel):
            raise FileNotFoundError('TEST-missing-receipt')
        m.read = missing_receipt
        check('回执实际不存在不能放行', m.current_formal_permission(formal_state) is False)
    finally:
        m.read = real_read
    check('无伪造完成或学习写入', d02['notLearningFacts'] and d02['learningRecordWritten'] is False)
    ledger = m.read('方案/覆盖与容量/逐日执行事件.json')
    check('原446事件8919分钟', len(ledger['events']) == 446 and sum(e['minutes'] for e in ledger['events']) == 8919)
    check('D02原45分四段估计仍45', sum(e['estimateMinutes'] for e in mapping['events'][0]['stages']) == 45)

    # 仅恢复本入口依赖，在不同绝对根实际导入运行，验证图链不回原安装根。
    needed = [RUNTIME, m.MAPPING, facts[0], facts[1]]
    needed += [e['source'] for e in mapping['events']]
    needed += ['资料/图解/教学准备/差商切线与法线.png', '资料/图解/教学准备/中值定理的桥.png']
    with tempfile.TemporaryDirectory(prefix='T3-课堂恢复-', dir=Path(__file__).parent) as tmp:
        restored = Path(tmp).resolve()
        for rel in set(needed):
            target = restored / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, target)
        restored_module = load(restored)
        for eid in ['D02-concept-02', 'D18-concept-01']:
            text = restored_module.prepare(eid, 1, teacher_prepare=True)['studentPayload']['text']
            check(eid + '恢复根实际图链', restored.as_posix() + '/资料/图解/教学准备/' in text)
            check(eid + '图链不回旧根', m.ORIGINAL_ROOT + '资料/图解' not in text)
        changed = restored / mapping['events'][0]['source']
        changed.write_text(changed.read_text(encoding='utf-8') + '\nTEST-source-change\n', encoding='utf-8')
        rejected('恢复副本源字节失配拒绝', lambda: restored_module.prepare('D02-concept-02', 1, teacher_prepare=True))
    check('源正文/事件/学习账字节不变', all(m.sha(m.local(rel)) == digest for rel, digest in originals.items()))
    return {'passed': True, 'checks': len(checks), 'details': checks, 'stages': sizes,
            'notLearningFacts': True, 'temporaryRestoreRemoved': True,
            'scope': '8阶段实际提取、教师隔离、顺序/来源/返回负例、原预算及不同根图链恢复；不证明真实学会或计时。'}


if __name__ == '__main__':
    print(json.dumps(run(), ensure_ascii=False, indent=2))
