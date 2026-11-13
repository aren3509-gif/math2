"""改写后重算绑定（在改写工作区运行）：python3 -I 联动重算.py /tmp/m2w
1. 窄屏公式：源文件改了的实例，原式逐字仍在就重绑校验值和行号，不在就退役（不以改源校验值认证新公式）。
2. 分段映射：讲稿改了的事件重算校验值，核对各段定位文字仍在。
3. 通用绑定：现行 JSON 里“路径＋校验值”成对字段，路径指向改过的文件就重算（历史证据目录不动）。
4. 当前版本清单：登记全部改过、新增的准备文件字节。
只改绑定字段，不改任何内容文字。输出 JSON 报告。"""
import hashlib, json, re, subprocess, sys
from pathlib import Path

W = Path(sys.argv[1]); SYS = W / '系统原件'
HIST = ('学习记录/', '方案/系统维护/整理记录/', '方案/准备验收/核验记录/', '方案/会话交接/', '资料/核源记录/', '资料/来源副本/', '资料/教学备课母本/来源副本/')
N1 = '方案/课堂执行/N1窄屏公式呈现.json'
T3 = '资料/教学备课母本/分阶段课堂/T3概念分段映射.json'
VER = '方案/系统维护/当前版本清单.json'
STATE = '学习记录/系统状态.json'
sha = lambda b: hashlib.sha256(b).hexdigest()


def git(*a):
    return subprocess.run(['git', '-c', 'core.quotepath=false', '-C', str(W), *a],
                          capture_output=True, text=True).stdout.splitlines()


def changed_files():
    out = set()
    for line in git('status', '--porcelain', '-uall', '--', '系统原件'):
        p = line[3:].strip()
        if p.startswith('系统原件/'):
            out.add(p[len('系统原件/'):])
    return {p for p in out if not p.startswith(HIST) and (SYS / p).is_file()}


def read_json(rel):
    raw = (SYS / rel).read_bytes()
    bom = raw.startswith(b'\xef\xbb\xbf'); text = raw.decode('utf-8-sig')
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.splitlines()
    indent = None
    if len(lines) > 1:
        m = re.match(r'^( +)', lines[1]); indent = len(m.group(1)) if m else None
    return json.loads(text), dict(bom=bom, nl=nl, indent=indent, trail=text.endswith(('\n', '\r\n')))


def write_json(rel, data, fmt):
    s = json.dumps(data, ensure_ascii=False, indent=fmt['indent'])
    if fmt['nl'] == '\r\n':
        s = s.replace('\n', '\r\n')
    if fmt['trail']:
        s += fmt['nl']
    (SYS / rel).write_bytes((b'\xef\xbb\xbf' if fmt['bom'] else b'') + s.encode('utf-8'))


def norm(rel):
    return (SYS / rel).read_bytes().decode('utf-8-sig').replace('\r\n', '\n').replace('\r', '\n')


report = dict(changed=[], n1Rebound=0, n1Retired=[], t3Updated=[], t3AnchorMissing=[], genericUpdated=[], registered=0)
changed = changed_files()
report['changed'] = sorted(changed)

# 1. 窄屏公式
n1, fmt = read_json(N1)
variants = {v['id']: v for v in n1['uniqueVariants']}
keep = []
for inst in n1['instances']:
    if inst['sourcePath'] not in changed:
        keep.append(inst); continue
    text = norm(inst['sourcePath']); latex = variants[inst['variantId']]['originalLatex'].replace('\r\n', '\n')
    if latex in text:
        starts, i = [], text.find(latex)
        while i >= 0:
            starts.append(text.count('\n', 0, i) + 1); i = text.find(latex, i + 1)
        inst['sourceSHA256'] = sha((SYS / inst['sourcePath']).read_bytes())
        inst['currentMatchLines'] = json.dumps(starts) if isinstance(inst['currentMatchLines'], str) else starts
        keep.append(inst); report['n1Rebound'] += 1
    else:
        n1['currentBinding'].setdefault('retired', []).append(dict(instanceId=inst['instanceId'], sourcePath=inst['sourcePath'],
                                                                   reason='K4主干方法改写后原式已不在当前源，停用旧变体；新式按窄屏约定直接写成分行'))
        report['n1Retired'].append(inst['instanceId'])
