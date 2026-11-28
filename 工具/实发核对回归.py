"""运行 python3 -B 工具/实发核对回归.py。所有放行、导出与图片均为临时合成夹具。"""
import copy
import hashlib
import json
import sys
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from 实发核对 import (ARCHIVED_LAYOUT_DIFFERENCE, import_attachment_supplement, import_export,
                  message_problems, read_report, save_problems)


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

    def test_account_export_selects_one_thread_and_current_branch(self):
        from Codex平台读回 import account_messages

        def node(key, parent, text):
            return {'id': key, 'parent': parent, 'children': [], 'message': {
                'id': key, 'author': {'role': 'assistant'}, 'recipient': 'all',
                'content': {'content_type': 'text', 'parts': [text]}}}

        nodes = {k: node(k, 'root', text) for k, text in [('live', ' 原文\n'), ('old', '旧稿')]}
        nodes['root'] = {'id': 'root', 'parent': None, 'children': ['live', 'old'], 'message': None}
        row = {'id': 'target', 'current_node': 'live', 'mapping': nodes}
        archive_path = self.export.with_suffix('.zip')

        def archive(*records):
            with zipfile.ZipFile(archive_path, 'w') as archive:
                archive.writestr('conversations-000.json', json.dumps(records))
        archive(dict(row, id='other'), row)
        result = account_messages(archive_path, 'target')
        self.assertEqual([(m['id'], m['text']) for m in result], [('live', ' 原文\n')])
        with self.assertRaisesRegex(ValueError, '没有找到'):
            account_messages(archive_path, 'missing')
        archive(row, row)
        with self.assertRaisesRegex(ValueError, '多份导出'):
            account_messages(archive_path, 'target')
        nodes['root']['children'] = []
        archive(row)
        with self.assertRaisesRegex(ValueError, '父子节点'):
            account_messages(archive_path, 'target')

    def test_account_media_checks_only_selected_messages_and_received_attachment(self):
        from Codex平台读回 import current_branch_messages, received_parts
        raw = b'bytes from the account export'
        def node(key, parent, children, content):
            return {'id': key, 'parent': parent, 'children': children,
                    'message': {'id': key, 'author': {'role': 'assistant'}, 'content': content}}
        asset = {'content_type': 'image_asset_pointer', 'asset_pointer': 'file-service://file-demo',
                 'size_bytes': len(raw)}
        data = {'current_node': 'b', 'mapping': {
            'a': node('a', None, ['b'], {'content_type': 'unsupported'}),
            'b': node('b', 'a', [], {'content_type': 'multimodal_text', 'parts': ['前文', asset, '后文']})}}
        old, actual = current_branch_messages(data)
        with self.assertRaisesRegex(ValueError, '未支持'):
            received_parts(old, None)
        self.assertEqual(received_parts(actual, None)[1], {'类型': '图'})
        with zipfile.ZipFile(self.export, 'w') as archive:
            archive.writestr('media/file-demo.png', raw)
        with zipfile.ZipFile(self.export) as archive:
            self.assertEqual(received_parts(actual, archive), [
                {'类型': '文字', '正文': '前文'}, {'类型': '图', '附件SHA256': hashlib.sha256(raw).hexdigest()},
                {'类型': '文字', '正文': '后文'}])
        with zipfile.ZipFile(self.export, 'a') as archive:
            archive.writestr('media/file-demo/image.png', raw)
        with zipfile.ZipFile(self.export) as archive, self.assertRaisesRegex(ValueError, '多个文件'):
            received_parts(actual, archive)

    def test_first_codex_release_requires_readback(self):
        issues = save_problems(self.evidence, self.release, lambda day: 1,
                               new_gpt_releases=[(1, 1)])
        self.assertIn('第1天·第1条新增 Codex 放行缺平台实发核对', issues)

    def test_codex_inline_reference_preserves_order_and_needs_received_bytes(self):
        from Codex平台读回 import observed_parts
        first, second = self.expected[1][0], self.expected[2][0]
        second['文件'] = '图/示意.png'
        self.expected[1] = [first, second]
        data = self.part(1, 1)
        msg = data['消息'][0]
        del msg['正文']
        for name, swapped in [('%E7%A4%BA%E6%84%8F.png', False), ('other.png', True)]:
            body = f'测试文字\n\n![课堂配图](</work/{name}>)\n\n✅ 第1天·第1条'
            msg['图文'] = observed_parts(body)
            issues, unknown = self.observe(data)
            self.assertEqual(bool(issues), swapped)
            self.assertTrue(unknown)
            original = max(self.evidence.rglob('*.json'), key=lambda f: read_report(f)[1])
            supplement = {'来源': '实收测试附件', '附件': [
                {'放行流水': 1, '平台消息ID': msg['消息ID'], '图文位置': 2, '附件': self.image.name}]}
            self.export.write_text(json.dumps(supplement), encoding='utf-8')
            if swapped:
                with self.assertRaisesRegex(ValueError, '图片引用与放行不符'):
                    import_attachment_supplement(self.export, original, self.evidence, self.release)
            else:
                import_attachment_supplement(self.export, original, self.evidence, self.release)
                self.assertNotIn('缺实际附件', ' '.join(self.blockers()))

    def test_end_without_readback_not_required(self):
        self.observe(self.part(1, 1))
        self.expected[3] = self.expected[1]
        claude_end = {3}   # 第3条由没有平台读回接口的一端放行
        needs = lambda day, seq: seq not in claude_end
        blockers = save_problems(self.evidence, self.release, lambda day: len(self.expected),
                                 readback_required=needs)
        self.assertIn('第1天·第2条正式放行缺平台实发核对', blockers)   # 可读回端照常要求
        self.assertNotIn('第1天·第3条正式放行缺平台实发核对', blockers)
        third = self.part(1, 1)
        third.update(起号=3, 止号=3)
        third['消息'][0].update(消息ID='test-3', 正文='错字\n\n✅ 第1天·第3条')
        self.observe(third)   # 若有读回导入，仍逐字核对
        blockers = save_problems(self.evidence, self.release, lambda day: len(self.expected),
                                 readback_required=needs)
        self.assertIn('文字与放行不符', ' '.join(blockers))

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
        for kind, reason in [('错字', '文字与放行不符'), ('错号', '课堂末标'), ('倒序', '课堂末标'),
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


    def test_confirmed_historical_layout_is_archive_only(self):
        day, seq, message_id, marker, _, observed, expected = ARCHIVED_LAYOUT_DIFFERENCE
        wanted = [{'类型': '文字', '哈希': expected}, {'类型': '图', '哈希': 'f' * 64}]
        message = {'消息ID': message_id, '末标': marker,
                   '图文': [{'类型': '文字', '哈希': observed}, {'类型': '图', '哈希': None}]}
        expected_release = lambda day, seq: wanted

        strict, missing = message_problems(day, seq, message, expected_release)
        self.assertIn('文字与放行不符', strict[0])
        self.assertTrue(missing)
        self.assertEqual(message_problems(day, seq, message, expected_release, archive_check=True), ([], missing))

        for replacement_id in ('another-message', message_id):
            candidate = copy.deepcopy(message)
            candidate['消息ID'] = replacement_id
            if replacement_id == message_id:
                candidate['图文'][0]['哈希'] = 'e' * 64
            issues, pending = message_problems(day, seq, candidate, expected_release, archive_check=True)
            self.assertIn('文字与放行不符', issues[0])
            self.assertEqual(pending, missing)

        changed_image = copy.deepcopy(message)
        changed_image['图文'][1]['哈希'] = 'e' * 64
        issues, pending = message_problems(day, seq, changed_image, expected_release, archive_check=True)
        self.assertIn('图与放行不符', issues[0])
        self.assertFalse(pending)


if __name__ == '__main__':
    unittest.main()
