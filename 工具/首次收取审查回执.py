"""留存首次审查原件，或只读核对自写冷读回执的格式及学生输入。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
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


def check_cold(source, student_folder, draft_hash=None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import 发送闸门 as gate

    cold = json.loads(source.read_bytes())
    if not isinstance(cold, dict):
        raise ValueError('冷读回执须为 JSON 对象')
    if not student_folder.is_dir() or student_folder.is_symlink():
        raise ValueError('请指定本稿实际的学生冷读目录')
    files = list(student_folder.iterdir())
    if (not {'待发图文.md', '学生原话.txt', '已学词.txt'} <= {file.name for file in files}
            or any(file.is_symlink() or not file.is_file() for file in files)):
        raise ValueError('学生冷读目录须含待发图文、学生原话、已学词和实际配图文件')
    inputs = {file.name: hashlib.sha256(file.read_bytes()).hexdigest() for file in files}
    problems = []
    actual_hash = cold.get('草稿哈希')
    if ('草稿哈希' in cold or draft_hash is not None) and (
            not isinstance(actual_hash, str) or not re.fullmatch(r'[0-9a-f]{64}', actual_hash)):
        problems.append('草稿哈希须填写派工绑定的完整 SHA256')
    if cold.get('输入SHA256') != inputs:
        problems.append('输入SHA256须与本稿学生冷读目录的文件名和逐件 SHA256 完全一致')
    fields = ('逐句', '必须改', '前轮冷读者') if '前轮冷读者' in cold else ('逐句', '必须改')
    for field in fields:
        value = cold.get(field)
        if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
            problems.append(f'{field}须为字符串列表，列表项须非空')
    result = cold.get('结论')
    changes = cold.get('必须改')
    if (result not in ('过', '不过') or result == '过' and changes != []
            or result == '不过' and not changes):
        problems.append('结论只填“过”或“不过”。判过时必须改填 []，判不过时列出至少一项必改')
    ignored = {f'{gate.COLD_READ_REQUIREMENT}：冷读未判过或仍有必须改的问题，审查不过'}
    if '前轮冷读者' not in cold:
        ignored.add(f'{gate.COLD_READ_REQUIREMENT}：改稿后须换新冷读者，前轮冷读者要列在“前轮冷读者”里且不得重复')
    problems.extend(message for _, message in gate.cold_read_problems(
        cold, draft_hash if draft_hash is not None else actual_hash, '', '') if message not in ignored)
    if problems:
        raise ValueError('\n'.join(problems))
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('审查者原件', type=Path, nargs='?')
    p.add_argument('首次收件位置', type=Path, nargs='?')
    p.add_argument('--冷读交前核对', type=Path, nargs=2, metavar=('自写冷读回执', '本稿学生冷读目录'))
    p.add_argument('--草稿哈希', help='教师卡上的本稿 SHA256，用于同时核对草稿版本')
    args = p.parse_args()
    if args.冷读交前核对:
        if args.审查者原件 or args.首次收件位置:
            p.error('冷读交前核对与首次收件须分别运行')
        try:
            result = check_cold(*args.冷读交前核对, draft_hash=args.草稿哈希)
        except (OSError, ValueError) as error:
            p.exit(1, f'冷读交前核对未通过：{error}\n')
        print(f'冷读格式与输入绑定通过，原结论为“{result}”，可留存首件。')
        raise SystemExit(0)
    if not args.审查者原件 or not args.首次收件位置 or args.草稿哈希 is not None:
        p.error('首次收件须提供审查者原件和首次收件位置')
    try:
        print('已留存原始回执 SHA256', submit(args.审查者原件, args.首次收件位置))
    except (OSError, ValueError) as error:
        p.exit(1, f'未能留存：{error}\n')
