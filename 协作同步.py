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
import re
import subprocess
import sys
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
    prep = lock.get('preparationDay')
    demand(prep is None or (holder is not None and type(prep) is int and prep >= 3),
           '备课权的目标课次异常，停止操作。')
    return lock


def scheduled_content_day():
    state = json.loads((ROOT / '系统原件/学习记录/系统状态.json').read_bytes())
    value = state.get('currentTask')
    if value is None or value.get('contentDay') in (None, ''):
        return None
    raw = value['contentDay']
    demand(str(raw).isdecimal() and int(raw) > 0, '当前正式课次日号无效，请核对原始学习状态。')
    return int(raw)


def continuing_reissue_day():
    state = json.loads((ROOT / '系统原件/学习记录/系统状态.json').read_bytes())
    task = state.get('currentTask') or {}
    reissue = task.get('pendingClassroomReissue')
    day = scheduled_content_day()
    if isinstance(reissue, dict) and day is not None and reissue.get('day') == day:
        return day
    return None


def preparation_target():
    day = scheduled_content_day()
    demand(day is not None, '当前学习状态没有排定下一课。')
    demand(day >= 3, '每日整课备课从第3天开始。')
    return day


def preparation_scope(files, day):
    """备课权只提交本课成品、双审及其实际生成的图，学习状态仍由授课权保存。"""
    prefix = f'发送闸门/备课/第{day:02d}天/'
    images = re.compile(rf'发送闸门/会话/草稿/第{day:02d}天/放行配图/[0-9a-f]{{64}}\.png')
    outside = [name for name in files if not (name.startswith(prefix) or images.fullmatch(name))]
    demand(not outside, '本次只领取第%d天备课权，以下不属于当日备课：%s' % (day, '、'.join(sorted(outside))))


def show_preparation(day):
    print(f'当前仅备第{day}天。运行 python3 -B 发送闸门.py 备课清单 --天 {day} 取当天事件和材料范围。')
    print('从本次日结交接核对待改事项，按适用时机逐份出包，交两名本端独立审查者。全包封存后用 save --release 保存。')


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
        if subprocess.run(['git', 'cat-file', '-e', f'{base}:{name}'], cwd=ROOT).returncode == 0:
            git('checkout', base, '--', name)
        else:
            (ROOT / name).unlink(missing_ok=True)


def verify_remote_readback(commit, output):
    readback = output.split()
    demand(readback == [commit, 'refs/heads/main'],
           '推送后远端已变化；本地提交保留，须重新核对远端，不能宣称完成。')


def push_and_readback(commit=None):
    commit = commit or git('rev-parse', 'HEAD')
    git('push', 'origin', f'{commit}:refs/heads/main')
    verify_remote_readback(commit, git('ls-remote', 'origin', 'refs/heads/main'))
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


def clean():
    demand(not git('status', '--porcelain'), '工作区有未保存内容；先核对并保存，禁止覆盖或重置。')


def remote_head():
    git('fetch', '--quiet', 'origin', 'refs/heads/main:refs/remotes/origin/main')
    return git('rev-parse', 'refs/remotes/origin/main')


def bypass_commits():
    """发送闸门建立以后，主线上没有 Teaching-Client 尾注的提交（直接 git 提交，没走 save 的对账）。"""
    first = git('log', '--diff-filter=A', '--format=%H', '--', '发送闸门.py').split()
    if not first:
        return []
    out = []
    for line in git('log', '--format=%h%x09%(trailers:key=Teaching-Client,valueonly,separator=%x2C)%x09%s',
                    f'{first[-1]}..HEAD').splitlines():
        h, client, subj = (line.split('\t') + ['', ''])[:3]
        if client.strip() not in ('GPT', 'Claude'):
            out.append(f'{h} {subj[:30]}')
    return out


