"""把改写工作区里 JSON 的分钟类数值还原为主线原值（只动键名含“inute”的数，文字改动保留）；容量计算.json 也只还原分钟数（文字改动保留）。
用法：python3 -I 分钟还原.py /tmp/m2w"""
import json, subprocess, sys
from pathlib import Path
W = Path(sys.argv[1]); SYS = W / '系统原件'
def git(*a, binary=False):
    r = subprocess.run(['git', '-c', 'core.quotepath=false', '-C', str(W), *a], capture_output=True)
    return r.stdout if binary else r.stdout.decode()
changed = [l[3:].strip() for l in git('status', '--porcelain', '--', '系统原件').splitlines() if l[:2].strip() == 'M']
out = []
def restore(old, new, path=''):
    n = 0
    if isinstance(old, dict) and isinstance(new, dict):
        for k in new:
            if k in old:
                if 'inute' in k and isinstance(new[k], (int, float)) and isinstance(old[k], (int, float)) and new[k] != old[k]:
                    new[k] = old[k]; n += 1
                else:
                    n += restore(old[k], new[k], path + '/' + k)
    elif isinstance(old, list) and isinstance(new, list):
        if len(old) == len(new):  # 长度相同按位置对齐，最可靠
            for o, x in zip(old, new):
                n += restore(o, x, path)
            return n
        key = next((k for k in ('id', 'eventId', 'rangeId', 'parentId', 'typeId', 'taskId') if new and isinstance(new[0], dict) and k in new[0]), None)
        if key:
            ids = [o.get(key) for o in old if isinstance(o, dict)]
            om = {o[key]: o for o in old if isinstance(o, dict) and key in o and isinstance(o[key], (str, int)) and ids.count(o[key]) == 1}
            for x in new:
                if isinstance(x, dict) and key in x and isinstance(x[key], (str, int)) and x[key] in om:
                    n += restore(om[x[key]], x, path)
    return n
for rel in changed:
    if not rel.endswith('.json'):
        continue
    p = W / rel
    raw = p.read_bytes(); bom = raw.startswith(b'\xef\xbb\xbf'); text = raw.decode('utf-8-sig')
    nl = '\r\n' if '\r\n' in text else '\n'
    oldtext = git('show', f'HEAD:{rel}', binary=True).decode('utf-8-sig')
    try:
        new = json.loads(text); old = json.loads(oldtext)
    except Exception:
        continue
    n = restore(old, new)
    if n:
        lines = text.splitlines(); import re
        m = re.match(r'^( +)', lines[1]) if len(lines) > 1 else None
        s = json.dumps(new, ensure_ascii=False, indent=len(m.group(1)) if m else None)
        if nl == '\r\n': s = s.replace('\n', '\r\n')
        if text.endswith(('\n', '\r\n')): s += nl
        p.write_bytes((b'\xef\xbb\xbf' if bom else b'') + s.encode('utf-8')); out.append((rel, n))
print(json.dumps(out, ensure_ascii=False, indent=1))
