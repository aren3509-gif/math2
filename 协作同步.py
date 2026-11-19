"""GPT/Claude 共用的接手、核验、授课权和显式文件保存入口（数学二）。仅标准库。

用法：start --actor 领取授课权；save 只允许当前持有会话写入，--release 释放；
上一会话未释放时，须用户确认后 --takeover "原因" 接管。
安全检查（移植自 831 仓库 8b5f3a3，经 GPT 非作者复审）：
- 权限只认已核对提交中的授课权.json，不认工作区；授课权文件只能由 start 和 save --release 写入。
- 领取时生成凭据，只存本检出的 .git 内，仓库只存摘要；凭据绑定检出目录，每个聊天会话须使用独立检出。
- save 提交前任何失败都撤销暂存、恢复授课权原样，保留其他修改，可直接重试；只释放时预演也列出授课权变化。
- 只有提交中确实没有授课权文件才算首次无锁；读取失败、格式错误、缺 holder/since/history、历史条目异常一律停止。"""
import argparse
import hashlib
import json
import secrets
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOCK = '授课权.json'
BJ = timezone(timedelta(hours=8))


def now():
    return datetime.now(BJ).isoformat(timespec='seconds')


def git_dir():
    return Path(run('git', 'rev-parse', '--absolute-git-dir'))


def lock_at(commit):
    """从已核对的提交读取授课权；工作区文件不作权限依据。
    只有该提交确实不含授课权文件时才视为首次无锁；其余读取或结构错误一律停止。"""
    commit = git('rev-parse', '--verify', commit + '^{commit}')
    listed = git('ls-tree', '-z', '--name-only', commit, '--', LOCK).rstrip('\0')
    if not listed:
        return {'holder': None, 'since': None, 'history': []}
    demand(listed == LOCK, '授课权文件路径异常；停止操作。')
    p = subprocess.run(['git', 'show', f'{commit}:{LOCK}'], cwd=ROOT, capture_output=True, text=True)
    demand(p.returncode == 0, '读取授课权失败；不能当作无人持有，先诊断。')
    try:
        lock = json.loads(p.stdout)
    except json.JSONDecodeError:
        raise RuntimeError('授课权文件不是有效 JSON；停止操作，先诊断。')
    demand(isinstance(lock, dict) and {'holder', 'since', 'history'} <= lock.keys(),
           '授课权文件缺少必需字段（holder/since/history）；停止操作，先诊断。')
    holder = lock['holder']
    demand(all(isinstance(e, dict) and e.get('event') in ('claim', 'release', 'takeover') and e.get('actor')
               in ('GPT', 'Claude') and e.get('at') for e in lock['history'] if isinstance(lock['history'], list)),
           '授课权历史记录结构异常；停止操作，先诊断。')
    demand(holder in (None, 'GPT', 'Claude')
           and isinstance(lock.get('history'), list)
           and (holder is None) == (lock.get('sessionHash') is None)
           and (holder is None or (isinstance(lock.get('sessionHash'), str)
                                   and len(lock['sessionHash']) == 64 and lock.get('since'))),
           '授课权文件结构异常；停止操作，先诊断。')
    return lock


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def my_token():
    return SESSION_FILE.read_text(encoding='utf-8').strip() if SESSION_FILE.is_file() else None


def mine(lock, actor):
    t = my_token()
    return lock.get('holder') == actor and bool(t) and lock.get('sessionHash') == token_hash(t)


def public(lock):
    return {k: v for k, v in lock.items() if k not in ('history', 'sessionHash')} | \
        {'historyCount': len(lock.get('history', []))}


