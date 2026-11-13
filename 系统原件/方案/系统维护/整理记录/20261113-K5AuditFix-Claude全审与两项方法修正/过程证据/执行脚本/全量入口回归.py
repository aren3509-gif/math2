"""对第 起—止 天的每个事件实际试跑入口（取题、取讲稿各段、复验净题核答文件、日稿节），并核每天合计分钟。
用法：python3 -I 全量入口回归.py /tmp/m2w 2 30"""
import importlib.util, json, re, subprocess, sys
sys.dont_write_bytecode = True
from pathlib import Path

W = Path(sys.argv[1]); a, b = int(sys.argv[2]), int(sys.argv[3])
spec = importlib.util.spec_from_file_location('brief', W / '开课简报.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
problems, minutes = [], {}
for day in range(a, b + 1):
    view, source = m.s2(day)
    if source != 'S2实时入口':
        problems.append((day, 'S2', source)); continue
    minutes[day] = sum(e['minutes'] for e in view['events'])
    draft, t3map, retests = m.day_inputs(day)
    for e in view['events']:
        for desc, cmd in m.entries(e, day, draft, t3map, retests):
            if '须诊断' in desc:
                problems.append((day, e['id'], desc))
            for path in re.findall(r'(资料/[^\s；：，“”]+\.md)', desc):
                if not (m.SYS / path).is_file():
                    problems.append((day, e['id'], f'缺文件 {path}'))
            if cmd:
                r = subprocess.run([sys.executable, '-B', *cmd.split()], cwd=W, capture_output=True, text=True, env=m.ENV)
                if r.returncode != 0:
                    problems.append((day, e['id'], f'{cmd} 失败：{r.stderr.strip()[-200:]}'))
bad_min = {d: v for d, v in minutes.items() if v > 300}
print(json.dumps(dict(passed=not problems and not bad_min, problems=problems, overThreeHundred=bad_min, minutes=minutes), ensure_ascii=False, indent=1))
