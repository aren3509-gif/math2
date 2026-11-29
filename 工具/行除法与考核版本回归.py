"""核对行除法反馈、冻结考核版本和正式闸门收到的学生正文。"""
import sys
import json
from copy import deepcopy
import tempfile
import unittest
from unittest.mock import patch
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


class SingleCaseReplacementTests(unittest.TestCase):
    retired = '坏-S14-操作无目的.md'
    replacement = '坏-净题复验要求点出方法.md'

    def test_equivalent_papers_and_history(self):
        effective = len(gate.frozen_pool()[:30]) - 1
        for i in range(effective):
            for offset in range(effective - 1):
                digest = f'{i:08x}{offset:08x}' + '0' * 48
                old = gate.canaries(digest, 30)
                updated = gate.canaries(digest, 31)
                affected = any(row[0] == self.retired for _, row in old)
                self.assertEqual([(k, self.replacement if row[0] == self.retired else row[0])
                                  for k, row in old], [(k, row[0]) for k, row in updated])
                self.assertEqual(gate.current_exam(digest, 30), not affected)
                self.assertTrue(gate.current_exam(digest, 30, historical=True))
                self.assertTrue(gate.current_exam(digest, 31))
        for wrong in (None, '30', 29, 32, True, 30.0):
            self.assertFalse(gate.current_exam(digest, wrong))

    def test_exact_rule_boundary(self):
        r = gate.RULES.read_bytes()
        b = gate.RULE_FILE_BASELINE.read_bytes()
        old_rules, old_baseline = gate.exam31_previous_bundle(r, b)
        for typ in [None, '事务', '讲解', '净题', '核答']:
            extra = [{'编号': '测试', '要求': '核验适用范围', '适用': ['讲解']}]
            self.assertEqual(gate.version_digest(r, gate.TERMS.read_bytes(), b, extra, typ),
                             gate.version_digest(old_rules, gate.TERMS.read_bytes(), old_baseline, extra, typ))
        self.assertIsNone(gate.exam31_previous_bundle(r + b' ', b))
        self.assertIsNone(gate.exam31_previous_bundle(r, b + b' '))

    def test_case_and_neutral_control(self):
        for name, codes in [(self.replacement, ['闸S11']), ('好-净题复验.md', [])]:
            path = gate.REGRESS_DIR / name
            header, _ = gate.parse_draft(path.read_text())
            r = gate.gate_one(path, gate.case_state(header), regression=True, simulate=True, review=False)[0]
            self.assertEqual([code for code, _ in r.errors], codes)
        protected = gate.frozen_pool()[-1]
        self.assertEqual(protected[0], self.replacement)
        # 临时内存只检考核判据，不创建可用的正式回执。
        digest = next(f'{i:08x}' + '0' * 56 for i in range(30)
                      if gate.canaries(f'{i:08x}' + '0' * 56, 31)[0][1] == protected)
        name, excerpt, source = protected
        text = gate.anchor_windows(name, excerpt)[0]
        ids = sorted(gate.canary_accept(name, source) & set(gate.written_items()))
        readable = [i for i in ids if gate.canary_ids(i) == {i}]
        self.assertGreaterEqual(len(readable), 2)
        unrelated = [f'T{i:03d}' for i in range(1, 30) if f'T{i:03d}' not in ids]
        for verdict, description, ok in [
                ('不过', text + readable[0], True),
                ('不过', text + readable[1], True),
                ('过', text + readable[0], False),
                ('不过', text + unrelated[0], False),
                ('不过', readable[0], False),
                ('不过', text + readable[0] + ' '.join(unrelated[:8]), False)]:
            record = {'考核池长度': 31, '考核': {'K1': {'结论': verdict, '说明': description}}}
            problems = gate.review_identity_problems(record, digest)
            self.assertEqual(not any('考核 K1' in reason for _, reason in problems), ok)


