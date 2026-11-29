"""把多份正式审查包中完全相同的逐项原文合在一起阅读。只写临时阅读材料。"""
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


def split_packet(path):
    data = path.read_bytes()
    text = data.decode('utf-8')
    template = make_template(text)
    prefix, items = text.split(ITEMS, 1)
    items, suffix = items.split(POINTS, 1)
    blocks = [block for block in ITEM_START.split(items) if block]
    return data, template, prefix + ITEMS, blocks, POINTS + suffix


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


def organize(paths, destination):
    if len(paths) < 2:
        raise ValueError('至少需要两份不同的正式审查包')
    packets = [split_packet(path) for path in paths]
    identities = [(p[1]['草稿哈希'], p[1]['图文指纹'], p[1]['规则版本']) for p in packets]
    if len(set(identities)) != len(identities):
        raise ValueError('同一稿件、图文和规则的审查包重复')
    if destination.exists():
        raise ValueError('输出目录已存在，请指定新的临时目录')
    packets = group_adjacent(packets)
    common = Counter(block for packet in packets for block in set(packet[3]))
    manifest = []
    source_bytes = sum(len(p[0]) for p in packets)
    repeated_bytes = sum((count - 1) * len(block.encode()) for block, count in common.items())
    with TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / '材料'
        shared = stage / '共用条文'
        shared.mkdir(parents=True)
        shared_names = {}
        instructions = ['# 多稿独立审查阅读目录', '',
                        '每位审查者先顺读本稿待发文字并实看每张图，再按本稿清单顺序读取条文、逐处检查、独立作答考核。'
                        '同一位审查者已在本批读过的共用条文可直接引用，仍须对每稿逐项作出独立判断。', '']
        for order, (path, packet) in enumerate(zip(paths, packets), 1):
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
                raise ValueError(f'{path.name} 逐字节还原不一致')
            order_paths = [str(file.relative_to(stage)) for file in files]
            manifest.append({'原包': str(path), '原包SHA256': digest(data),
                             '草稿哈希': template['草稿哈希'], '图文指纹': template['图文指纹'],
                             '规则版本': template['规则版本'], '顺序': order_paths})
            instructions.extend([f'## 第{order}稿 {path.name}', '',
                                 ' → '.join(f'[{name}]({name})' for name in order_paths), ''])
        for item in manifest:
            item['段落SHA256'] = [digest((stage / name).read_bytes()) for name in item['顺序']]
        report = {'原包字节': source_bytes, '共用条文避免重复的字节': repeated_bytes,
                  '共用条文数': len(shared_names), '各稿': manifest}
        (stage / '清单.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        (stage / '阅读顺序.md').write_text('\n'.join(instructions))
        stage.rename(destination)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('输出目录', type=Path)
    parser.add_argument('审查包', type=Path, nargs='+')
    args = parser.parse_args()
    try:
        result = organize(args.审查包, args.输出目录)
    except (OSError, ValueError, IndexError) as error:
        parser.exit(1, f'无法合并：{error}\n')
    print(json.dumps({key: value for key, value in result.items() if key != '各稿'}, ensure_ascii=False))