def write_lock(lock):
    (ROOT / LOCK).write_text(json.dumps(lock, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def restore_lock(base):
    git('reset', '--quiet')
    for name in (LOCK,):
        if subprocess.run(['git', 'cat-file', '-e', f'{base}:{name}'],
                          cwd=ROOT, capture_output=True).returncode == 0:
            git('checkout', base, '--', name)
        else:
            (ROOT / name).unlink(missing_ok=True)


def push_and_readback():
    commit = git('rev-parse', 'HEAD')
    git('push', 'origin', 'HEAD:refs/heads/main')
    demand(git('ls-remote', 'origin', 'refs/heads/main').split()[0] == commit,
           '推送后远端已变化；本地提交保留，须重新核对远端，不能宣称完成。')
    return commit


def run(*args):
    p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f'{args[0]} 执行失败（退出码 {p.returncode}）；请在本机检查该命令，保留本地成果。')
    return p.stdout.strip()


def git(*args):
    return run('git', *args)


def demand(ok, message):
    if not ok:
        raise RuntimeError(message)


def same_json(left, right):
    # JSON 的 true/1、null/缺字段不能因 Python 相等比较而被当成同一学习事实。
    return type(left) is type(right) and json.dumps(left, sort_keys=True, ensure_ascii=False) == \
        json.dumps(right, sort_keys=True, ensure_ascii=False)


def clean():
    demand(not git('status', '--porcelain'), '工作区有未保存内容；先核对并保存，禁止覆盖或重置。')


def remote_head():
    git('fetch', '--quiet', 'origin', 'refs/heads/main:refs/remotes/origin/main')
    return git('rev-parse', 'refs/remotes/origin/main')


def require_formal_checkout():
    """禁止在命名维护分支领取授课权或保存教学记录；detached HEAD 仅认当前 main。"""
    p = subprocess.run(['git', 'symbolic-ref', '--quiet', '--short', 'HEAD'],
                       cwd=ROOT, capture_output=True, text=True)
    named_main = p.returncode == 0 and p.stdout.strip() == 'main'
    detached = p.returncode == 1 and not p.stdout.strip()
    demand(named_main or detached,
           '正式授课只能从 main 或指向最新 main 的 detached HEAD 检出运行；独立维护分支不得领取授课权或推送教学记录。')
    if detached:
        demand(git('rev-parse', 'HEAD') == remote_head(),
               'detached HEAD 不是当前远端 main；停止授课权/学习记录写入。')


def audit_maintenance_branch():
    """只读核对维护隔离和当前准备字节；不是正式授课验收或维护验收回执。"""
    clean()
    identity = subprocess.run(['git', 'symbolic-ref', '--quiet', '--short', 'HEAD'],
                              cwd=ROOT, capture_output=True, text=True)
    if identity.returncode == 0:
        branch = identity.stdout.strip()
        demand(branch.startswith('maintenance/'),
               '维护隔离核验只能在 maintenance/ 分支运行；main 不能作为维护工作区。')
    else:
        demand(identity.returncode == 1 and not identity.stdout.strip(),
               '无法确认当前 Git 检出的分支身份；拒绝维护核验。')
        # Codex 云端可为 detached HEAD：只有 HEAD 字节等于远端某个维护分支才允许只读检查。
        head = git('rev-parse', 'HEAD')
        remote_refs = git('ls-remote', 'origin', 'refs/heads/maintenance/*')
        matches = []
        for line in remote_refs.splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[0] == head and parts[1].startswith('refs/heads/maintenance/'):
                matches.append(parts[1][len('refs/heads/'):])
        demand(len(matches) == 1,
               'detached HEAD 未唯一匹配远端维护分支提交；不能冒称维护检出。')
        branch = matches[0]
    remote = remote_head()
    base = git('merge-base', remote, 'HEAD')
    demand(bool(base), '无法确认维护分支和当前 main 的共同基线；拒绝维护审核。')
    # 只比共同基线以来的维护分支差分，main 自己新存的学生记录不算维护修改。
    changed = sorted(filter(None, git('diff', '--no-renames', '--name-only', '-z', base, 'HEAD').split(chr(0))))
    needs_rebase = base != remote
    demand(bool(changed), '维护分支与 main 没有差分；没有可核对的施工。')
    immutable = {'授课权.json', '原件清单.json', '学习史只读基线.json', '开课简报基准.json',
                 '交接状态.md', '进度/进度说明.md'}
    state_path = '系统原件/学习记录/系统状态.json'
    forbidden = [name for name in changed
                 if name in immutable or name.startswith('作答照片/')
                 or (name.startswith('系统原件/学习记录/') and name != state_path)]
    demand(not forbidden, '维护不得改授课权、真实学习记录、照片、交接或历史清单：' + str(forbidden))
    if state_path in changed:
        old = subprocess.run(['git', 'show', f'{base}:{state_path}'],
                             cwd=ROOT, capture_output=True, text=True)
        demand(old.returncode == 0, '无法取 main 的原始系统状态，拒绝维护核验。')
        original = json.loads(old.stdout)
        current = json.loads((ROOT / state_path).read_text(encoding='utf-8-sig'))
        metadata = {'updatedDate', 'activeMaintenance', 'lastCompletedMaintenance',
                    'rules', 'planLocation', 'preparation'}
        unexpected = [key for key in original.keys() | current.keys()
                      if key not in metadata and
                      (key not in original or key not in current or not same_json(original[key], current[key]))]
        demand(not unexpected, '维护不得更改学习事实字段：' + str(unexpected))
        for key in ('activeMaintenance', 'lastCompletedMaintenance'):
            earlier, later = original.get(key), current.get(key)
            demand(isinstance(earlier, dict) and isinstance(later, dict),
                   '维护状态对象缺失或类型改变：' + key)
            demand(later.get('formalStartAuthorized') is False,
                   '维护不得提升正式授课授权：' + key)
        for key, allowed in (('rules', {'version', 'sha256', 'updatedDate'}),
                             ('planLocation', {'version'})):
            earlier, later = original.get(key), current.get(key)
            demand(isinstance(earlier, dict) and isinstance(later, dict),
                   '维护状态版本字段缺失或类型改变：' + key)
            unexpected = [field for field in earlier.keys() | later.keys()
                          if field not in allowed and
                          (field not in earlier or field not in later
                           or not same_json(earlier[field], later[field]))]
            demand(not unexpected, '维护状态字段越过允许的版本元数据范围：' + key + ':' + str(unexpected))
    version = json.loads((ROOT / '系统原件/方案/系统维护/当前版本清单.json')
                         .read_text(encoding='utf-8-sig'))
    prepared = version['preparationFiles']
    demand(isinstance(prepared, dict) and prepared,
           '当前版本清单的准备文件登记必须是非空对象。')
    for rel, expected_hash in prepared.items():
        demand(isinstance(rel, str) and bool(rel) and not Path(rel).is_absolute()
               and '..' not in Path(rel).parts and '\\' not in rel
               and isinstance(expected_hash, str) and len(expected_hash) == 64
               and all(c in '0123456789abcdef' for c in expected_hash),
               '当前版本清单的准备文件路径或 SHA256 格式无效。')
    mismatched, unregistered, archived = [], [], []
    metadata_exceptions = {'学习记录/系统状态.json', '方案/系统维护/当前版本清单.json'}
    for name in changed:
        if not name.startswith('系统原件/'):
            continue
        rel = name[len('系统原件/'):]
        if rel.startswith('方案/系统维护/整理记录/'):
            archived.append(name)
            continue
        if rel in metadata_exceptions:
            continue
        if rel not in prepared:
            unregistered.append(rel)
            continue
        p = ROOT / name
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != prepared[rel]:
            mismatched.append(rel)
    # 2026-11-14 结构冻结：本批不允许增写或改写任何归档文件。
    # 新维护批次只有取得用户明确的结构冻结例外授权后，才能另议归档路径。
    demand(not archived, '当前冻结维护分支不得改写旧归档或新增归档文件；'
           '须先按正式维护流程取得同批归档授权：' + str(archived))
    demand(not unregistered, '修改了未登记当前准备哈希的系统文件；先按维护流程处理：' + str(unregistered))
    demand(not mismatched, '本分支修改的准备文件 SHA256 与当前版本清单不符：' + str(mismatched))
    # 结论写成“所有准备文件哈希一致”前，必须验证全量清单，不能只核本次差分。
    all_mismatched = []
    for rel, expected_hash in prepared.items():
        target = (ROOT / '系统原件' / rel).resolve()
        system = (ROOT / '系统原件').resolve()
        if not target.is_relative_to(system) or not target.is_file():
            all_mismatched.append(rel)
            continue
        if hashlib.sha256(target.read_bytes()).hexdigest() != expected_hash:
            all_mismatched.append(rel)
    demand(not all_mismatched, '当前版本清单存在缺失、越界或哈希不符的准备文件：'
           + str(all_mismatched[:20]) + ('（其余略）' if len(all_mismatched) > 20 else ''))
    baseline = json.loads((ROOT / '开课简报基准.json').read_text(encoding='utf-8-sig'))
    return dict(passed=True, scope='只读维护隔离检查，不是当前正式授课验收',
                branch=branch, maintenanceBase=base, latestMain=remote,
                mainAdvanced=needs_rebase, recheckRequiredBeforeMerge=needs_rebase,
                changed=changed, learningFactsUntouched=True, teachingLockUntouched=True,
                currentPreparationHashesMatch=True, preparationFilesChecked=len(prepared),
                pendingRuleReviewEntries=len(baseline.get('pending', [])),
                independentReviewCompleted=False,
                formalTeachingReady=False, mergeAuthorized=False)


def check_n1_cli_contract():
    """实际验证 N1 CLI 的拒绝/通过退出码；不写课堂状态。"""
    script = ROOT / '系统原件/方案/课堂执行/N1发送负载核验.py'
    cases = (
        (dict(phase='independent', questionIds=[], text='答案为 1', attachments=[]), False),
        (dict(phase='teaching', questionIds=[], text='普通教学说明', attachments=[]), True),
    )
    with tempfile.TemporaryDirectory(prefix='math2-n1-preflight-') as tmp:
        p = Path(tmp) / 'payload.json'
        for payload, expected in cases:
            p.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
            r = subprocess.run([sys.executable, '-B', str(script), str(p)],
                               cwd=ROOT, capture_output=True, text=True)
            try:
                result = json.loads(r.stdout)
            except (ValueError, TypeError) as exc:
                raise RuntimeError('N1发送核验没有输出有效 JSON；停止接手。') from exc
            demand(result.get('pass') is expected and (r.returncode == 0) is expected,
                   'N1发送核验的 pass/退出码不一致或放行了提示泄漏；停止接手。')
    return len(cases)


def check():
    if (ROOT / '原件清单.json').is_file():
        commands = [
            ('-I', '-B', '工具/仓库续接核验.py'),
            ('-B', '接收核验.py', '--resume'),
            ('-B', 'phone_runtime.py', 'ready'),
        ]
    elif (ROOT / '831-base-manifest.json').is_file():
        # 构造期的模型政策验收冻结未开课运行账，不能用于日常学习后的保存。
        # 仓库核验本身会读取现行准入，并允许可信运行账及指定学习档案变化。
        commands = [('-I', '-B', '手机仓库核验.py', str(ROOT))]
    else:
        raise RuntimeError('无法识别系统清单。')
    for args in commands:
        result = json.loads(run(sys.executable, *args))
        demand(result.get('passed') is True, f'核验未通过：{args[-1]}。先诊断，不推送。')
    return len(commands) + check_n1_cli_contract()


SESSION_FILE = git_dir() / 'math2-teaching-session'


def render_card():
    """完整生成开课简报；失败时拒绝继续接手，不能只打印警告。"""
    r = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve().parent / '开课简报.py')],
                       capture_output=True, text=True)
    demand(r.returncode == 0, f'开课简报生成失败，拒绝接手：{r.stderr[-300:]}')
    demand(r.stdout.strip(), '开课简报输出为空，拒绝接手。')
    lines = r.stdout.splitlines()
    for heading in ('## 一、当前状态与恢复位置', '## 二、规则变化检查',
                    '## 三、必守规则摘要', '## 四、用户约定与发送前核对',
                    '## 五、', '## 六、学习状态', '## 七、按需必读', '## 八、接手报告'):
        demand(any(line.startswith(heading) for line in lines),
               '开课简报缺少必需章节，拒绝接手：' + heading)
    for line in lines:
        demand(not line.startswith(('- **冲突：', '- **缺失：', '**缺失：教学规则.md')),
               '开课简报存在真实学习停点/规则缺失或冲突，拒绝接手：' + line[:180])
        demand(not (line.startswith('- ') and '：文件缺失：' in line),
               '开课简报列出的规则文件缺失，拒绝接手：' + line[:180])
    return r.stdout


