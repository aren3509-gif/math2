"""将审查者首次正式提交的原始 JSON 原子写入指定回执路径。仅留存，审查结论由正式闸门判定。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def submit(source, target):
    payload = source.read_bytes()
    document = json.loads(payload)
    if not isinstance(document, dict) or not document.get('审查会话'):
        raise ValueError('请提交含实际审查会话的 JSON 原件')
    if target.suffix != '.json' or source.resolve() == target.resolve():
        raise ValueError('原件与收件位置须为两个不同文件，收件名须以 .json 结尾')
    if target.is_symlink():
        raise ValueError('收件位置不能为符号链接')
    fingerprint = hashlib.sha256(payload).hexdigest()
    # 临时文件同目录完整落盘后再建立目录项。即使并发提交也不会覆盖首份。
    with NamedTemporaryFile(dir=target.parent, delete=False) as held:
        temp = Path(held.name)
        try:
            held.write(payload)
            held.flush()
            os.fsync(held.fileno())
            try:
                os.link(temp, target)
            except FileExistsError:
                if target.is_symlink() or target.read_bytes() != payload:
                    raise ValueError('此处已有不同的首次提交，原件已保留。按正式流程记录退回并换人。') from None
        finally:
            temp.unlink(missing_ok=True)
    return fingerprint


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('审查者原件', type=Path)
    p.add_argument('首次收件位置', type=Path)
    args = p.parse_args()
    try:
        print('已留存原始回执 SHA256', submit(args.审查者原件, args.首次收件位置))
    except (OSError, ValueError) as error:
        p.exit(1, f'未能留存：{error}\n')