def check():
    if (ROOT / '原件清单.json').is_file():
        commands = [
            ('-I', '-B', '工具/仓库续接核验.py'),
            ('-B', '接收核验.py', '--resume'),
            ('-B', 'phone_runtime.py', 'ready'),
        ]
        demand((ROOT / '发送闸门.py').is_file(), '缺少数学二发送闸门，不能核验或保存。')
        commands.append(('-B', '发送闸门.py', '自检', '--json'))
    elif (ROOT / '831-base-manifest.json').is_file():
        # 构造期的模型政策验收冻结未开课运行账，不能用于日常学习后的保存。
        # 仓库核验本身会读取现行准入，并允许可信运行账及指定学习档案变化。
        commands = [('-I', '-B', '手机仓库核验.py', str(ROOT))]
    else:
        raise RuntimeError('无法识别系统清单。')
    for args in commands:
        result = json.loads(run(sys.executable, *args))
        demand(result.get('passed') is True, f'核验未通过：{args[-1]}。先诊断，不推送。')
    return len(commands)


SESSION_FILE = git_dir() / 'math2-teaching-session'
PENDING_SAVE = SESSION_FILE.with_name('math2-pending-save')


def require_no_bypass():
    commits = bypass_commits()
    demand(not commits, '以下提交缺有效 Teaching-Client 尾注，须先核对其是否绕过保存对账：' + '；'.join(commits))


def publish_save(receipt):
    head = git('rev-parse', 'HEAD')
    commit, base = receipt['commit'], receipt['base']
    demand(head == commit and git('rev-parse', commit + '^') == base,
           '本地历史已变化，待推送提交保留，先核对。')
    remote = remote_head()
    demand(remote in (base, commit), '远端已有其他提交，待推送提交和凭据保留，先核对。')
    push_and_readback(commit)
    if receipt['release']:
        SESSION_FILE.unlink(missing_ok=True)
    PENDING_SAVE.unlink()
    result = dict(passed=True, pushed=True, commit=commit, nextBase=commit,
                  checks=receipt['checks'], released=receipt['release'])
    if receipt.get('收件待核'):
        result['收件待核'] = receipt['收件待核']
    if receipt['release']:
        release = lock_at(commit)['history'][-1]
        next_day = release.get('nextPreparationDay')
        if next_day is not None:
            result['nextPreparationDay'] = next_day
            result['nextPreparationCommand'] = f'python3 -B 协作同步.py start --actor {release["actor"]} --备课 {next_day}'
    print(json.dumps(result, ensure_ascii=False))


