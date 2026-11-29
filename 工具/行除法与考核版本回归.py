"""核对行除法反馈、冻结考核版本和正式闸门收到的学生正文。"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 发送闸门 as gate


class RowDivisionTests(unittest.TestCase):
    replacement = '坏-S41-行除法竖式缺少除数.md'
    retired = '坏-S41-无除数横线.md'

    def test_actual_gate(self):
        replacement = (gate.REGRESS_DIR / self.replacement).read_text()
        head = replacement[:replacement.rindex('---') + 3] + '\n'
        end = '\n\n回到：把算出的新行写回第一行。\n'
        before = r'原来第一行是 \((2,4)\)。'
        after = r'每个位置都除以 2，得到新行 \((1,2)\)。'
        bare = r'\[\frac{R_1}{2}\]'
        worked = r'\[\frac{R_1}{2}=\begin{pmatrix}2\div2&4\div2\end{pmatrix}=\begin{pmatrix}1&2\end{pmatrix}\]'
        archived = (gate.REGRESS_DIR / '坏-J63-原始除法竖式.md').read_text()
        sequence = (gate.SYS / '资料/教学备课母本/逐题备课/M2-2023-Q03.md').read_text()
        unrelated = r'另一个点是 \((3,5)\)，与计算无关。'
        for name, raw, expected in (
            ('2023年第3题数列比值', head + sequence + end, None),
            ('真实旧图式', archived, '横线上下只有原行和商'),
            ('真实旧图式双美元', archived.replace(r'\[', '$$').replace(r'\]', '$$'), '横线上下只有原行和商'),
            ('行内分式无上下文', head + r'将第一行除以二。\(\frac{R_1}{2}\)。' + end, '未交代原行或新行'),
            ('公式末逗号', head + r'\[\frac{R_1}{2},\]' + end, '未交代原行或新行'),
            ('无关坐标', head + unrelated + '\n' + bare + '\n' + unrelated + end, '未交代原行或新行'),
            ('仅以另一个行号作答', head + before + r'\[\frac{R_1}{2}=R_2\]' + end, '未交代原行或新行'),
            ('行内原新行齐全', head + before + r'\(\frac{R_1}{2}\)' + after + end, None),
            ('新题原件', replacement, '横线上下只有原行和商'),
            ('竖式明确给出除数', replacement.replace(r'\hline', r'\hline 4\div2 & 6\div2\\'), None),
            ('式内完整两步', head + before + '\n' + worked + end, None),
            ('前后同时给出', head + before + '\n' + bare + '\n' + after + end, None),
            ('符号行', head + r'第一行是 \((a,b)\)。' + '\n' + bare + '\n' + r'新行是 \((a/2,b/2)\)。' + end, None),
            ('缺原行', head + bare + '\n' + after + end, '未交代原行或新行'),
            ('缺新行', head + before + '\n' + bare + end, '未交代原行或新行'),
            ('换步骤后才有新行', head + before + '\n' + bare + '\n第2步\n' + after + end, '未交代原行或新行'),
            ('等价分式字体', head + bare.replace(r'\frac', r'\dfrac') + end, '未交代原行或新行'),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / '核验.md'
                path.write_text(raw)
                header, _ = gate.parse_draft(raw)
                result, *_ = gate.gate_one(path, gate.case_state(header), simulate=True, regression=True, review=False)
                reasons = [msg for code, msg in result.errors if code == '闸S41']
                if expected:
                    self.assertTrue(any(expected in msg for msg in reasons), reasons)
                else:
                    self.assertEqual(reasons, [])
                if name in ('新题原件', '竖式明确给出除数'):
                    self.assertEqual([code for code, _ in result.errors], ['闸S41'] if expected else [])

    def test_frozen_draw(self):
        pool = gate.frozen_pool()
        transition = next(i + 1 for i, row in enumerate(pool) if row[0] == self.replacement)
        self.assertEqual(transition, 30)
        for size in range(20, transition + 1):
            historical = list(pool[:min(size, transition - 1)])
            expected = [pool[transition - 1] if size == transition and row[0] == self.retired else row
                        for row in historical]
            for first in range(len(expected)):
                for offset in range(len(expected) - 1):
                    second = (first + 1 + offset) % len(expected)
                    digest = f'{first:08x}{offset:08x}' + '0' * 48
                    self.assertEqual(gate.canaries(digest, size), [('K1', expected[first]), ('K2', expected[second])])


if __name__ == '__main__':
    unittest.main()
