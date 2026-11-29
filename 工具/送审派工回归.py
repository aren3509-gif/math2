"""持第3天正常备课权运行 python3 -B 工具/送审派工回归.py。"""
from argparse import Namespace
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
from unittest.mock import patch

import 送审准备 as preparation


ROOT = Path(__file__).resolve().parents[1]
FIXED = ROOT / '发送闸门/备课/第03天'
EVIDENCE = (ROOT / '系统原件/方案/系统维护/整理记录'
            / '20261129-课堂送审准备与相邻段自验/第17条送审依据')
PAIR = [FIXED / '修订/12-D03-concept-03-6-讲解.md',
        FIXED / '修订/13-D03-concept-03-7-讲解.md']
QUESTION = FIXED / '16-D03-question-01-1-净题.md'
CASE_FAILURES = (
    ('混入同批第二稿', '独审', 1),
    ('错用第二稿空卷', '独审', 1),
    ('缺本稿空卷', '独审', 1),
    ('缺本稿第一分件', '独审', 1),
    ('分件顺序颠倒', '独审', 1),
    ('缺本版冷读原件', '独审', 1),
    ('第二稿错用第一稿空卷', '独审', 2),
    ('单稿改为无界路径', '独审', 1),
    ('主控混入额外材料', '主控', 1),
    ('作者混入额外材料', '作者', 1),
)


def options(output, drafts):
    return Namespace(输出=output, 稿=[(path, EVIDENCE / '已学词.txt', EVIDENCE / '学生原话.txt')
                                          for path in drafts], 封存=True, 验手机=False)


def inject(case, visible):
    match case:
        case '混入同批第二稿':
            visible.insert(1, '正式合阅/02/01.txt')
        case '错用第二稿空卷':
            visible[visible.index('1/空白回执.json')] = '2/空白回执.json'
        case '缺本稿空卷':
            visible.remove('1/空白回执.json')
        case '缺本稿第一分件':
            visible.pop(1)
        case '分件顺序颠倒':
            visible[1], visible[2] = visible[2], visible[1]
        case '缺本版冷读原件':
            visible.remove('本版已过冷读原件')
        case '第二稿错用第一稿空卷':
            visible[visible.index('2/空白回执.json')] = '1/空白回执.json'
        case '单稿改为无界路径':
            visible[0] = '../../正式审查包.txt'
        case '主控混入额外材料' | '作者混入额外材料':
            visible.append('/非授权资料')
        case _:
            raise AssertionError(f'未知案例：{case}')


def load(path):
    return json.loads(path.read_bytes())


def verify_positive(output, drafts):
    report = preparation.prepare(options(output, drafts))
    packet = output / '正式审查包.txt'
    assert preparation.digest(packet.read_bytes()) == report['正式包SHA256']
    draft_names = [str(path.relative_to(ROOT)) for path in drafts]
    assert list(report['派工']) == draft_names
    if len(drafts) > 1:
        manifest = load(output / '正式合阅/清单.json')
        sections = {row['草稿']: row['顺序'] for row in manifest['各稿']}
        preamble = manifest['原包索引'][0]['顺序'][0]
        assert (output / '正式合阅/02/01.txt').is_file()
        assert '02/01.txt' not in sections[draft_names[0]]
    for index, name in enumerate(draft_names, 1):
        roles = report['派工'][name]
        expected_roles = {'主控', '作者', '独审', '冷读'} if len(drafts) > 1 else {'主控', '作者', '独审'}
        assert set(roles) == expected_roles
        review = load(output / roles['独审'])['可见输入']
        if len(drafts) > 1:
            expected = [f'正式合阅/{file}' for file in [preamble, *sections[name]]]
        else:
            expected = [packet.name]
        expected.append(f'{index}/空白回执.json')
        assert all((output / file).is_file() for file in expected)
        if '冷读' in roles:
            expected.append('本版已过冷读原件')
        assert review == expected


def verify_rejected(output, case, role, index):
    drafts = [QUESTION] if case == '单稿改为无界路径' else PAIR
    real_handoffs = preparation.handoffs

    def corrupt_one_card(gate, **kwargs):
        tasks = real_handoffs(gate, **kwargs)
        if kwargs['item_folder'] == str(index):
            if index == 2:
                # 第一稿的派工已写进批次暂存，第二稿失败后须一并清理。
                assert list(output.parent.glob('*/送审/1/派工/独审.json'))
            inject(case, tasks[role]['可见输入'])
        return tasks

    with patch.object(preparation, 'handoffs', corrupt_one_card):
        try:
            preparation.prepare(options(output, drafts))
        except ValueError as error:
            expected = f'{drafts[index - 1].name}：{role}派工的可见输入与本稿授权材料或顺序不一致'
            assert str(error) == expected, f'{case}：诊断错误：{error}'
        else:
            raise AssertionError(f'{case}：越权派工仍可发布')
    assert not output.exists() and not list(output.parent.iterdir()), f'{case}：留下发布目录或暂存半包'


