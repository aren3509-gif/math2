"""把改写工作区 Markdown 里“事件（第N天、第M序，K分钟）”“范围 第N天·序M（K分钟原问事件）”等现行定位引用，按事件底账改回一致（只改数字）。"""
import json, re, subprocess, sys
from pathlib import Path
W = Path(sys.argv[1]); SYS = W / '系统原件'
ev = {e['id']: e for e in json.loads((SYS / '方案/覆盖与容量/逐日执行事件.json').read_text(encoding='utf-8-sig'))['events']}
rng = {rid: e for e in ev.values() if e.get('coversOriginalRange') for rid in e.get('rangeIds', [])}
files = [l[3:].strip() for l in subprocess.run(['git', '-c', 'core.quotepath=false', '-C', str(W), 'status', '--porcelain', '-uall', '--', '系统原件'],
         capture_output=True, text=True).stdout.splitlines()]
fixed = 0
def sub1(m):
    global fixed
    e = ev.get(m.group(1))
    if not e: return m.group(0)
    new = f"{m.group(1)}{m.group(2)}第{e['day']}天{m.group(4)}第{e['order']}序{m.group(6)}{e['minutes']}分钟"
    if new != m.group(0): fixed += 1
    return new
def sub2(m):
    global fixed
    e = rng.get(m.group(1))
    if not e: return m.group(0)
    new = f"{m.group(1)} 第{e['day']}天·序{e['order']}（{e['minutes']}分钟原问事件）"
    if new != m.group(0): fixed += 1
    return new
for rel in files:
    p = W / rel
    if not rel.endswith('.md') or not p.is_file(): continue
    raw = p.read_bytes(); bom = raw.startswith(b'\xef\xbb\xbf'); t = raw.decode('utf-8-sig')
    t2 = re.sub(r'(D\d{2}-[a-z_]+-\d+)(`?\s*[（(]?)第(\d+)天([、，])第(\d+)序([，,]\s*)(\d+)分钟', sub1, t)
    t2 = re.sub(r'(M2-\d{4}-Q\d{2}-(?:P\d{2}|WHOLE))\s+第(\d+)天·序(\d+)（(\d+)分钟原问事件）', sub2, t2)
    if t2 != t: p.write_bytes((b'\xef\xbb\xbf' if bom else b'') + t2.encode('utf-8'))
print('修正处数', fixed)
