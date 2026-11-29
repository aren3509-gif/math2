"""整理一份原生多稿正式包，或多份单稿正式包。位置参数为输出目录、正式包文件。"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from 审查回执底稿 import make_template


ITEMS = '\n逐项（每项都要答）：\n'
POINTS = '\n逐处（每处都要核）：\n'
ITEM_START = re.compile(r'(?m)(?=^- [^：\n]+：)')


def digest(data):
    return hashlib.sha256(data).hexdigest()


DRAFT_START = re.compile(r'^## 草稿 (.+)$', re.M)


def split_draft(text):
    # 现行正式包每稿以第二段考核的结束行收尾，不能把半份考核当成完整原文。
    if not re.search(r'\n>>>\n*\Z', text):
        raise ValueError('草稿段尾截断或有额外内容，请重新取完整审查包')
    template = make_template(text)
    prefix, items = text.split(ITEMS, 1)
    items, suffix = items.split(POINTS, 1)
    blocks = [block for block in ITEM_START.split(items) if block]
    return text.encode(), template, prefix + ITEMS, blocks, POINTS + suffix


def read_source(path, expected_hash):
    data = path.read_bytes()
    if expected_hash is not None and digest(data) != expected_hash:
        raise ValueError(f'{path.name} 原包 SHA256 与已知指纹不同')
    text = data.decode('utf-8')
    starts = list(DRAFT_START.finditer(text))
    if not starts:
        raise ValueError(f'{path.name} 缺少草稿起点')
    # 单稿仍是原来的完整包。原生批包的前言只出现一次，各节仅取真实原文。
    preamble = text[:starts[0].start()] if len(starts) > 1 else ''
    sections = []
    for index, start in enumerate(starts):
        begin = start.start() if len(starts) > 1 else 0
        end = starts[index + 1].start() if index + 1 < len(starts) else len(text)
        section = text[begin:end]
        if len(starts) > 1 and not section.endswith('\n>>>\n\n'):
            raise ValueError(f'{start[1]} 缺少正式批包的完整段尾')
        sections.append((start[1], split_draft(section)))
    return data, preamble, sections


def group_adjacent(packets):
    # 一起出现且顺序一致的连续条文合为一个文件，审查者无需逐条打开。
    before, after = defaultdict(set), defaultdict(set)
    for _, _, _, blocks, _ in packets:
        for previous, block, following in zip([None, *blocks], blocks, [*blocks[1:], None]):
            before[block].add(previous)
            after[block].add(following)
    grouped = []
    for data, template, prefix, blocks, suffix in packets:
        runs = []
        for index, block in enumerate(blocks):
            if index and before[block] == {blocks[index - 1]} and after[blocks[index - 1]] == {block}:
                runs[-1] += block
            else:
                runs.append(block)
        grouped.append((data, template, prefix, runs, suffix))
    return grouped


def organize(paths, destination, expected_hashes=None):
    if expected_hashes is not None and len(paths) != len(expected_hashes):
        raise ValueError('指定原包 SHA256 时，须按输入顺序为每个原包各提供一个')
    sources = [read_source(path, checksum) for path, checksum in
               zip(paths, expected_hashes or [None] * len(paths))]
    return organize_sources(paths, sources, destination)


def organize_sources(paths, sources, destination):
    """用已解析的正式包整理目录，原包索引指向交付后仍可读取的位置。"""
    packets = [packet for _, _, sections in sources for _, packet in sections]
    if len(packets) < 2:
        raise ValueError('至少需要两份不同的草稿：提供一份多稿正式包或多份单稿正式包')
    identities = [(p[1]['草稿哈希'], p[1]['图文指纹'], p[1]['规则版本']) for p in packets]
    if len(set(identities)) != len(identities):
        raise ValueError('同一稿件、图文和规则的审查包重复')
    if destination.exists():
        raise ValueError('输出目录已存在，请指定新的临时目录')
    packets = group_adjacent(packets)
    common = Counter(block for packet in packets for block in set(packet[3]))
    manifest = []
    source_bytes = sum(len(data) for data, _, _ in sources)
    repeated_bytes = sum((count - 1) * len(block.encode()) for block, count in common.items())
    with TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / '材料'
        shared = stage / '共用条文'
        shared.mkdir(parents=True)
        shared_names = {}
        instructions = ['# 多稿独立审查阅读目录', '',
                        '每位审查者先顺读本稿待发文字并实看每张图，再按本稿清单顺序读取条文、逐处检查、独立作答考核。'
                        '同一位审查者已在本批读过的共用条文可直接引用，仍须对每稿逐项作出独立判断。', '']
        originals = []
        drafts = []
        for source_index, (path, (original, preamble, sections)) in enumerate(zip(paths, sources), 1):
            entry = {'原包': str(path), '原包SHA256': digest(original), '原包字节': len(original), '顺序': []}
            originals.append(entry)
            if preamble:
                name = f'原包{source_index:02}-前言.txt'
                (stage / name).write_bytes(preamble.encode())
                entry['顺序'].append(name)
                instructions.extend([f'本批第 {source_index} 个原包的前言供本原包各稿共同阅读：[{name}]({name})。', ''])
            drafts.extend((entry, draft) for draft, _ in sections)
        for order, ((entry, draft), packet) in enumerate(zip(drafts, packets), 1):
            data, template, prefix, blocks, suffix = packet
            folder = stage / f'{order:02}'
            folder.mkdir()
            files = []
            private = [prefix]

            def flush_private():
                if private:
                    file = folder / f'{len(files) + 1:02}.txt'
                    file.write_bytes(''.join(private).encode())
                    files.append(file)
                    private.clear()

            for block in blocks:
                if common[block] < 2:
                    private.append(block)
                    continue
                flush_private()
                if block not in shared_names:
                    file = shared / f'{len(shared_names) + 1:02}.txt'
                    file.write_bytes(block.encode())
                    shared_names[block] = file
                files.append(shared_names[block])
            private.append(suffix)
            flush_private()
            if b''.join(file.read_bytes() for file in files) != data:
                raise ValueError(f'{draft} 逐字节还原不一致')
            order_paths = [str(file.relative_to(stage)) for file in files]
            entry['顺序'].extend(order_paths)
            manifest.append({'原包': entry['原包'], '原包SHA256': entry['原包SHA256'],
                             '草稿': draft, '稿段SHA256': digest(data),
                             '草稿哈希': template['草稿哈希'], '图文指纹': template['图文指纹'],
                             '规则版本': template['规则版本'], '顺序': order_paths})
            instructions.extend([f'## 第{order}稿 {draft}', '',
                                 ' → '.join(f'[{name}]({name})' for name in order_paths), ''])
        for item in manifest:
            item['段落SHA256'] = [digest((stage / name).read_bytes()) for name in item['顺序']]
        for entry, (original, _, _) in zip(originals, sources):
            if b''.join((stage / name).read_bytes() for name in entry['顺序']) != original:
                raise ValueError(f'{entry["原包"]} 逐字节还原不一致')
        report = {'原包索引': originals, '原包字节': source_bytes, '共用条文避免重复的字节': repeated_bytes,
                  '共用条文数': len(shared_names), '各稿': manifest}
        (stage / '清单.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        (stage / '阅读顺序.md').write_text('\n'.join(instructions))
        stage.rename(destination)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('输出目录', type=Path)
    parser.add_argument('审查包', type=Path, nargs='+')
    parser.add_argument('--原包SHA256', action='append', help='可重复，按输入顺序核对事先记录的完整原包指纹')
    args = parser.parse_args()
    try:
        result = organize(args.审查包, args.输出目录, args.原包SHA256)
    except (OSError, ValueError, IndexError) as error:
        parser.exit(1, f'无法合并：{error}\n')
    print(json.dumps({key: value for key, value in result.items() if key not in ('各稿', '原包索引')}, ensure_ascii=False))