def print_card(actor=None):
    """开课简报：新会话据此按系统接续，不必整套通读；生成失败不影响授课权。"""
    r = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve().parent / '开课简报.py')],
                       capture_output=True, text=True)
    print('\n----- 开课简报（新会话必须完整读，首条回复按第八节报告）-----')
    print(r.stdout if r.returncode == 0 else f'开课简报生成失败，先诊断再教：{r.stderr[-300:]}')
    if actor:
        receipt = SESSION_FILE.with_name('math2-intake.json')
        receipt.unlink(missing_ok=True)
        match = re.search(r'首条回复向用户报告一行：确认码 ([0-9a-f]{8})｜第(\d+)天｜恢复位置 ([^｜]+)｜本会话类型：[^｜]+｜需读改动的规则文件：([^。\n]+)。', r.stdout)
        demand(r.returncode == 0 and match is not None, '简报缺对应接手信息，不能生成本课接手凭据。')
        code, day, event, changes = match.groups()
        progress = re.search(r'^- 本课接续：([^\n]+)$', r.stdout, re.M)
        demand(progress is not None, '简报缺本课实际放行与下一步，不能生成接手凭据。')
        receipt.write_text(json.dumps({'端':actor,'码':code,'天':int(day),'位置':event,'接续':progress[1],'变更':changes},ensure_ascii=False)+'\n')



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    start = sub.add_parser('start')
    start.add_argument('--actor', required=True, choices=['GPT', 'Claude'], help='领取授课权')
    start.add_argument('--备课', type=int, metavar='N', help='只领取最近实际课次的备课权限')
    start.add_argument('--takeover', default='', help='上一会话未释放时，写明用户确认放弃或已补记的原因')
    sub.add_parser('check')
    card = sub.add_parser('card', help='打印开课简报；已持权的旧检出可登记本次接手依据')
    card.add_argument('--actor', choices=['GPT','Claude'], help='本端已持有效授课权，按当前真实停点重建接手简报凭据')
    save = sub.add_parser('save')
    save.add_argument('--base', required=True, help='start 或上一次 save 输出的 nextBase')
    save.add_argument('--actor', required=True, choices=['GPT', 'Claude'])
    save.add_argument('--message', required=True)
    save.add_argument('--dry-run', action='store_true')
    save.add_argument('--release', action='store_true', help='换端或日末：保存同时释放授课权')
    save.add_argument('--延期附件核验', action='store_true', help='仅限第3天本次经授权的暂停交接')
    save.add_argument('files', nargs='*', help='明确列出的仓库相对文件路径；禁止目录和通配符')
    args = parser.parse_args()
    if args.action == 'card':
        if args.actor:
            base = git('rev-parse', 'HEAD')
            demand(not PENDING_SAVE.exists(), '存在待推送的保存提交，须先按原请求完成读回。')
            lock = lock_at(base)
            demand(mine(lock, args.actor), '当前提交与本检出凭据不能证明本端已经持权。')
            demand(lock.get('preparationDay') is None, '当前仅持备课权，不能登记授课接手凭据。')
            demand(not git('diff', '--name-only', 'HEAD', '--', LOCK), '本地授课权文件有未提交改动。')
            demand(remote_head() == base, '远端基线已变化，保留本地草稿并先核对。')
            require_no_bypass()
            gate = json.loads(run(sys.executable, '-B', '发送闸门.py', '自检', '--json'))
            demand(gate.get('passed') is True, '当前规则或回归尚未通过自检，不能生成有效接手凭据。')
        print_card(args.actor)
        return
    if args.action == 'check':
        print(json.dumps(dict(passed=True, checks=check()), ensure_ascii=False))
        return
    if args.action == 'start':
        demand(not PENDING_SAVE.exists(), '本检出有已核验、待确认推送的提交；请用原 save 命令重试。')
        if args.备课 is not None:
            base = git('rev-parse', 'HEAD')
            own = lock_at(base)
            if own.get('preparationDay') == args.备课 and mine(own, args.actor):
                demand(remote_head() == base, '远端基线已变化，保留已有备课稿并先核对。')
                demand(not git('diff', '--cached', '--name-only'), '暂存区已有内容，先核对待保存文件。')
                changed = set(filter(None, git('diff', '--no-renames', '--name-only', '-z', 'HEAD').split('\0')))
                changed.update(filter(None, git('ls-files', '--others', '--exclude-standard', '-z').split('\0')))
                preparation_scope(changed, args.备课)
                demand(preparation_target() == args.备课, '实际停点已变化，先核对本次备课范围。')
                require_no_bypass()
                print(json.dumps(dict(passed=True, base=base, nextBase=base, lock=public(own),
                                      heldByThisSession=True, pendingPreparationFiles=len(changed)), ensure_ascii=False))
                show_preparation(args.备课)
                return
        clean()
        remote = remote_head()
        git('merge-base', '--is-ancestor', 'HEAD', remote)
        git('merge', '--ff-only', remote)
        require_no_bypass()
        count = check()
        clean()
        base = git('rev-parse', 'HEAD')
        lock = lock_at(base)
        holder = lock.get('holder')
        if args.备课 is not None:
            target = preparation_target()
            demand(args.备课 == target, f'正式学习停点只允许准备第{target}天。')
        if mine(lock, args.actor):
            demand(lock.get('preparationDay') == args.备课, '现有凭据用途不同，请按原用途保存并释放。')
            print(json.dumps(dict(passed=True, base=base, nextBase=base, checks=count, lock=public(lock),
                                  heldByThisSession=bool(args.actor)), ensure_ascii=False))
            if args.备课 is None:
                print_card(args.actor)
            else:
                show_preparation(args.备课)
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
        if args.备课 is not None:
            event['preparationDay'] = args.备课
            new['preparationDay'] = args.备课
        try:
            write_lock(new)
            git('add', '--', LOCK)
            git('commit', '-m', f'授课权：{args.actor}接手\n\nTeaching-Client: {args.actor}')
        except Exception:
            restore_lock(base)
            raise
        SESSION_FILE.write_text(token, encoding='utf-8')
        commit = push_and_readback()
        print(json.dumps(dict(passed=True, base=commit, nextBase=commit, checks=count, lock=public(new),
                              heldByThisSession=True), ensure_ascii=False))
        if args.备课 is None:
            print_card(args.actor)
        else:
            SESSION_FILE.with_name('math2-intake.json').unlink(missing_ok=True)
            show_preparation(args.备课)
        return
    # save
    request = dict(base=args.base, actor=args.actor, message=args.message, release=args.release,
                   files=sorted(set(args.files)))
    if args.延期附件核验:
        demand(args.release and args.actor == 'GPT', '本次附件延期只适用于 GPT 本次释放授课权。')
        request['deferAttachmentEvidence'] = True
    if PENDING_SAVE.exists():
        receipt = json.loads(PENDING_SAVE.read_text(encoding='utf-8'))
        demand(not args.dry_run and all(receipt.get(k) == v for k, v in request.items()),
               '已有待推送提交；复用原 save 命令（原 base、文件、消息和释放选项，不带 --dry-run）。')
        clean()
        publish_save(receipt)
        return
    demand(git('rev-parse', 'HEAD') == args.base, '本地提交与 --base 不同；保留修改并重新核对。')
    demand(remote_head() == args.base, '另一端已更新 main；保留本地修改，合并并核对真实学习事实后重新核验，禁止强推。')
    require_no_bypass()
    demand(not git('diff', '--cached', '--name-only'), '暂存区已有内容；先人工核对，禁止混入别的提交。')
    lock = lock_at(args.base)
    demand(mine(lock, args.actor),
           f'授课权不在本会话（当前：{lock.get("holder")}）；先 start --actor 领取，不能替另一端写入。')
    files = set(args.files)
    preview_evidence = {}
    receipts = {}
    if lock.get('preparationDay') is None and args.actor == 'GPT' and (ROOT / '原件清单.json').is_file():
        from 发送闸门 import automatic_readback_files
        receipts = automatic_readback_files(args.actor, preview=args.dry_run)
        files.update(receipts)
        if args.dry_run:
            preview_evidence = {p: cached for p, cached in receipts.items() if not (ROOT / p).exists()}
    save_workspace(args, request, lock, files, preview_evidence, receipts)


