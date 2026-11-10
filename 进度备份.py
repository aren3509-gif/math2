"""导出相对原件的增量；在全新工作副本中恢复。备份文件须由用户实际下载。"""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import secrets
import sys
import zipfile
from datetime import datetime, timezone
import phone_runtime as runtime

BASE, ROOT = runtime.BASE, runtime.ROOT
MANIFEST = BASE / '原件清单.json'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe(rel):
    p = PurePosixPath(rel)
    if p.is_absolute() or not p.parts or any(x in ('', '.', '..') or ':' in x or '\\' in x for x in p.parts):
        raise ValueError('备份路径越界或不规范')
    result = (ROOT / Path(*p.parts)).resolve()
    if not result.is_relative_to(ROOT.resolve()) or result == ROOT.resolve():
        raise ValueError('备份路径越界')
    return result


def files():
    result = {}
    for path in ROOT.rglob('*'):
        if path.is_symlink():
            raise ValueError('工作副本不能包含符号链接')
        if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc':
            result[path.relative_to(ROOT).as_posix()] = path
    return result


def current_ready():
    with runtime.loader():
        result = runtime.module(runtime.TOOLS['ready'], 'checkpoint_ready').check(ROOT, ready=True)
    if not result['passed']:
        raise ValueError('当前准备核验未过，保留工作目录并先修缺陷：' + str(result['errors']))
    return result


def history():
    facts = json.loads((BASE / '学习史只读基线.json').read_text(encoding='utf-8'))
    state = json.loads((ROOT / '学习记录/系统状态.json').read_text(encoding='utf-8-sig'))
    for key in ('sessionEvidence', 'teachingInteractionEvents'):
        if state[key][:len(facts[key])] != facts[key]:
            raise ValueError('原有学习原答和帮助记录被改动：' + key)
    if not (ROOT / '学习记录/学习事件记录.md').read_text(encoding='utf-8-sig').startswith(facts['learningEventText']):
        raise ValueError('原学习事件文本未完整保留')
    return state


def export(out):
    baseline = json.loads(MANIFEST.read_text(encoding='utf-8'))
    state = history()
    ready = current_ready()
    current = files()
    missing = set(baseline['files']) - set(current)
    if missing:
        raise ValueError('原件被删除，停止备份：' + str(sorted(missing)[:5]))
    changed = {}
    all_hashes = {}
    for rel, path in sorted(current.items()):
        raw = path.read_bytes()
        all_hashes[rel] = digest(raw)
        if rel not in baseline['files'] or digest(raw) != baseline['files'][rel]['sha256']:
            changed[rel] = raw
    receipt = {
        'schemaVersion': 1,
        'kind': 'math2-claude-checkpoint',
        'checkpointId': datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + secrets.token_hex(4),
        'createdAt': datetime.now(timezone.utc).isoformat(),
        'baselineManifestSHA256': runtime.sha(MANIFEST),
        'activeBatch': state['activeMaintenance']['batch'],
        'formalStarted': state['formalTeachingStarted'],
        'formalDay': state['dailyRecords']['enteredNaturalDay'] or 0,
        'readyInputDigest': ready['inputDigest'],
        'changedFiles': {k: {'sha256': digest(v), 'bytes': len(v)} for k, v in changed.items()},
        'fullWorkingTreeHashes': all_hashes,
        'notAutomaticSync': True,
        'notLearningOrMasteryCertification': True,
    }
    out = Path(out).resolve()
    if out.is_relative_to(ROOT.resolve()):
        raise ValueError('备份须放在系统原件目录之外，以免循环打包')
    if out.exists():
        raise ValueError('备份已存在，使用新的文件名以保留上一份')
    out.parent.mkdir(parents=True, exist_ok=True)
    temporary = out.with_name(out.name + '.writing')
    try:
        with zipfile.ZipFile(temporary, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            archive.writestr('checkpoint.json', json.dumps(receipt, ensure_ascii=False, indent=2))
            for rel, raw in changed.items():
                archive.writestr('delta/' + rel, raw)
        # 输出前再读文件；备份期间有新变化则整份拒绝，不把混合快照交给用户。
        if {k: runtime.sha(v) for k, v in files().items()} != all_hashes:
            raise ValueError('备份期间工作文件有变化，重新导出')
        temporary.replace(out)
    finally:
        if temporary.exists():
            temporary.unlink()
    return dict(passed=True, action='export', checkpointId=receipt['checkpointId'],
                path=str(out), sha256=runtime.sha(out), bytes=out.stat().st_size,
                changedFiles=len(changed), formalStarted=receipt['formalStarted'],
                formalDay=receipt['formalDay'], userMustDownload=True,
                crossSessionPersistenceVerified=False)


def restore(archive_path):
    baseline = json.loads(MANIFEST.read_text(encoding='utf-8'))
    initial = files()
    if set(initial) != set(baseline['files']) or any(runtime.sha(initial[k]) != v['sha256'] for k, v in baseline['files'].items()):
        raise ValueError('只能覆盖全新解包的原件副本，不能覆盖已有进度；请另解包到新目录')
    archive_path = Path(archive_path).resolve()
    with zipfile.ZipFile(archive_path) as archive:
        if len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError('备份存在重复条目')
        receipt = json.loads(archive.read('checkpoint.json').decode('utf-8'))
        if receipt.get('kind') != 'math2-claude-checkpoint' or receipt.get('baselineManifestSHA256') != runtime.sha(MANIFEST):
            raise ValueError('备份不属于此原件基线')
        expected_names = {'checkpoint.json'} | {'delta/' + k for k in receipt['changedFiles']}
        if set(archive.namelist()) != expected_names:
            raise ValueError('备份内含未登记条目或缺少变更文件')
        changes = {}
        for rel, info in receipt['changedFiles'].items():
            path = safe(rel)
            raw = archive.read('delta/' + rel)
            if len(raw) != info['bytes'] or digest(raw) != info['sha256']:
                raise ValueError('备份变更字节损坏：' + rel)
            changes[rel] = (path, raw)
    # 先完整校验恢复后的树，再进行任何写入。
    projected = {k: v['sha256'] for k, v in baseline['files'].items()}
    projected.update({k: digest(v[1]) for k, v in changes.items()})
    if projected != receipt['fullWorkingTreeHashes']:
        raise ValueError('备份恢复树与登记结果不符')
    originals = {k: p.read_bytes() if p.exists() else None for k, (p, _) in changes.items()}
    try:
        for rel, (path, raw) in changes.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        state = history()
        current_ready()
        if {k: runtime.sha(v) for k, v in files().items()} != projected:
            raise ValueError('写入后读回与备份不符')
    except Exception:
        for rel, (path, _) in changes.items():
            if originals[rel] is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(originals[rel])
        raise
    return dict(passed=True, action='restore', checkpointId=receipt['checkpointId'],
                archiveSHA256=runtime.sha(archive_path), restoredFiles=len(changes),
                exactWorkingTreeReadBack=True, formalStarted=state['formalTeachingStarted'],
                formalDay=state['dailyRecords']['enteredNaturalDay'] or 0,
                crossSessionPersistenceVerified=False,
                note='本回执证明此次解包及恢复；跨会话须从新聊天实际运行后另取回执')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest='mode', required=True)
    ex = sub.add_parser('export')
    ex.add_argument('--out', required=True)
    re = sub.add_parser('restore')
    re.add_argument('--archive', required=True)
    args = ap.parse_args()
    try:
        result = export(args.out) if args.mode == 'export' else restore(args.archive)
    except Exception as exc:
        result = dict(passed=False, error=str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result['passed'] else 1)
