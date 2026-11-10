"""T4当前13段实际取用及数学/来源/保护测试；含原T3八段，不写学习账。"""
from pathlib import Path
import copy
import hashlib
import importlib.util
import json
import re
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
RUNTIME = '方案/课堂执行/T3概念课堂.py'


def load(root):
    spec = importlib.util.spec_from_file_location('t4_body_runtime', Path(root) / RUNTIME)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run(root=ROOT):
    root = Path(root).resolve()
    m = load(root)
    mapping = m.read(m.MAPPING)
    checks, sizes = [], []

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)

    def rejected(name, action):
        try:
            action()
        except (ValueError, FileNotFoundError):
            checks.append(name)
        else:
            raise AssertionError(name + '：未拒绝')

    semantic = {
        ('D02-concept-02', 1): ['原来', '改变后', '先让h非零', '割线斜率', '斜率乘积为−1', '附近输出减点上输出', '左右差商', 'k为0'],
        ('D02-concept-02', 2): ['x>0', 'v\\ne0', '乘积的两项', '负输入', '端点'],
        ('D02-concept-02', 3): ['h^2', '线性部分', '不能把近似', '少了输入变化dx'],
        ('D02-concept-02', 4): ['u\\ge1>0', '外层导数', '一阶微分形式不变性', '最后代时刻'],
        ('D18-concept-01', 1): ['不额外要求', '不保证唯一', '没有导数为0', '分开的开区间'],
        ('D18-concept-01', 2): ['不作除法', '两个分母', 'G(b)=G(a)', '准确数值'],
        ('D18-concept-02', 1): ['连续的', '误差界', '有限多项式', '不是剩余项等于0'],
        ('D18-concept-02', 2): ['构造的理由', '相邻等值点', '三个按顺序排列', '还差一个内部零点'],
        ('D02-concept-01', 1): ['固定的指数', '既约分数', '奇次实根', 'ln的输入', '0却不能继续交给ln', '反函数记号不表示取倒数'],
        ('D02-concept-01', 2): ['终点横坐标', '纵坐标', '四分之一圈', '对每个允许输入', 'cos x=0', 'sin(2x)'],
        ('D02-concept-01', 3): ['多个答案', '唯一的角', '不是', 'arccos', 'operatorname{arccot}', '范围端点'],
        ('D01-concept-03', 1): ['这个整体就叫', '左边的一行和右边的一列', '相乘前的两个括号', '对任意输入都成立', '第2、3行', '乘回'],
        ('D01-concept-03', 2): ['cI', '同一个输入列', '主对角线下方全为0', '互为相反数', 'a_{ii}=-a_{ii}', 'H(t)'],
    }
    expected_minutes = {'D02-concept-01': [16, 12, 12], 'D01-concept-03': [25, 20],
                        'D02-concept-02': [16, 12, 8, 12]}
    source_paths = {e['source'] for e in mapping['events']}
    source_paths.update(x['path'] for e in mapping['events'] for x in e.get('additionalSources', []))
    protected = ['学习记录/系统状态.json', '学习记录/学习事件记录.md',
                 '方案/覆盖与容量/逐日执行事件.json', '资料/教学备课母本/N1训练与补救/S2实际占用账.json']
    originals = {rel: m.sha(root / rel) for rel in source_paths | set(protected)}
    for event in mapping['events']:
        eid = event['eventId']
        history = []
        if eid in expected_minutes:
            check(eid + '真实分段共享预算', [s['estimateMinutes'] for s in event['stages']] == expected_minutes[eid]
                  and sum(expected_minutes[eid]) == event['originalEventMinutes'])
        for number, stage in enumerate(event['stages'], 1):
            tag = eid + '/' + str(number)
            card = m.prepare(eid, number, teacher_prepare=True)
            payload = card['studentPayload']['text']
            sizes.append({'eventId': eid, 'stage': number, 'characters': len(payload)})
            check(tag + '完整因果/条件/对象', all(term in payload for term in semantic[eid, number]))
            check(tag + '只到一组接手停止', payload.count(stage['handoffMarker']) == 1
                  and payload.rstrip().split('\n\n')[-1].startswith(stage['handoffMarker']))
            check(tag + '教师核答框架不在学生负载', not any(s in payload for s in ['教师', '规范答卷', '失败返回', '教师核答']))
            check(tag + '实际完整正文', len(payload) > 500 and '\\[' in payload)
            after = card['teacherAfterSubmission']
            check(tag + '同序答卷/复盘/小节/框架俱全', all(after.get(k) for k in ['normativeAnswer', 'review', 'summary', 'framework']))
            for kind, math_text in [('学生正文', payload), ('规范答卷', after['normativeAnswer'])]:
                check(tag + kind + '无数学转义控制字符', not any(ord(c) < 32 and c not in '\r\n\t' for c in math_text))
                check(tag + kind + '数学定界与矩阵环境成对',
                      math_text.count(r'\[') == math_text.count(r'\]')
                      and math_text.count(r'\(') == math_text.count(r'\)')
                      and math_text.count(r'\begin{pmatrix}') == math_text.count(r'\end{pmatrix}'))
            check(tag + '失败分支及正确部分保留', set(after['failureReturn']) == {'misunderstanding', 'missing', 'slow'}
                  and bool(after['preserveCorrectWork']))
            check(tag + '预算未新建未省时', card['budget']['originalEventMinutes'] == event['originalEventMinutes']
                  and card['budget']['newSlotCreated'] is False and card['budget']['timeSavingClaimed'] is False)
            check(tag + '未正式仍不授交付', card['formalMayDeliver'] is False
                  and card['notLearningFacts'] and card['learningRecordWritten'] is False)
            for link in re.findall(r'!\[[^\]]*\]\(([^\n]+?)\)', payload):
                check(tag + '当前根实际图链', Path(link).is_file() and Path(link).is_relative_to(root))
            if number > 1:
                rejected(tag + '缺前段真实证据拒绝', lambda: m.prepare(eid, number))
                for field, value in [('stageCompleted', False), ('sourceFingerprint', 'TEST-old-source'),
                                     ('submissionEvidenceRef', ''), ('feedbackEvidenceRef', '')]:
                    broken = copy.deepcopy(history)
                    broken[-1][field] = value
                    rejected(tag + field + '无效拒绝', lambda broken=broken: m.prepare(eid, number, {'stageEvidence': broken}))
                duplicate = history + [copy.deepcopy(history[-1])]
                rejected(tag + '重复前段证据拒绝', lambda: m.prepare(eid, number, {'stageEvidence': duplicate}))
            actual = m.prepare(eid, number, {'stageEvidence': history})
            check(tag + '顺序取用与备课正文一致', actual['studentPayload'] == card['studentPayload'])
            history.append(dict(eventId=eid, stage=number, sourceFingerprint=card['sourceFingerprint'],
                                stageCompleted=True, submissionEvidenceRef='TEST-真实原答位置', feedbackEvidenceRef='TEST-反馈位置'))
        rejected(eid + '非法序号拒绝', lambda: m.prepare(eid, 0, teacher_prepare=True))
    check('全13段含原八段全部覆盖', len(sizes) == 13 and len(semantic) == 13)
    matrix = m.prepare('D01-concept-03', 1, teacher_prepare=True)
    check('矩阵首段没有全A答案或后续B变式', 'A=\\begin{pmatrix}1&1&1' not in matrix['studentPayload']['text']
          and '自编小变式' not in matrix['studentPayload']['text'])
    check('认可正文只引用而未复制重写', len(matrix['sources']) == 3 and matrix['currentStageSource'].endswith('T4矩阵概念接手.md'))
    matrix_answer = matrix['teacherAfterSubmission']['normativeAnswer']
    check('第三行乘回用同一aligned整式分行且保留零项与末式',
          r'\begin{aligned}' in matrix_answer and r'&=0x_1+x_2-x_3\\' in matrix_answer
          and r'&=x_2-x_3.' in matrix_answer and r'\end{aligned}' in matrix_answer)
    periodic_answer = m.prepare('D02-concept-01', 2, teacher_prepare=True)['teacherAfterSubmission']['normativeAnswer']
    inverse_answer = m.prepare('D02-concept-01', 3, teacher_prepare=True)['teacherAfterSubmission']['normativeAnswer']
    check('新周期规范式完整LaTex读回', r'\sin\bigl(2(x+\pi)\bigr)=\sin(2x+2\pi)=\sin(2x)' in periodic_answer)
    check('新反三角区间横线分式及边界读回', r'\left[-\frac12,\frac12\right]' in inverse_answer
          and r'\left[-\frac\pi2,\frac\pi2\right]' in inverse_answer and r'x=\pm\frac12' in inverse_answer)
    real_read = m.read
    formal = {'formalTeachingStarted': True, 'activeMaintenance': {'batch': 'TEST-T4', 'overallAccepted': True,
              'finalRestoreReceipt': 'TEST-receipt'}}
    try:
        m.read = lambda _: {'passed': True, 'batch': 'TEST-T4'}
        check('真实启动及同批passed正向许可', m.current_formal_permission(formal))
        m.read = lambda _: {'passed': True, 'batch': 'TEST-old'}
        check('旧批passed不授正式许可', not m.current_formal_permission(formal))
        m.read = lambda _: {'passed': False, 'batch': 'TEST-T4'}
        check('未通过不授正式许可', not m.current_formal_permission(formal))
        m.read = lambda _: {'passed': True, 'batch': 'TEST-T4'}
        unstarted = copy.deepcopy(formal)
        unstarted['formalTeachingStarted'] = False
        check('准备接受不自动开课', not m.current_formal_permission(unstarted))
    finally:
        m.read = real_read
    needed = {RUNTIME, m.MAPPING, '学习记录/系统状态.json', '方案/覆盖与容量/逐日执行事件.json'} | source_paths
    image_paths = set()
    for row in sizes:
        payload = m.prepare(row['eventId'], row['stage'], teacher_prepare=True)['studentPayload']['text']
        image_paths.update(Path(p).relative_to(root).as_posix() for p in re.findall(r'!\[[^\]]*\]\(([^\n]+?)\)', payload))
    needed |= image_paths
    with tempfile.TemporaryDirectory(prefix='T4-正文恢复-', dir=Path(__file__).parent) as temp:
        restored = Path(temp).resolve()
        for rel in needed:
            target = restored / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / rel, target)
        recovered = load(restored)
        for event in mapping['events']:
            for number in range(1, len(event['stages']) + 1):
                payload = recovered.prepare(event['eventId'], number, teacher_prepare=True)['studentPayload']['text']
                check(event['eventId'] + str(number) + '换根可运行且图链不回原根',
                      all(Path(p).is_relative_to(restored) for p in re.findall(r'!\[[^\]]*\]\(([^\n]+?)\)', payload)))
        for event in mapping['events']:
            for rel in [event['source']] + [x['path'] for x in event.get('additionalSources', [])]:
                path = restored / rel
                original = path.read_bytes()
                path.write_bytes(original + b'\nTEST-source-drift\n')
                rejected(event['eventId'] + '每一数学来源变更拒绝:' + rel,
                         lambda eid=event['eventId']: recovered.prepare(eid, 1, teacher_prepare=True))
                path.write_bytes(original)
        image = restored / sorted(image_paths)[0]
        image.unlink()
        # 搜索真正用到此图的阶段；其完整正文资源解析必须拒绝。
        for row in sizes:
            source_payload = m.prepare(row['eventId'], row['stage'], teacher_prepare=True)['studentPayload']['text']
            if sorted(image_paths)[0] in source_payload:
                rejected('当前正文图缺失拒绝', lambda: recovered.prepare(row['eventId'], row['stage'], teacher_prepare=True))
                break
    check('源正文/事件/正式状态/学习账无写入', all(m.sha(root / rel) == digest for rel, digest in originals.items()))
    return {'passed': True, 'checks': len(checks), 'details': checks, 'stages': sizes,
            'oldStagesCovered': 8, 'newStagesCovered': 5, 'temporaryRestoreRemoved': True,
            'studentRecordsWritten': False, 'sourceSHA256': {p: m.sha(root / p) for p in sorted(source_paths)}}


if __name__ == '__main__':
    import argparse
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps(run(args.root), ensure_ascii=False, indent=2))
