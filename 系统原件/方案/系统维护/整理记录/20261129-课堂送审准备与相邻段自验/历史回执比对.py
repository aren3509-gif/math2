"""用两个检出各自的程序核对同一批真实回执，并验证存档聊天的引文。"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path


def snapshot(root):
    sys.path.insert(0, str(root))
    import 发送闸门 as gate
    case = gate.REGRESS_DIR / '坏-J63-原始除法竖式.md'
    header, excerpt = gate.parse_draft(case.read_text())
    blob = (root / header['证据文件']).read_bytes()
    assert hashlib.sha256(blob).hexdigest() == header['证据文件SHA256']
    value = json.loads(blob)
    for key in header['证据JSON指针'].strip('/').split('/'):
        value = value[int(key)] if isinstance(value, list) else value[key]
    start, stop = map(int, header['证据字符范围'].split(':'))
    body = value[start:stop]
    assert hashlib.sha256(body.encode()).hexdigest() == header['证据正文SHA256']
    assert body.strip() == excerpt.strip()
    results = {}
    tracked = subprocess.check_output(['git', '-C', str(root), 'ls-files', '-z']).decode()
    for path in tracked.split('\0'):
        if not path.endswith('.json') or '审查' not in path:
            continue
        receipt = json.loads((root / path).read_bytes())
        if isinstance(receipt, dict) and receipt.get('考核'):
            digest = receipt.get('草稿哈希') or receipt.get('任务摘要')
            if isinstance(digest, str) and len(digest) == 64:
                results[path] = [receipt.get('考核池长度'), gate.review_identity_problems(receipt, digest)]
    print(json.dumps(results, ensure_ascii=False, sort_keys=True))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('检出', type=Path, nargs='+')
    ap.add_argument('--快照', action='store_true')
    args = ap.parse_args()
    if args.快照:
        if len(args.检出) != 1:
            ap.error('快照模式需要一个检出路径')
        snapshot(args.检出[0].resolve())
        return
    if len(args.检出) != 2:
        ap.error('依次提供干净的原基线检出、同一基线已应用补丁的检出')
    old, new = (json.loads(subprocess.check_output(
        [sys.executable, '-B', str(Path(__file__).resolve()), '--快照', str(root)])) for root in args.检出)
    changed = [path for path in old.keys() | new.keys() if old.get(path) != new.get(path)]
    print(f'原基线 {len(old)} 份，修复检出 {len(new)} 份，改变 {len(changed)} 份。')
    print(f'两边原始聊天引文与文件指纹通过。原基线身份或考核有问题 {sum(bool(row[1]) for row in old.values())} 份。')
    if not old or changed:
        raise SystemExit('比对未通过。' + '、'.join(sorted(changed)[:20]))


if __name__ == '__main__':
    main()
