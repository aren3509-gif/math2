"""核验教学演练检出、Git 推送去向以及同课独立授课凭据及备课交接来源。"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
from tempfile import gettempdir

LIVE_ROOT = Path(__file__).resolve().parents[1]
SESSION_DIR = Path('发送闸门/会话')
TEMP_ROOT = Path(gettempdir()).resolve()
HANDOFF_RECOVERY = '请以真实检出的已保存交接及必要提交历史重建隔离夹具，再用正常入口重新出包。'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def git(root, *args):
    result = subprocess.run(['git', *args], cwd=root, capture_output=True, text=True)
    require(result.returncode == 0, 'Git 元数据核验失败，请检查检出与远端配置。')
    return result.stdout.rstrip('\n')


def git_dirs(root):
    require(Path(git(root, 'rev-parse', '--show-toplevel')).resolve() == root,
            '请指定完整的 Git 工作树根目录。')
    return tuple(Path(p).resolve() for p in git(
        root, 'rev-parse', '--path-format=absolute', '--git-dir', '--git-common-dir',
    ).splitlines())


def overlap(first, second):
    return first.is_relative_to(second) or second.is_relative_to(first)


def remote_urls(root, *, push=False):
    mode = ['--push'] if push else []
    for name in git(root, 'remote').splitlines():
        yield from git(root, 'remote', 'get-url', *mode, '--all', '--', name).splitlines()


def check_remotes(live, rehearsal, live_dirs):
    live_destinations = [
        (live / url).resolve() for url in (*remote_urls(live), *remote_urls(live, push=True))
        if url.startswith(('/', './', '../'))
    ]
    for url in remote_urls(rehearsal, push=True):
        if url == '/dev/null':
            continue
        require(url.startswith(('/', './', '../')), '演练 Git 远端可推送到外部地址。')
        target = (rehearsal / url).resolve()
        require(target != TEMP_ROOT and target.is_relative_to(TEMP_ROOT)
                and not any(overlap(target, root) for root in
                            (live, rehearsal, *live_dirs, *live_destinations))
                and (target / 'HEAD').is_file()
                and git(target, 'rev-parse', '--is-bare-repository') == 'true'
                and Path(git(target, 'rev-parse', '--path-format=absolute', '--git-common-dir'))
                .resolve() == target,
                '演练推送目标必须是独立的临时裸仓，或设置为 /dev/null。')


def authority(sync, root, git_dir, label):
    sync.ROOT = root
    sync.SESSION_FILE = git_dir / 'math2-teaching-session'
    try:
        lock = sync.lock_at('HEAD')
        require(sync.SESSION_FILE.is_file() and not sync.SESSION_FILE.is_symlink()
                and sync.SESSION_FILE.stat().st_nlink == 1
                and lock.get('holder') and sync.mine(lock, lock['holder'])
                and lock.get('preparationDay') is None,
                '授课凭据无效。')
        day = sync.scheduled_content_day()
        pointer = json.loads((root / SESSION_DIR / '当前.json').read_bytes())['天']
        require(type(pointer) is int and day == pointer, '排定课次与当前课堂不一致。')
        session = json.loads((root / SESSION_DIR / f'第{day:02d}天.json').read_bytes())
        require(type(session['天']) is int and session['天'] == day, '课堂文件课次不一致。')
        return lock['sessionHash'], day
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError):
        raise RuntimeError(f'{label}的授课令牌、已提交授课权或当前课次核验失败。') from None


def load_local_module(root, name):
    spec = importlib.util.spec_from_file_location('_isolation_' + name, root / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def preparation_digest(root, day, label):
    try:
        gate = load_local_module(root, '发送闸门')
        digest, _ = gate.preparation_handoff(day)
        require(isinstance(digest, str) and len(digest) == 64
                and all(char in '0123456789abcdef' for char in digest), '交接摘要格式有误。')
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ImportError,
            RuntimeError, SyntaxError, SystemExit):
        raise RuntimeError(f'{label}无法计算第{day}天已保存的备课交接摘要。{HANDOFF_RECOVERY}') from None
    return digest


def check(rehearsal, *, live=LIVE_ROOT):
    live, rehearsal = Path(live).resolve(), Path(rehearsal).resolve()
    require(not overlap(live, rehearsal), '真实工作树和演练工作树必须位于独立目录。')
    local_git_env = git(live, 'rev-parse', '--local-env-vars').splitlines()
    require(not any(name in os.environ for name in local_git_env + ['GIT_CONFIG']),
            '请清除覆盖 Git 检出或仓库配置的环境变量后再演练。')
    live_dirs, rehearsal_dirs = git_dirs(live), git_dirs(rehearsal)
    require(not any(overlap(a, b) for a in live_dirs for b in rehearsal_dirs)
            and rehearsal_dirs == (rehearsal / '.git', rehearsal / '.git'),
            '演练须使用独立的实际 Git 目录，不能共享工作树元数据。')
    check_remotes(live, rehearsal, live_dirs)
    sync = load_local_module(live, '协作同步')
    live_session, live_day = authority(sync, live, live_dirs[0], '真实检出')
    rehearsal_session, rehearsal_day = authority(sync, rehearsal, rehearsal_dirs[0], '演练检出')
    require(live_session != rehearsal_session, '真实检出和演练检出使用了同一授课令牌或会话。')
    require(live_day == rehearsal_day, '真实检出和演练检出的当前课次不同。')
    live_digest = preparation_digest(live, live_day, '真实检出')
    rehearsal_digest = preparation_digest(rehearsal, rehearsal_day, '演练检出')
    require(live_digest == rehearsal_digest,
            f'第{live_day}天备课交接来源不一致（真实 {live_digest[:16]}，'
            f'演练 {rehearsal_digest[:16]}）。{HANDOFF_RECOVERY}')
    return rehearsal_day


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rehearsal', type=Path, help='演练检出根目录')
    parser.add_argument('--live', type=Path, default=LIVE_ROOT, help='真实检出根目录，模拟测试可替换')
    args = parser.parse_args()
    try:
        day = check(args.rehearsal, live=args.live)
    except RuntimeError as exc:
        parser.exit(1, f'演练隔离核验失败：{exc}\n')
    except (OSError, ValueError):
        parser.exit(1, '演练隔离核验失败：无法读取检出元数据或本地协作入口。\n')
    print(f'第{day}天演练隔离核验通过。')
