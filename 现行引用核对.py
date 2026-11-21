"""核实现行 Markdown 中相对文件链接的目标。历史副本按其产生时的版本回放。"""
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit


HISTORY_DIRS = {'整理记录', '历史', '修改前', '过程证据', '会话', '回归', '归档'}
INLINE_LINK = re.compile(r'!?\[[^\]\n]*\]\(\s*(?:<([^>]+)>|([^()\s]+(?:\([^()]*\)[^()\s]*)*))\s*\)')
INLINE_CODE = re.compile(r'(?P<ticks>`+).*?(?P=ticks)')


def local_links(text):
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', line)
        if marker:
            prefix, rest = marker.groups()
            if fence is None:
                fence = prefix
            elif prefix[0] == fence[0] and len(prefix) >= len(fence) and not rest.strip():
                fence = None
            continue
        if fence:
            continue
        for match in INLINE_LINK.finditer(INLINE_CODE.sub('', line)):
            url = match[1] or match[2]
            if not url or url.startswith(('#', '/', '\\')):
                continue
            link = urlsplit(url)
            if not link.scheme and link.path:
                yield number, unquote(link.path), match[0].startswith('!')


def missing_references(root):
    root = Path(root).resolve()
    files = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '-z', '--', '*.md', '*.markdown'],
                           cwd=root, capture_output=True, check=True)
    problems = []
    for name in dict.fromkeys(files.stdout.decode().split('\0')):
        path = root / name
        if not name or HISTORY_DIRS.intersection(Path(name).parts) or not path.is_file():
            continue
        text = path.read_text(encoding='utf-8-sig')
        draft = (path.relative_to(root).parts[:2] == ('发送闸门', '备课')
                 and text.startswith('---\n') and '\n类型：' in text.split('\n---\n', 1)[0])
        for line, target, image in local_links(text):
            if draft and image:
                # 课堂草稿的图由发送程序从仓库或系统原件取，普通文档链接仍从文件所在处取。
                candidates = (root / target, root / '系统原件' / target)
                dest = next((p for p in candidates if p.is_file()), candidates[0]).resolve()
            else:
                dest = (path.parent / target).resolve()
            if not dest.exists():
                problems.append(f'{name} 第{line}行引用的本地文件不存在：{target}')
            elif dest.is_relative_to(root):
                rel = dest.relative_to(root)
                if '修改前' in rel.parts:
                    problems.append(f'{name} 第{line}行仍指向修改前副本：{target}')
                elif (rel.parts[:2] == ('发送闸门', '备课') and len(rel.parts) == 4
                      and (dest.parent / '修订' / dest.name).is_file()):
                    problems.append(f'{name} 第{line}行直指已替换备课稿：{target}')
    return problems


if __name__ == '__main__':
    errors = missing_references(Path(__file__).resolve().parent)
    print('\n'.join(errors) if errors else '现行文档的相对文件链接已核实。')
    raise SystemExit(bool(errors))
