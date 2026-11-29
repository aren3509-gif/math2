"""持第3天正常备课权运行 python3 -B 工具/送审派工回归.py。"""
from argparse import Namespace
import json
import os
from pathlib import Path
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
        for case, role, index in CASE_FAILURES:
            verify_rejected(work / case / '发布目标', case, role, index)
            print(f'已拒绝 {case}')
    assert not work.exists()
    assert [path.read_bytes() for path in state_files] == session_before, '真实课堂或系统状态发生变化'
    print(f'送审派工回归通过。正常发布 2 例，拦截坏例 {len(CASE_FAILURES)} 例，均已清理。')


if __name__ == '__main__':
    main()