def verify_handoff(work):
    gate = preparation.gate
    package = work / '正常单净题/正式审查包.txt'
    blank = work / '正常单净题/1/空白回执.json'
    raw = package.read_text()
    expected = '备课交接·' + gate.preparation_handoff(3)[0][:16]
    assert expected in load(blank)['逐项']
    wrong = '备课交接·' + ('0' if expected[-1] != '0' else '1') * 16
    wrong_packet = work / '旧交接号.txt'
    missing_packet = work / '无交接号.txt'
    wrong_packet.write_text(raw.replace(expected, wrong, 1))
    missing_packet.write_text(re.sub(r'^- ' + re.escape(expected) + r'：.*\n', '', raw, count=1, flags=re.M))

    def check(package, *mode):
        return subprocess.run([sys.executable, '-B', '工具/审查回执底稿.py', str(package), *mode],
                              text=True, capture_output=True)

    assert check(package, '--新审底稿').returncode == 0
    for invalid in (wrong_packet, missing_packet):
        assert check(invalid).returncode == 0, '历史原件仍应能读取'
        for mode in (('--新审底稿',), ('--交前核对', str(blank))):
            result = check(invalid, *mode)
            assert result.returncode == 1 and expected in result.stderr and '审查包的备课交接编号' in result.stderr
    for key in (wrong, None):
        review = load(blank)
        row = review['逐项'].pop(expected)
        if key is not None:
            review['逐项'][key] = row
        wrong_review = work / '错交接自写草卷.json'
        wrong_review.write_text(json.dumps(review, ensure_ascii=False))
        result = check(package, '--交前核对', str(wrong_review))
        assert result.returncode == 1 and expected in result.stderr and '自写回执的备课交接编号' in result.stderr
    result = check(package, '--交前核对', str(blank))
    assert result.returncode == 1 and '缺少真实身份' in result.stderr and '备课交接编号' not in result.stderr

    target = f'{gate.DAY3_DEFERRED_BASE}:交接状态.md'
    real_run = subprocess.run
    saved_hash = 'a' * 64
    with patch.object(gate, 'head_json', return_value={'history': [
            {'nextPreparationDay': 4, 'handoffSha256': saved_hash, 'at': '回归释放时间'}]}), \
            patch.object(gate.subprocess, 'run', side_effect=AssertionError('有已存哈希时无需读取文件')):
        assert gate.preparation_handoff(4)[0] == saved_hash
    with patch.object(gate, 'head_json', return_value=None), \
            patch.object(gate.subprocess, 'run', return_value=subprocess.CompletedProcess([], 128, b'', b'')):
        assert re.fullmatch(r'[0-9a-f]{64}', gate.preparation_handoff(3)[0])

    def missing_git_object(command, *args, **kwargs):
        if command == ['git', 'show', target]:
            return subprocess.CompletedProcess(command, 128, b'', b'')
        return real_run(command, *args, **kwargs)

    output = work / '缺历史' / '发布目标'
    with patch.object(gate.subprocess, 'run', missing_git_object):
        try:
            preparation.prepare(options(output, [QUESTION]))
        except ValueError as error:
            assert '第3天' in str(error) and target in str(error) and '重新出包' in str(error)
        else:
            raise AssertionError('缺少指定历史仍能出包')
    assert not output.exists() and not list(output.parent.iterdir())
    verify_positive(output, [QUESTION])
    assert (output / '正式审查包.txt').read_bytes() == package.read_bytes()
    print('备课交接回归通过。缺历史、错号和缺号均拦截，恢复后同稿出包。')


def main():
    os.chdir(ROOT)
    state_files = (preparation.gate.session_path(3), preparation.gate.SESSION_DIR / '当前.json',
                   preparation.gate.SYS / '学习记录/系统状态.json')
    session_before = [path.read_bytes() for path in state_files]
    temporary_parent = Path(gettempdir()).resolve()
    if temporary_parent.is_relative_to(ROOT):
        temporary_parent = ROOT.parent
    with TemporaryDirectory(prefix='送审派工回归-', dir=temporary_parent) as tmp:
        work = Path(tmp)
        verify_positive(work / '正常双稿', PAIR)
        verify_positive(work / '正常单净题', [QUESTION])
        verify_handoff(work)
        for case, role, index in CASE_FAILURES:
            verify_rejected(work / case / '发布目标', case, role, index)
            print(f'已拒绝 {case}')
    assert not work.exists()
    assert [path.read_bytes() for path in state_files] == session_before, '真实课堂或系统状态发生变化'
    print(f'送审派工回归通过。正常发布 2 例，拦截坏例 {len(CASE_FAILURES)} 例，均已清理。')


if __name__ == '__main__':
    main()