def print_card(card=None):
    """只展示已核验简报，避免授课权提交后再次调用生成器。"""
    if card is None:
        card = render_card()
    print('\n----- 开课简报（新会话必须完整读，首条回复按第八节报告）-----')
    print(card)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    start = sub.add_parser('start')
    start.add_argument('--actor', required=True, choices=['GPT', 'Claude'], help='领取授课权')
    start.add_argument('--takeover', default='', help='上一会话未释放时，写明用户确认放弃或已补记的原因')
    sub.add_parser('check')
    sub.add_parser('maintenance-audit', help='只读核对维护分支隔离与已改准备字节，不授课、不验收')
    sub.add_parser('card', help='只打印开课简报，不动授课权')
    save = sub.add_parser('save')
    save.add_argument('--base', required=True, help='start 或上一次 save 输出的 nextBase')
    save.add_argument('--actor', required=True, choices=['GPT', 'Claude'])
    save.add_argument('--message', required=True)
    save.add_argument('--dry-run', action='store_true')
    save.add_argument('--release', action='store_true', help='换端或日末：保存同时释放授课权')
    save.add_argument('files', nargs='*', help='明确列出的仓库相对文件路径；禁止目录和通配符')
    args = parser.parse_args()
    if args.action == 'card':
        print_card()
        return
    if args.action == 'check':
        print(json.dumps(dict(passed=True, checks=check()), ensure_ascii=False))
        return
    if args.action == 'maintenance-audit':
        print(json.dumps(audit_maintenance_branch(), ensure_ascii=False, indent=2))
        return
    if args.action == 'start':
        require_formal_checkout()
        clean()
        remote = remote_head()
        git('merge-base', '--is-ancestor', 'HEAD', remote)
        git('merge', '--ff-only', remote)
        count = check()
        card = render_card()  # 授课权写入前核验简报，失败不写锁。
        clean()
        base = git('rev-parse', 'HEAD')
        lock = lock_at(base)
        holder = lock.get('holder')
        if mine(lock, args.actor):
            print(json.dumps(dict(passed=True, base=base, nextBase=base, checks=count, lock=public(lock),
                                  heldByThisSession=bool(args.actor)), ensure_ascii=False))
            print_card(card)
            return
        if holder:
            demand(bool(args.takeover.strip()),
                   f'授课权仍在{holder}的另一会话（自{lock.get("since")}起），没有保存释放。请先回到那里保存并释放；'
                   '若用户确认那边最后保存后的内容已放弃或已带来补记，再加 --takeover "原因" 接管。')
        token = secrets.token_hex(16)
        event = dict(event='takeover' if holder else 'claim', actor=args.actor, at=now(),
                     previousHolder=holder, reason=args.takeover.strip() or None)
        new = dict(holder=args.actor, since=event['at'], sessionHash=token_hash(token),
                   history=lock.get('history', []) + [event])
        try:
            write_lock(new)
            card = render_card()  # 临时新锁状态核验；失败恢复锁，不创建提交。
            git('add', '--', LOCK)
            git('commit', '-m', f'授课权：{args.actor}接手\n\nTeaching-Client: {args.actor}')
        except Exception:
            restore_lock(base)
            raise
        SESSION_FILE.write_text(token, encoding='utf-8')
        commit = push_and_readback()
        print(json.dumps(dict(passed=True, base=commit, nextBase=commit, checks=count, lock=public(new),
                              heldByThisSession=True), ensure_ascii=False))
        print_card(card)
        return
    # save
    require_formal_checkout()
    demand(git('rev-parse', 'HEAD') == args.base, '本地提交与 --base 不同；保留修改并重新核对。')
    demand(remote_head() == args.base, '另一端已更新 main；保留本地修改，合并并核对真实学习事实后重新核验，禁止强推。')
    demand(not git('diff', '--cached', '--name-only'), '暂存区已有内容；先人工核对，禁止混入别的提交。')
    lock = lock_at(args.base)
    demand(mine(lock, args.actor),
           f'授课权不在本会话（当前：{lock.get("holder")}）；先 start --actor 领取，不能替另一端写入。')
    files = set(args.files)
    demand(LOCK not in files, '授课权.json 只能由 start/save --release 写入，不能列入保存。')
    for name in files:
        q = Path(name)
        demand(not q.is_absolute() and '..' not in q.parts and q.parts and q.parts[0] != '.git', '文件路径无效。')
        target = ROOT / q
        demand(target.resolve().is_relative_to(ROOT) and not target.is_symlink() and not target.is_dir(), '只允许仓库内明确文件。')
    changed = set(filter(None, git('diff', '--name-only', '-z').split('\0')))
    changed.update(filter(None, git('ls-files', '--others', '--exclude-standard', '-z').split('\0')))
    demand(LOCK not in changed, '工作区的授课权文件被改动；先恢复为 base 版本，禁止手改。')
    demand((changed or args.release) and changed <= files, '没有变更，或还有未列入的变更；核清全部文件后再保存。')
    def snapshot():
        return (git('status', '--porcelain', '-z'), {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            if (ROOT / name).is_file() else None for name in files})
    before = snapshot()
    count = check()
    demand(snapshot() == before, '核验期间文件发生变化；停止保存，请重新核验。')
    planned = sorted(changed | ({LOCK} if args.release else set()))
    if args.dry_run:
        print(json.dumps(dict(passed=True, dryRun=True, checks=count, files=planned, release=args.release),
                         ensure_ascii=False))
        return
    try:
        if args.release:
            at = now()
            write_lock(dict(holder=None, since=None,
                            history=lock.get('history', []) + [dict(event='release', actor=args.actor, at=at)],
                            releasedBy=args.actor, releasedAt=at))
        stage = sorted(files | ({LOCK} if args.release else set()))
        git('add', '--', *stage)
        demand(snapshot()[1] == before[1] and not git('diff', '--name-only'),
               '暂存期间文件发生变化；人工核对后重新核验。')
        demand(set(filter(None, git('diff', '--cached', '--name-only', '-z').split('\0'))) == set(planned),
               '暂存文件集合变化；先人工核对。')
        git('commit', '-m', args.message + '\n\nTeaching-Client: ' + args.actor)
    except Exception:
        # 提交前失败：撤销暂存、锁恢复为 base 版本，保留其他修改，可直接重试
        restore_lock(args.base)
        raise
    if args.release:
        SESSION_FILE.unlink(missing_ok=True)
    commit = push_and_readback()
    print(json.dumps(dict(passed=True, pushed=True, commit=commit, nextBase=commit, checks=count,
                          released=args.release), ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, TypeError, KeyError, OSError, AssertionError) as exc:
        print(json.dumps(dict(passed=False, error=str(exc)), ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
