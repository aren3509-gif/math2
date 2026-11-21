"""运行 python3 -B 工具/实发核对回归.py。所有放行、导出与图片均为临时合成夹具。"""
import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from 实发核对 import import_export, save_problems


class DeliveryReadback(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        self.export = folder / '导出.json'
        self.evidence = folder / '证据'
        self.image = folder / '附件.bin'
        self.image.write_bytes(b'synthetic attachment')
        self.expected = {
            1: [{'类型': '文字', '哈希': hashlib.sha256('测试文字'.encode()).hexdigest()}],
            2: [{'类型': '图', '哈希': hashlib.sha256(self.image.read_bytes()).hexdigest()}],
        }
        self.sample = {
            '天': 1, '起号': 1, '止号': 2, '来源': '合成GPT回归',
            '消息': [
                {'消息ID': 'test-1', '正文': '测试文字\n\n✅ 第1天·第1条'},
                {'消息ID': 'test-2', '图文': [{'类型': '图', '附件': self.image.name},
                                            {'类型': '文字', '正文': '✅ 第1天·第2条'}]},
            ],
        }

    def release(self, day, seq):
        self.assertEqual(day, 1)
        return self.expected.get(seq)

    def observe(self, data):
        self.export.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        _, issues, unknown = import_export(self.export, self.evidence, self.release)
        return issues, unknown

    def blockers(self):
        return save_problems(self.evidence, self.release, lambda day: len(self.expected))

    def part(self, first, last):
        data = copy.deepcopy(self.sample)
        data.update(起号=first, 止号=last, 消息=data['消息'][first-1:last])
        return data

    def test_required_coverage_tracks_releases_on_observed_days(self):
        self.assertEqual(self.blockers(), [])  # 没有平台回读的课堂沿用既有边界
        self.assertEqual(self.observe(self.part(1, 1)), ([], []))
        self.assertIn('第1天·第2条正式放行缺平台实发核对', self.blockers())
        self.assertEqual(self.observe(self.part(2, 2)), ([], []))
        self.assertEqual(self.blockers(), [])
        self.expected[3] = self.expected[1]
        self.assertIn('第1天·第3条正式放行缺平台实发核对', self.blockers())
        third = self.part(1, 1)
        third.update(起号=3, 止号=3)
        third['消息'][0].update(消息ID='test-3', 正文='测试文字\n\n✅ 第1天·第3条')
        self.assertEqual(self.observe(third), ([], []))
        self.assertEqual(self.blockers(), [])

    def test_identity_across_ranges_and_corrections(self):
        self.observe(self.part(1, 1))
        other = self.part(2, 2)
        other['消息'][0]['消息ID'] = 'test-1'
        self.assertEqual(self.observe(other), ([], []))
        self.assertIn('同一平台消息ID重复', ' '.join(self.blockers()))
        self.observe(self.part(2, 2))
        self.assertEqual(self.blockers(), [])
        wrong = self.part(1, 2)
        wrong['消息'][0]['正文'] = '错字\n\n✅ 第1天·第1条'
        self.assertTrue(self.observe(wrong)[0])
        self.assertIn('文字与放行不符', ' '.join(self.blockers()))
        self.observe(self.part(1, 1))
        self.assertEqual(self.blockers(), [])
        extra = self.part(1, 1)
        extra['来源'] = '另一次范围导出'
        extra['消息'][0]['消息ID'] = 'different'
        self.observe(extra)
        self.assertIn('重叠导出对应不同平台消息ID', ' '.join(self.blockers()))

    def test_text_marker_order_and_count(self):
        for kind, reason in [('错字', '文字与放行不符'), ('错号', '末行标记'), ('倒序', '末行标记'),
                             ('少发', '实有1条'), ('多发', '实有3条')]:
            with self.subTest(kind=kind):
                data = copy.deepcopy(self.sample)
                messages = data['消息']
                if kind == '错字':
                    messages[0]['正文'] = messages[0]['正文'].replace('测', '改')
                elif kind == '错号':
                    messages[0]['正文'] = messages[0]['正文'].replace('第1条', '第2条')
                elif kind == '倒序':
                    messages.reverse()
                elif kind == '少发':
                    messages.pop()
                else:
                    messages.append({'消息ID': 'test-extra', '正文': '额外消息'})
                self.assertIn(reason, ' '.join(self.observe(data)[0]))
                self.assertIn(reason, ' '.join(self.blockers()))
                self.assertEqual(self.observe(self.sample), ([], []))
                self.assertEqual(self.blockers(), [])

    def test_unknown_or_changed_attachment_then_corrected(self):
        self.assertEqual(self.observe(self.sample), ([], []))
        original = self.image.read_bytes()
        self.image.write_bytes(b'changed synthetic attachment')
        self.assertIn('图与放行不符', ' '.join(self.observe(self.sample)[0]))
        self.assertTrue(self.blockers())
        self.image.unlink()
        issues, unknown = self.observe(self.sample)
        self.assertFalse(issues)
        self.assertTrue(unknown)
        self.assertIn('未证实', ' '.join(self.blockers()))
        self.image.write_bytes(original)
        self.assertEqual(self.observe(self.sample), ([], []))
        self.assertEqual(self.blockers(), [])
        files = list(self.evidence.rglob('*.json'))
        self.assertEqual(len(files), 4)
        self.assertTrue(all('测试文字' not in path.read_text(encoding='utf-8') for path in files))


if __name__ == '__main__':
    unittest.main()
