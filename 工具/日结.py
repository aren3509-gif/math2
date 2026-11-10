"""【已停用于双端共用：提交推送改用根目录 协作同步.py save；本脚本仅在 --no-push 时用于单独核验】
日结工具：一次跑完日末机械步骤，只输出是否通过，不打印文件内容。
用法（仓库根目录）：python3 -I 工具/日结.py "提交说明" [看板输出目录]
步骤：ready --sync → ready → 接收核验 --resume → 仓库续接核验 → 生成看板数据 → 清 __pycache__ → git 提交推送。
学习记录分析与系统修改由教师先写好；本工具不写任何学习事实。
"""
import json, shutil, subprocess, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
MSG = sys.argv[1] if len(sys.argv) > 1 else '日末保存'
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('/tmp/看板数据')
TRAILER = ('\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>')


def run(args, **kw):
    return subprocess.run(args, cwd=BASE, capture_output=True, text=True, **kw)


def last_json(text):
    try:
        v = json.loads(text)
        if isinstance(v, dict):
            return v
    except Exception:
        pass
    for line in reversed(text.strip().splitlines()):
        try:
            v = json.loads(line)
            if isinstance(v, dict):
                return v
        except Exception:
            continue
    return {}


def clean():
    for p in BASE.rglob('__pycache__'):
        shutil.rmtree(p, ignore_errors=True)


report = {}
run([sys.executable, '-B', 'phone_runtime.py', 'ready', '--sync'])
r = last_json(run([sys.executable, '-B', 'phone_runtime.py', 'ready']).stdout)
report['ready'] = r.get('passed') is True and not r.get('errors')
if not report['ready']:
    report['readyErrors'] = r.get('errors')
receipt = Path('/tmp/日结续接回执.json')
run([sys.executable, '-B', '接收核验.py', '--resume', '--out', str(receipt)])
rr = json.loads(receipt.read_text(encoding='utf-8')) if receipt.exists() else {}
report['resume'] = rr.get('passed') is True
if not report['resume']:
    report['resumeErrors'] = rr.get('errors')
clean()
rc = last_json(run([sys.executable, '-I', '工具/仓库续接核验.py']).stdout)
report['repo'] = rc.get('passed') is True
if not report['repo']:
    report['repoProblems'] = {k: rc.get(k) for k in ('missing', 'unexpectedChanged', 'unexpectedExtra', 'preparationMismatch')}
d = run([sys.executable, '-I', '工具/看板数据生成.py', str(BASE / '系统原件'), str(OUT)])
report['dashboardData'] = d.returncode == 0
clean()
ok = report['ready'] and report['resume'] and report['repo']
if ok and '--allow-push' in sys.argv:
    run(['git', 'add', '-A'])
    c = run(['git', 'commit', '-q', '-m', MSG + TRAILER])
    run(['git', 'fetch', '-q', 'origin', 'main'])
    p = run(['git', 'push', '-q', 'origin', 'HEAD:main'], timeout=600)
    report['pushed'] = p.returncode == 0
    if p.returncode != 0:
        report['pushError'] = p.stderr[-300:]
else:
    report['pushed'] = False
report['passed'] = ok
print(json.dumps(report, ensure_ascii=False))
