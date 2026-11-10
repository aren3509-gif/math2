"""Claude端路径适配；只在内存中处理两处旧图片根，不改系统原件。"""
from pathlib import Path
import argparse
import contextlib
import hashlib
import importlib.machinery
import json
import re
import sys

BASE = Path(__file__).resolve().parent
ROOT = BASE / '系统原件'
OLD_ROOT = 'D:/ChatGPT/数二手册/带学系统/'
TOOLS = {
    'ready': '方案/系统维护/当前叙述核验.py',
    't1': '方案/课堂执行/T1课堂任务.py',
    't3': '方案/课堂执行/T3概念课堂.py',
    's2': '资料/教学备课母本/N1训练与补救/S2训练执行.py',
    'rf7': '方案/课堂执行/RF7完整复练.py',
}
PATCHES = {
    TOOLS['t1']: ('target=match[1].strip(\'<> \')', "target=match[1].strip('<> ');target=__phone_target(target, ROOT)"),
    TOOLS['s2']: ('target=match[1].strip(\'<> \')', "target=match[1].strip('<> ');target=__phone_target(target, ROOT)"),
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def target(value, root):
    normalized = value.replace('\\', '/')
    current_prefix = Path(root).resolve().as_posix().rstrip('/') + '/'
    if normalized.casefold().startswith(current_prefix.casefold()):
        asset = Path(normalized).resolve()
        if not asset.is_relative_to(Path(root).resolve()) or not asset.is_file():
            raise ValueError('当前图片路径缺失或越界：' + value)
        return asset.as_posix()
    if normalized.casefold().startswith(OLD_ROOT.casefold()):
        asset = (Path(root) / normalized[len(OLD_ROOT):]).resolve()
        if not asset.is_relative_to(Path(root).resolve()) or not asset.is_file():
            raise ValueError('原安装图片映射缺失或越界：' + value)
        return asset.as_posix()
    if re.match(r'^[A-Za-z]:[/\\]', value):
        raise ValueError('存在未获准的系统外Windows路径')
    return value


def transformed(path):
    path = Path(path).resolve()
    rel = path.relative_to(ROOT.resolve()).as_posix()
    text = path.read_text(encoding='utf-8-sig')
    if rel in PATCHES:
        manifest = json.loads((BASE / '原件清单.json').read_text(encoding='utf-8'))
        if sha(path) != manifest['files'][rel]['sha256']:
            raise ValueError('路径适配所依赖的原件已变，停止执行：' + rel)
        before, after = PATCHES[rel]
        if text.count(before) != 1:
            raise ValueError('路径适配锚点不唯一，停止执行：' + rel)
        # 放在原来import语句之后；不改变原模块的__file__、根定位或权限门槛。
        text = text.replace(before, after, 1)
        text = 'from phone_runtime import target as __phone_target\n' + text
    return compile(text, str(path), 'exec')


@contextlib.contextmanager
def loader():
    """兼顾T1等入口在内部再次加载S2；作用域结束立即恢复宿主。"""
    original = importlib.machinery.SourceFileLoader.get_code

    def get_code(self, fullname):
        path = Path(self.path).resolve()
        if path.is_relative_to(ROOT.resolve()) and path.relative_to(ROOT.resolve()).as_posix() in PATCHES:
            return transformed(path)
        return original(self, fullname)

    # Linux适配：原件JSON在Windows写入的相对路径用反斜杠分隔；仅在本作用域内把路径拼接中的'\'视作'/'。
    import pathlib
    pure = pathlib.PurePath
    saved = (pure.__truediv__, pure.__rtruediv__, pure.joinpath)
    fix = lambda v: v.replace('\\', '/') if isinstance(v, str) else v
    pure.__truediv__ = lambda self, key: saved[0](self, fix(key))
    pure.__rtruediv__ = lambda self, key: saved[1](self, fix(key))
    pure.joinpath = lambda self, *keys: saved[2](self, *map(fix, keys))

    importlib.machinery.SourceFileLoader.get_code = get_code
    try:
        yield
    finally:
        importlib.machinery.SourceFileLoader.get_code = original
        pure.__truediv__, pure.__rtruediv__, pure.joinpath = saved


def module(rel, name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    result = importlib.util.module_from_spec(spec)
    with loader():
        spec.loader.exec_module(result)
    return result


def run(tool, args):
    rel = TOOLS[tool]
    path = ROOT / rel
    previous = sys.argv
    sys.argv = [str(path), *args]
    if tool == 'ready' and not args:
        sys.argv.append('--ready')
    try:
        with loader():
            namespace = {'__name__': '__main__', '__file__': str(path), '__package__': None}
            exec(transformed(path), namespace)
    finally:
        sys.argv = previous


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('tool', choices=TOOLS)
    options, rest = ap.parse_known_args()
    run(options.tool, rest)
