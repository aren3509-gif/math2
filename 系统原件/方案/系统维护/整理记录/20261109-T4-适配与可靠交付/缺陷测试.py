"""T4首日事实及Windows数学Unicode的根因回归；夹具均在临时根。"""
from pathlib import Path
import ast
import copy
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
NARRATIVE = '方案/系统维护/当前叙述核验.py'
CLI_FILES = ['方案/课堂执行/T3概念课堂.py', '方案/课堂执行/T1课堂任务.py',
             '方案/课堂执行/T3原题路线.py', '资料/教学备课母本/N1训练与补救/S2训练执行.py',
             '方案/课堂执行/N1公式呈现取用.py', '方案/课堂执行/N1发送负载核验.py']


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(root=ROOT):
    ROOT = Path(root).resolve()
    HERE = ROOT / '方案/系统维护/整理记录/20261109-T4-适配与可靠交付'
    checks = []

    def check(name, result):
        if not result:
            raise AssertionError(name)
        checks.append(name)

    def read(path):
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))

    def write(path, data):
        Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    m = load('t4_narrative_test', ROOT / NARRATIVE)
    check('当前首日MD及JSON与真实源一致', m.check_first_day(ROOT)['passed'])
    facts = m.first_day_facts(ROOT)
    events = read(ROOT / '方案/覆盖与容量/逐日执行事件.json')['events']
    check('首日分钟由当前day1全部事件求和', facts['minutes'] == sum(e['minutes'] for e in events if e['day'] == 1))
    state = read(ROOT / '学习记录/系统状态.json')
    check('停点实际取state而非旧评课正文', facts['lastEvidence'] == state['currentTask']['lastEvidence'])
    check('全部C/E原答帮助证据保留索引', facts['sessionEvidenceIds'] == [x['id'] for x in state['sessionEvidence']]
          and facts['interactionEvidenceIds'] == [x['id'] for x in state['teachingInteractionEvents']])
    before = read(HERE / '修改前/方案/课堂执行/课前证据复用与正式首日接续.json')
    after = read(ROOT / m.FIRST_DAY_JSON)
    check('旧reuse动作及帮助边界逐项原样保留', after['reuse'][:len(before['reuse'])] == before['reuse'])
    check('试课不抵扣且formalStartExecution兼容', after['baseline']['trialCreditMinutes'] == 0
          and after['baseline']['trialAllowsSkipping'] is False
          and state['currentTask']['formalStartExecution'] == m.FIRST_DAY_JSON)
    protected = ['学习记录/学习事件记录.md', '学习记录/个人学习档案.md',
                 '资料/教学备课母本/N1训练与补救/S2实际占用账.json']
    original_sha = {rel: hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() for rel in protected}

    needed = [m.FIRST_DAY_MD, m.FIRST_DAY_JSON, m.CONFIG, '学习记录/系统状态.json',
              '学习记录/学习事件记录.md', '方案/覆盖与容量/逐日执行事件.json',
              '资料/教学备课母本/概念与方法/考纲子项对应.json']
    with tempfile.TemporaryDirectory(prefix='T4-缺陷夹具-', dir=HERE) as temp:
        fixture = Path(temp)
        for rel in needed:
            target = fixture / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, target)
        base = {rel: (fixture / rel).read_bytes() for rel in needed}

        def reset():
            for rel, data in base.items():
                (fixture / rel).write_bytes(data)

        def rejected(name, mutation):
            reset()
            mutation()
            check(name, not m.check_first_day(fixture)['passed'])

        def edit_json(rel, action):
            data = read(fixture / rel)
            action(data)
            write(fixture / rel, data)

        def edit_md(old, new):
            path = fixture / m.FIRST_DAY_MD
            text = path.read_text(encoding='utf-8')
            assert old in text
            path.write_text(text.replace(old, new), encoding='utf-8')

        rejected('注入旧JSON235分钟被拒绝', lambda: edit_json(m.FIRST_DAY_JSON, lambda d: d['baseline'].update(minutes=235)))
        rejected('注入旧MD235分钟被拒绝', lambda: edit_md('首日完整准备基准为' + str(facts['minutes']), '首日完整准备基准为235'))
        rejected('注入旧JSON E013停点被拒绝', lambda: edit_json(m.FIRST_DAY_JSON,
                 lambda d: d.update(resumeTrial='当前只评课并审查应试安排，停在E013，未进入奇偶性。')))
        rejected('注入旧MD E013停点被拒绝', lambda: edit_md(facts['stop'], '试课暂停于E013；当前仅有界性评课。'))
        rejected('漏列E017证据索引被拒绝', lambda: edit_json(m.FIRST_DAY_JSON,
                 lambda d: d['sourceEvidenceIds']['teachingInteractionEvents'].pop()))
        rejected('basis退回E001至E013被拒绝', lambda: edit_json(m.FIRST_DAY_JSON,
                 lambda d: d.update(basis='C01—C06、E001—E013；不重置历史。')))
        rejected('state截短E证据但实际全文存在时被拒绝', lambda: edit_json('学习记录/系统状态.json',
                 lambda d: d['teachingInteractionEvents'].pop()))
        rejected('C证据丢失中间原答被拒绝', lambda: edit_json('学习记录/系统状态.json',
                 lambda d: d['sessionEvidence'].pop(2)))
        rejected('只改state停点至E013被拒绝', lambda: edit_json('学习记录/系统状态.json',
                 lambda d: d['currentTask'].update(lastEvidence='E013')))
        rejected('重启试课抵扣正式分钟被拒绝', lambda: edit_json(m.FIRST_DAY_JSON,
                 lambda d: d['baseline'].update(trialCreditMinutes=20, trialAllowsSkipping=True)))
        def colluding_template():
            edit_md(facts['budget'], '首日完整准备基准为235分钟。')
            def corrupt(data):
                next(b for b in data['documents'][m.FIRST_DAY_MD] if b['name'] == 'formal-firstday-budget')['template'] = '首日完整准备基准为235分钟。'
            edit_json(m.CONFIG, corrupt)
        rejected('MD与绑定同改旧235仍被真实事件拒绝', colluding_template)
        rejected('FACT段正确但额外插入旧完整基准也拒绝', lambda: edit_md('## 预算与当前断点',
                 '## 预算与当前断点\n\n首日完整准备基准仍为235分钟。'))
        rejected('FACT停点正确但额外旧E013声明也拒绝', lambda: edit_md('## 预算与当前断点',
                 '## 预算与当前断点\n\n试课暂停于E013。'))
        reset()
        ledger = read(fixture / '方案/覆盖与容量/逐日执行事件.json')
        next(e for e in ledger['events'] if e['day'] == 1)['minutes'] += 1
        write(fixture / '方案/覆盖与容量/逐日执行事件.json', ledger)
        check('真实事件变化未同步镜像会失败', not m.check_first_day(fixture)['passed'])
        current = read(fixture / m.FIRST_DAY_JSON)
        write(fixture / m.FIRST_DAY_JSON, m.first_day_json_view(fixture, current))
        config = read(fixture / m.CONFIG)
        text = (fixture / m.FIRST_DAY_MD).read_text(encoding='utf-8')
        for block in config['documents'][m.FIRST_DAY_MD]:
            name = block['name']
            pattern = rf'<!-- FACT:{re.escape(name)} -->.*?<!-- /FACT:{re.escape(name)} -->'
            value = f"<!-- FACT:{name} -->\n{m.render(block['template'], fixture, config)}\n<!-- /FACT:{name} -->"
            text = re.sub(pattern, lambda _: value, text, flags=re.S)
        (fixture / m.FIRST_DAY_MD).write_text(text, encoding='utf-8')
        check('事件变化后动态生成新预算而非硬编码290', m.first_day_facts(fixture)['minutes'] == facts['minutes'] + 1
              and m.check_first_day(fixture)['passed'])

        # 准备摘要的生命周期：仅保留本缺陷所需真实依赖，避免复制无关历史归档。
        reset()
        for rel in [NARRATIVE, '方案/系统维护/当前预算视图.py', '方案/覆盖与容量/容量计算.json',
                    '方案/教学规则.md', '方案/30天带学规划.md', '方案/每日教学安排.md',
                    '资料/教学备课母本/N1训练与补救/S2容量资源.json']:
            target = fixture / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, target)
        config = read(fixture / m.CONFIG)
        config.update(documents={m.FIRST_DAY_MD: config['documents'][m.FIRST_DAY_MD]},
                      currentEntryFiles=[m.FIRST_DAY_MD], reviewedNarrativeFiles=[], scanRoots=[], sourceFiles=[])
        write(fixture / m.CONFIG, config)
        m.sync(fixture)
        accepted_digest = m.input_digest(fixture)
        learning_state = read(fixture / '学习记录/系统状态.json')
        learning_state['formalTeachingStarted'] = True
        learning_state['formalTeachingStartDate'] = 'TEST-2026-11-09'
        learning_state['formalTeachingEndDate'] = 'TEST-2026-12-08'
        learning_state['trialPaused'] = False
        learning_state['dailyRecords']['enteredNaturalDay'] = 1
        learning_state['currentTask'].update(lastEvidence='TEST-FORMAL-D01', currentTopic='TEST-正式函数任务',
                                             nextAction='TEST-从真实已完成处进入下一完整段')
        write(fixture / '学习记录/系统状态.json', learning_state)
        advanced = m.first_day_facts(fixture)
        check('正式当前任务允许推进并保留原试课停点', advanced['lastTrialEvidence'] == facts['lastTrialEvidence']
              and advanced['lastEvidence'] == 'TEST-FORMAL-D01')
        check('正式启动后未同步的学习镜像拒绝', not m.check_first_day(fixture)['passed'])
        m.sync(fixture)
        check('正式启动与日期同步后实值通过', m.check_first_day(fixture)['passed'])
        check('正式启动及日期正常同步不改变准备input_digest', m.input_digest(fixture) == accepted_digest)
        learning_state = read(fixture / '学习记录/系统状态.json')
        learning_state['dailyRecords']['enteredNaturalDay'] = 2
        learning_state['currentTask']['nextAction'] = 'TEST-日末接续改为下一真实任务'
        write(fixture / '学习记录/系统状态.json', learning_state)
        check('自然日及nextAction未同步仍拒绝', not m.check_first_day(fixture)['passed'])
        m.sync(fixture)
        check('自然日及nextAction正常同步不使接受失效', m.check_first_day(fixture)['passed']
              and m.input_digest(fixture) == accepted_digest)
        live_md = (fixture / m.FIRST_DAY_MD).read_bytes()
        edit_md('不先测一遍试课内容后只补缺口', 'TEST-删除完整教学政策')
        check('动态投影不豁免静态教学规则改动', m.input_digest(fixture) != accepted_digest)
        (fixture / m.FIRST_DAY_MD).write_bytes(live_md)
        live_json = (fixture / m.FIRST_DAY_JSON).read_bytes()
        edit_json(m.FIRST_DAY_JSON, lambda d: d['baseline'].update(minutes=facts['minutes'] + 1))
        check('动态投影仍锁预算且实值核验拒绝', m.input_digest(fixture) != accepted_digest
              and not m.check_first_day(fixture)['passed'])
        (fixture / m.FIRST_DAY_JSON).write_bytes(live_json)
        edit_md(m.first_day_facts(fixture)['evidence'], 'TEST-试课可以抵扣正式课')
        check('动态FACT中静态政策被篡改也不豁免', m.input_digest(fixture) != accepted_digest
              and not m.check_first_day(fixture)['passed'])
        (fixture / m.FIRST_DAY_MD).write_bytes(live_md)

        commands = [
            ('D02 stage1', ROOT / CLI_FILES[0], ['--prepare', '--event', 'D02-concept-02', '--stage', '1']),
            ('D18 stage1', ROOT / CLI_FILES[0], ['--prepare', '--event', 'D18-concept-01', '--stage', '1']),
            ('D18构造stage2', ROOT / CLI_FILES[0], ['--prepare', '--event', 'D18-concept-02', '--stage', '2']),
            ('T1原问', ROOT / CLI_FILES[1], ['prepare', '--event', 'D01-question-02', '--range', 'M2-2017-Q01-WHOLE']),
            ('T3原题路线', ROOT / CLI_FILES[2], ['prepare', '--event', 'D08-retest-02', '--range', 'M2-2020-Q10-WHOLE']),
            ('S2只读视图', ROOT / CLI_FILES[3], ['view', '--day', '1']),
        ]
        payload = fixture / 'TEST-发送负载.json'
        write(payload, {'questionIds': ['TEST-−³'], 'phase': 'independent', 'text': '测试−³'})
        commands.append(('N1发送核验', ROOT / CLI_FILES[5], [str(payload)]))
        # 公式CLI会写回执，因此用最小完整临时根运行，绝不写真实取用回执。
        formula = fixture / CLI_FILES[4]
        formula.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / CLI_FILES[4], formula)
        source = fixture / '源式.md'
        latex = 'x−1'
        source.write_text(latex, encoding='utf-8')
        write(formula.parent / 'N1窄屏公式呈现.json', {
            'instances': [{'instanceId': 'TEST-instance', 'sourcePath': '源式.md', 'variantId': 'TEST-v',
                           'originalFingerprint': hashlib.sha256(latex.encode()).hexdigest(),
                           'sourceSHA256': hashlib.sha256(source.read_bytes()).hexdigest(), 'teacherOnly': True}],
            'uniqueVariants': [{'id': 'TEST-v', 'originalLatex': latex, 'latex': latex,
                                'readyForSending': True, 'tokenSequenceEqual': True, 'teacherOnly': True}],
            'currentBinding': {'verificationResultPath': 'TEST-公式取用结果.json'}})
        commands.append(('N1公式临时根实际CLI', formula, []))

        def environment(mode):
            env = os.environ.copy()
            for key in ['PYTHONIOENCODING', 'PYTHONUTF8', 'PYTHONLEGACYWINDOWSSTDIO']:
                env.pop(key, None)
            if mode != '默认无配置':
                env['PYTHONIOENCODING'] = mode
            return env

        for name, script, args in commands:
            outputs = []
            for mode in ['默认无配置', 'gbk', 'utf-8']:
                result = subprocess.run([sys.executable, '-B', str(script), *args], env=environment(mode),
                                        cwd=ROOT, capture_output=True, timeout=60)
                check(name + mode + 'CLI成功且UTF8可严格解码', result.returncode == 0)
                outputs.append(json.loads(result.stdout.decode('utf-8')))
                result.stderr.decode('utf-8')
            check(name + '默认GBK与显式UTF8的JSON语义等价', outputs[0] == outputs[1] == outputs[2])
        failed = subprocess.run([sys.executable, '-B', str(ROOT / CLI_FILES[0]), '--prepare',
                                 '--event', 'TEST-−³', '--stage', '1'], env=environment('gbk'),
                                capture_output=True, cwd=ROOT, timeout=30)
        check('GBK下CLI错误也可UTF8解码且保留停止语义', failed.returncode != 0
              and '停止取用' in failed.stderr.decode('utf-8'))

    # T4已授权四个运行工具的内容/容量/最终发送实改，不能用旧函数全等抹掉该增量。
    authorized_runtime = {'方案/课堂执行/T3概念课堂.py', '方案/课堂执行/T1课堂任务.py',
                          '资料/教学备课母本/N1训练与补救/S2训练执行.py', '方案/课堂执行/N1发送负载核验.py'}
    for rel in CLI_FILES:
        old_text = (HERE / '修改前' / rel).read_text(encoding='utf-8-sig')
        new_text = (ROOT / rel).read_text(encoding='utf-8-sig')
        old = ast.parse(old_text)
        new = ast.parse(new_text)

        def split(tree):
            main = next(n for n in tree.body if isinstance(n, ast.If) and '__main__' in ast.unparse(n.test))
            return [n for n in tree.body if n is not main], main

        old_body, old_main = split(old)
        new_body, new_main = split(new)
        guard = old_text.splitlines()[old_main.lineno - 1]
        old_prefix, old_tail = old_text.split(guard, 1)
        new_prefix, new_tail = new_text.split(guard, 1)
        first_line = old_text.splitlines()[old_main.body[0].lineno - 1]
        if rel not in authorized_runtime:
            original_tail = new_tail[new_tail.index('\n' + first_line):]
            check(rel + '未授权函数文件去CLI插入后整篇一致', old_prefix == new_prefix and old_tail == original_tail)
        check(rel + '无CRCRLF或额外空行', b'\r\r\n' not in (ROOT / rel).read_bytes())
        if rel not in authorized_runtime:
            check(rel + '未授权函数及保护语义不变', ast.dump(ast.Module(body=old_body, type_ignores=[]))
                  == ast.dump(ast.Module(body=new_body, type_ignores=[])))
        check(rel + 'CLI首两条仍仅配置数学输出编码', isinstance(new_main.body[0], ast.Import)
              and any(alias.name == 'sys' for alias in new_main.body[0].names)
              and isinstance(new_main.body[1], ast.For)
              and "encoding='utf-8'" in ast.unparse(new_main.body[1])
              and 'sys.stdout' in ast.unparse(new_main.body[1]) and 'sys.stderr' in ast.unparse(new_main.body[1]))
        if rel not in authorized_runtime:
            check(rel + '未授权CLI分支仅前置编码语句', ast.dump(ast.Module(body=old_main.body, type_ignores=[]))
                  == ast.dump(ast.Module(body=new_main.body[2:], type_ignores=[])))

    # 仅检测导入是否调用流配置，保留真实流本体以免影响本测试输出。
    class StreamProbe:
        def __init__(self, wrapped):
            self.wrapped = wrapped
            self.calls = 0

        def reconfigure(self, **kwargs):
            self.calls += 1

        def __getattr__(self, key):
            return getattr(self.wrapped, key)

    stdout, stderr = sys.stdout, sys.stderr
    out_probe, err_probe = StreamProbe(stdout), StreamProbe(stderr)
    try:
        sys.stdout, sys.stderr = out_probe, err_probe
        for number, rel in enumerate(CLI_FILES):
            load('t4_import_' + str(number), ROOT / rel)
    finally:
        sys.stdout, sys.stderr = stdout, stderr
    check('六个模块导入不配置宿主stdout或stderr', out_probe.calls == err_probe.calls == 0)
    old_checker = (HERE / '修改前' / NARRATIVE).read_text(encoding='utf-8-sig')
    new_checker = (ROOT / NARRATIVE).read_text(encoding='utf-8-sig')
    old_functions = {n.name: ast.get_source_segment(old_checker, n) for n in ast.parse(old_checker).body if isinstance(n, ast.FunctionDef)}
    new_functions = {n.name: ast.get_source_segment(new_checker, n) for n in ast.parse(new_checker).body if isinstance(n, ast.FunctionDef)}
    for name in ['read', 'sha', 'local', 'actual_versions', 'context', 'document_views', 'input_digest']:
        check('叙述核验未改常规函数逐字一致：' + name, old_functions[name] == new_functions[name])
    check('叙述核验无CRCRLF', b'\r\r\n' not in (ROOT / NARRATIVE).read_bytes())
    legacy = load('t4_current_stage_test', HERE / '正文测试.py').run(ROOT)
    check('原八段及新增五段当前预算/保护回归通过', legacy['passed']
          and legacy['oldStagesCovered'] == 8 and legacy['newStagesCovered'] == 5)
    check('实际学习原答档案及占用账无写入', all(hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == digest
          for rel, digest in original_sha.items()))
    return {'passed': True, 'checks': len(checks), 'details': checks, 'currentStageChecks': legacy['checks'],
            'temporaryFixturesRemoved': True, 'studentRecordsWritten': False,
            'scope': '当前首日事实及生命周期反例；六CLI编码/导入与未授权语义不变；已授权运行增量分别回归；当前13段。'}


if __name__ == '__main__':
    import argparse
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT, help='完整恢复根；默认从本脚本位置推导')
    args = parser.parse_args()
    print(json.dumps(run(args.root), ensure_ascii=False, indent=2))