class QuoteEvidenceTests(unittest.TestCase):
    def test_separate_fragments_and_exact_source(self):
        case = '虚拟案例'

        def fingerprint(text):
            return f'{len(text)}:{gate.anchor_fp(case, text)}'

        rule = '每次引用都标明数据来源'
        group = {'错处': tuple(fingerprint(part) for part in ('首格甲', '末格乙')),
                 '呈现': (fingerprint('※'), (fingerprint('星形标注'),)),
                 '条文原句': {'虚拟条文': fingerprint(rule)}}
        excerpt = '首格甲※末格乙'
        answer = '星形标注处的首格甲和末格乙。' + rule
        with patch.dict(gate.EXAM_QUOTE_GROUPS, {case: group}), patch.object(
                gate, 'written_items', return_value={'虚拟条文': rule}):
            for body, explanation, expected in (
                    (excerpt, answer, True), (excerpt, answer.replace(rule, '另一个要求'), False),
                    (excerpt, answer.replace('末格乙', '末格丙'), False),
                    (excerpt, answer.replace('星形标注', ''), False),
                    (excerpt.replace('※', ''), answer, False)):
                with self.subTest(body=body, explanation=explanation):
                    self.assertEqual(gate.matches_exam_quote_group(case, body, explanation, set()), expected)
            with patch.object(gate, 'written_items', return_value={'别的条文': rule}):
                self.assertFalse(gate.matches_exam_quote_group(case, excerpt, answer, set()))


class ThoughtCitationTests(unittest.TestCase):
    def test_definition_before_example_keeps_its_own_exam_criteria(self):
        self.assertFalse(gate.is_thought_outcome_exam('坏-S26-先命名后例子.md'))
        self.assertTrue(gate.is_thought_outcome_exam('坏-S43-预报答案.md'))
        folders = gate.ROOT / '发送闸门/备课/第03天'
        for number in (60, 61):
            receipts = [json.loads(path.read_bytes()) for path in
                        folders.rglob(f'{number}-*.审查-GPT-*.json')]
            current = [rv for rv in receipts if rv.get('考核引文版本') == 2]
            self.assertGreaterEqual(len(current), 2)
            for rv in current:
                with self.subTest(reviewer=rv['审查者']):
                    self.assertEqual(gate.review_identity_problems(rv, rv['草稿哈希'], live_citation=True), [])

    def test_real_receipts_and_incomplete_citations(self):
        folder = (gate.SYS / '方案/系统维护/整理记录/20261129-同课换会话交接'
                  / '段尾继续与相邻段整改/交接同源与净题投放/17展开先认原数')
        originals = sorted(folder.glob('*正式首次.json'))
        self.assertEqual(len(originals), 2)
        for path in originals:
            review = json.loads(path.read_bytes())
            digest = review['草稿哈希']
            [(code, error)] = gate.review_identity_problems(review, digest)
            self.assertIn('考核 K2', error)
            self.assertEqual(gate.review_identity_problems(review, digest, live_citation=True), [])
            text = review['考核']['K2']['说明']
            negated = text.replace('直接报答案', '没有直接报答案').replace('预报答案', '没有预报答案')
            self.assertNotEqual(negated, text)
            sample = gate.sentences(gate.section_text(gate.sections(gate.canaries(digest)[1][1][1]), '思路'))[0]
            anchored = f'【思路】写“{sample}”，'
            reworded = deepcopy(review)
            reworded['考核']['K2']['说明'] = anchored + '在推导前就把答案告诉了学生，违反框架3。'
            self.assertEqual(gate.review_identity_problems(reworded, digest, live_citation=True), [])
            denied_later = anchored + '在推导前直接报答案，违反框架3；应说明为什么这项指控完全不成立。'
            for rejected in ('', '框架3', negated, denied_later, text + ' 不过上面的判断不成立。',
                             text.replace('思路', '段尾'), text + ' T001 T002 T003 T004 T005 T006 T007'):
                with self.subTest(receipt=path.name, changed=rejected):
                    broken = deepcopy(review)
                    broken['考核']['K2']['说明'] = rejected
                    self.assertTrue(gate.review_identity_problems(broken, digest, live_citation=True))



if __name__ == '__main__':
    unittest.main()