if report['n1Rebound'] or report['n1Retired']:
    n1['instances'] = keep
    n1['currentBinding']['K4ExactRebinding'] = dict(instances=report['n1Rebound'], retired=len(report['n1Retired']),
                                                    rule='仅完整原式逐字仍在当前源才复用原已验呈现；不以改源hash认证新公式')
    write_json(N1, n1, fmt); changed.add(N1)

# 2. 分段映射
t3, fmt = read_json(T3)
for ev in t3['events']:
    if ev['source'] in changed:
        text = norm(ev['source'])
        ev['sourceSHA256'] = sha((SYS / ev['source']).read_bytes()); report['t3Updated'].append(ev['eventId'])
        for i, st in enumerate(ev['stages']):
            for k in ('start', 'end', 'answerStart', 'answerEnd', 'handoffMarker'):
                v = st.get(k)
                if isinstance(v, str) and v and v.replace('\r\n', '\n') not in text:
                    report['t3AnchorMissing'].append(f"{ev['eventId']} 第{i + 1}段 {k}")
if report['t3Updated']:
    write_json(T3, t3, fmt); changed.add(T3)

# 3. 通用绑定
PAIRS = [('path', 'sha256'), ('relativePath', 'sha256'), ('source', 'sourceSHA256'), ('sourcePath', 'sourceSHA256'),
         ('methodSourcePath', 'methodSourceSHA256'), ('file', 'sha256'), ('source', 'sha256'),
         ('t4PriorityPackage', 't4PackageSHA256')]


def walk(o, hits):
    if isinstance(o, dict):
        # builder 的 publicSupports.sourceSHA256 绑定 answer 原字节。
        # 完整 schema 才处理；复验 parts 的 sourceSHA256 仍绑定净题，不能误改。
        if (all(k in o for k in ('rangeId', 'cleanQuestion', 'answer', 'actualFirstAction',
                                  'preparedSteps', 'sourceSHA256'))
                and isinstance(o['answer'], str)):
            rel = o['answer'].replace('\\', '/')
            rel = rel[len('系统原件/'):] if rel.startswith('系统原件/') else rel
            target = (SYS / rel).resolve()
            if not target.is_relative_to(SYS.resolve()) or not target.is_file():
                raise ValueError('公开支持答案来源不在当前系统或不存在：' + rel)
            current = sha(target.read_bytes())
            if o['sourceSHA256'] != current:
                o['sourceSHA256'] = current; hits.append(rel)
        for pk, hk in PAIRS:
            p = o.get(pk)
            if isinstance(p, str) and hk in o:
                p = p.replace('\\', '/')
                rel = p[len('系统原件/'):] if p.startswith('系统原件/') else p
                if rel in changed and (SYS / rel).is_file():
                    new = sha((SYS / rel).read_bytes())
                    if o[hk] != new:
                        o[hk] = new; hits.append(rel)
        for v in o.values():
            walk(v, hits)
    elif isinstance(o, list):
        for v in o:
            walk(v, hits)


for _ in range(6):  # 按实际依赖闭包收敛，禁止用固定两轮冒称全部绑定完成。
    updated_this_round = False
    for p in sorted(SYS.rglob('*.json')):
        rel = p.relative_to(SYS).as_posix()
        if rel.startswith(HIST) or rel in (N1, VER, STATE):
            continue
        try:
            data, fmt = read_json(rel)
        except Exception:
            continue
        hits = []
        walk(data, hits)
        if hits:
            write_json(rel, data, fmt); changed.add(rel); updated_this_round = True
            report['genericUpdated'].append(f'{rel} ← {sorted(set(hits))}')

    if not updated_this_round:
        break
else:
    raise RuntimeError('当前来源绑定六轮内未收敛；请检查依赖环，不继续维护发布。')
report['genericClosureRounds'] = _ + 1

# 4. 当前版本清单
ver, fmt = read_json(VER)
head_ver = json.loads(subprocess.run(['git', '-C', str(W), 'show', 'HEAD:系统原件/' + VER], capture_output=True).stdout.decode('utf-8-sig'))
ver['preparationFiles'] = dict(head_ver['preparationFiles'])  # 以主线清单为底，只登记本轮改过的文件
for rel in sorted(changed):
    if rel in (VER, STATE):
        continue
    ver['preparationFiles'][rel] = sha((SYS / rel).read_bytes()); report['registered'] += 1
write_json(VER, ver, fmt)
print(json.dumps(report, ensure_ascii=False, indent=1))