def save_workspace(args, request, lock, files, preview_evidence, receipts):
    demand(LOCK not in files, '授课权.json 只能由 start/save --release 写入，不能列入保存。')
    for name in files:
        q = Path(name)
        demand(not q.is_absolute() and '..' not in q.parts and q.parts and q.parts[0] != '.git', '文件路径无效。')
        target = ROOT / q
        demand(target.resolve().is_relative_to(ROOT) and not target.is_symlink() and not target.is_dir(), '只允许仓库内明确文件。')
    changed = set(filter(None, git('diff', '--no-renames', '--name-only', '-z').split('\0')))
    changed.update(filter(None, git('ls-files', '--others', '--exclude-standard', '-z').split('\0')))
    changed.update(preview_evidence)
    demand(LOCK not in changed, '工作区的授课权文件被改动；先恢复为 base 版本，禁止手改。')
    demand((changed or args.release) and changed <= files, '没有变更，或还有未列入的变更；核清全部文件后再保存。')
    def snapshot():
        return (git('status', '--porcelain', '-z'), {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            if (ROOT / name).is_file() else None for name in files})
    prep_day = lock.get('preparationDay')
    handoff_only = args.release and prep_day is None and changed <= receipts.keys()
    if prep_day is not None:
        demand(prep_day == preparation_target(), '正式课次已经变化，先重新核对备课任务。')
        preparation_scope(files, prep_day)
    before = snapshot()
    count = check()
    if (ROOT / '发送闸门.py').is_file():   # 日结类条目做成保存前硬条件；每次保存都对账（防绕开闸门）
        if prep_day is None:
            # 已保存的同课换会话只释放授课权。若有新变更，仍按完整日结处理。
            mode = [] if args.release and not handoff_only else ['--只对账']
            action = ['日结检查', '--json', *mode]
            if args.延期附件核验:
                action.append('--延期附件核验')
        else:
            demand(not args.延期附件核验, '备课保存不能延期实发附件核验。')
            action = ['备课检查', '--天', str(prep_day), '--json']
            if args.release:
                action.append('--完成')
        if preview_evidence:
            from 发送闸门 import day_end_problems
            issues = day_end_problems(sorted(files), recon_only=bool(mode),
                                      defer_attachment_evidence=args.延期附件核验, preview_evidence=preview_evidence)
            day_end = {'passed': not issues, 'problems': issues}
        else:
            out = run(sys.executable, '-B', '发送闸门.py', *action, '--文件', *sorted(files))
            day_end = json.loads(out.strip().splitlines()[-1])
        title = '备课检查' if prep_day is not None else ('日结检查' if not mode else '保存前对账')
        demand(day_end.get('passed') is True, title + '未通过，补齐后再保存：'
               + '；'.join(day_end.get('problems', [])))
        count += 1
    demand(snapshot() == before, '核验期间文件发生变化；停止保存，请重新核验。')
    planned = sorted(changed | ({LOCK} if args.release else set()))
    pending = {}
    if (ROOT / '原件清单.json').is_file():
        from 发送闸门 import pending_receipt_status
        outstanding = pending_receipt_status(preview_evidence.values())
        if outstanding:
            pending['收件待核'] = outstanding
    if args.dry_run:
        print(json.dumps(dict(passed=True, dryRun=True, checks=count, files=planned, release=args.release, **pending),
                         ensure_ascii=False))
        return
    try:
        if args.release:
            at = now()
            release = dict(event='release', actor=args.actor, at=at)
            if prep_day is not None:
                release['preparationDay'] = prep_day
            elif args.延期附件核验:
                release['continuingDay'] = 3
                release['attachmentEvidenceDeferred'] = True
            elif '交接状态.md' in changed and (ROOT / '系统原件/学习记录/系统状态.json').is_file():
                next_day = scheduled_content_day()
                continuing_day = continuing_reissue_day()
                if continuing_day is not None:
                    release['continuingDay'] = continuing_day
                elif next_day is not None and next_day >= 3:
                    release['nextPreparationDay'] = next_day
                    release['handoffSha256'] = hashlib.sha256((ROOT / '交接状态.md').read_bytes()).hexdigest()
            write_lock(dict(holder=None, since=None,
                            history=lock.get('history', []) + [release],
                            releasedBy=args.actor, releasedAt=at))
        stage = sorted(files | ({LOCK} if args.release else set()))
        git('--literal-pathspecs', 'add', '--', *stage)
        demand(snapshot()[1] == before[1] and not git('diff', '--name-only'),
               '暂存期间文件发生变化；人工核对后重新核验。')
        demand(set(filter(None, git('diff', '--cached', '--no-renames', '--name-only', '-z').split('\0'))) == set(planned),
               '暂存文件集合变化；先人工核对。')
        git('commit', '-m', args.message + '\n\nTeaching-Client: ' + args.actor)
    except Exception:
        # 提交前失败：撤销暂存、锁恢复为 base 版本，保留其他修改，可直接重试
        restore_lock(args.base)
        raise
    receipt = dict(request, commit=git('rev-parse', 'HEAD'), checks=count, **pending)
    pending_temp = PENDING_SAVE.with_suffix('.tmp')
    pending_temp.write_text(json.dumps(receipt, ensure_ascii=False) + '\n', encoding='utf-8')
    pending_temp.replace(PENDING_SAVE)
    publish_save(receipt)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, OSError) as exc:
        print(json.dumps(dict(passed=False, error=str(exc)), ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
