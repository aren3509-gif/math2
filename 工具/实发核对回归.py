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
    def test_readback_actor_and_invalid_authority(self):
        import 发送闸门 as gate
        from unittest.mock import patch
        for authority, required, tracked in [
                ({'端': 'GPT'}, True, True), ({'端': 'Claude'}, False, False),
                ({'端': ['Claude']}, True, False), ('Claude', True, False),
                (None, True, False), ({'端': '未知端'}, True, False)]:
            entry = {'授课权依据': authority, '实发核验': '随进度跟踪'}
            with self.subTest(authority=authority), patch.object(gate, 'load_session', return_value={'放行': [entry]}):
                self.assertEqual(gate.release_needs_readback(3, 1), required)
                self.assertTrue(gate.release_needs_readback(3, 2))
                self.assertEqual(gate.tracks_receipt(entry), tracked)
                if not isinstance(authority, dict) or authority.get('端') not in ('GPT', 'Claude'):
                    with self.assertRaises(ValueError):
                        gate.replay_authority(entry)

    def test_sealed_historical_waiver_and_tampered_draft(self):
        import shutil
        from 实发核对 import DAY3_ATTESTED_LIST, user_attested
        repo = Path(__file__).resolve().parents[1]
        rel = Path('发送闸门/会话/实发核对')
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            waiver = rel / DAY3_ATTESTED_LIST
            data = json.loads((repo / waiver).read_text())
            drafts = [Path(row['放行文件']) for row in data['清单']]
            for name in [waiver, rel.parent / '第03天.json', *drafts]:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(repo / name, root / name)
            approved, problems = user_attested(root / rel, None)
            self.assertFalse(problems)
            self.assertEqual(approved, {(3, row['放行流水']) for row in data['清单']})
            (root / drafts[0]).write_text('测试：历史稿发生变化')
            approved, problems = user_attested(root / rel, None)
            self.assertFalse(approved)
            self.assertTrue(problems)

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

    def test_group_review_identity_crosses_receipt_boundary(self):
        import 发送闸门 as gate
        first = {'写稿人': 'teacher', '写稿会话': 'writer', '审查者': 'alpha（GPT独审）',
                 '审查者稳定号': 'alpha', '审查会话': 'session-a',
                 '冷读': {'审查者': 'reader', '审查会话': 'read-session'}}
        second = dict(first, 审查者='beta', 审查者稳定号='beta', 审查会话='session-b')
        self.assertFalse(gate.cross_review_problems([first, second]))
        for field, clash in [('审查者', 'GPT-beta'), ('审查者稳定号', 'Beta'), ('审查会话', 'session-b')]:
            bad = dict(first, 冷读={**first['冷读'], field: clash})
            for group in ([bad, second], [second, bad]):
                self.assertTrue(gate.cross_review_problems(group))

    def test_automatic_range_reissue_time_order_and_foreign_messages(self):
        from Codex平台读回 import reported_range
        rows = [{'序号': 9, '课堂条号': 1, '时间': '1970-01-01T00:03:20+00:00'},
                {'序号': 10, '课堂条号': 2, '时间': '1970-01-01T00:05:00+00:00'}]
        sample = [{'id': f'p-{n}', 'text': f'测试文字\n\n✅ 第1天·第{n}条', 'observed_at': t}
                  for n, t in [(1, 201), (2, 301)]]
        def expected(day, seq):
            return {'课堂条号': seq - 8, '待发图文': self.expected[1]}
        def check(items):
            return reported_range(items, None, 't', 1, rows, expected)
        old = dict(sample[0], id='old', observed_at=110)
        report, missing = check([old, *sample])
        self.assertEqual([m['消息ID'] for m in report['消息']], ['p-1','p-2'])
        self.assertFalse(missing)
        for invalid in ([old, sample[1]], [*sample, dict(sample[0], id='duplicate')],
                        [sample[1], sample[0]], [sample[0], {'id':'extra','text':'多发'},sample[1]],
                        [sample[0], dict(sample[1], observed_at=None)]):
            with self.assertRaises(ValueError):
                check(invalid)

    def test_automatic_live_reference_uses_only_corresponding_export_bytes(self):
        from unittest.mock import patch
        from 工具 import Codex平台读回 as source
        image = self.image.read_bytes()
        rows = [{'序号': 2, '时间': '1970-01-01T00:00:01+00:00'}]
        def expected(day, seq):
            return [dict(self.expected[2][0], 文件='目录/附件.png')]
        text = '![课堂配图](</workspace/目录/附件.png>)\n\n✅ 第1天·第2条'
        live = [{'id':'real-id','text':text,'observed_at':2}]
        archive = self.export.with_suffix('.zip')
        node = {'id':'a','parent':None,'children':[], 'message': {
            'id':'real-id','create_time':2, 'author':{'role':'assistant'}, 'content':{'content_type':'text','parts':[text]}}}
        def fixture(name, payload, mid='real-id'):
            node['message']['id'] = mid
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr('conversations.json',json.dumps([{'id':'t','current_node':'a','mapping':{'a':node}}]))
                z.writestr(name, payload)
        def verify():
            return source.verified_release_report('t', 1, rows, expected)
        def sources(thread):
            yield live, None
            yield source.account_messages(archive, thread), archive
        with patch.object(source, 'automatic_sources', side_effect=sources):
            member = 'workspace/目录/附件.png'
            fixture(member, image)
            self.assertEqual(verify()['消息'][0]['图文'][0]['哈希'], self.expected[2][0]['哈希'])
            for path, payload, mid in [('其他/附件.png',image,'real-id'),(member,b'wrong','real-id'),(member,image,'wrong-id')]:
                fixture(path, payload, mid)
                with self.assertRaises(ValueError):
                    verify()

    def test_empty_or_stale_sources_fall_back_but_conflicts_stop(self):
        from unittest.mock import patch
        from 工具 import Codex平台读回 as source
        rows = [{'序号': 1, '时间': '1970-01-01T00:00:10+00:00'}]
        item = {'type': 'agentMessage', 'id': 'current', 'observed_at': 11,
                'text': '测试文字\n\n✅ 第1天·第1条'}
        def turns(row):
            return [{'id': 'turn', 'items': [row]}]
        def verify():
            return source.verified_release_report('thread', 1, rows, self.release)
        old = dict(item, id='old', observed_at=5)
        with patch.object(source, 'read_live', side_effect=[turns(old), turns(item)]) as reader:
            self.assertEqual(verify()['消息'][0]['消息ID'], 'current')
            self.assertEqual(reader.call_count, 2)
        with patch.object(source, 'read_live', side_effect=[[], []]), patch.dict(
                'os.environ', MATH2_CODEX_EXPORT=str(self.export)), patch.object(
                source, 'account_messages', return_value=[item]) as exported:
            self.assertEqual(verify()['来源'], 'Codex 账户导出 thread')
            exported.assert_called_once_with(self.export, 'thread')
        with patch.object(source, 'read_live', side_effect=[turns(dict(item, text='错文\n\n✅ 第1天·第1条')), turns(item)]) as reader:
            with self.assertRaises(ValueError):
                verify()
            self.assertEqual(reader.call_count, 1)

    def test_automatic_save_preflight_and_repeat(self):
        from contextlib import ExitStack
        from unittest.mock import patch
        import 发送闸门 as gate
        import 协作同步 as sync
        from 工具 import Codex平台读回 as source
        root = self.export.parent
        folder = root / '会话'
        state = {'天':1,'放行':[{'序号':1,'时间':'1970-01-01T00:00:01+00:00',
                                 '授课权依据':{'端':'GPT'}, 'Codex线程':'actual-thread'}]}
        live = [{'id':'id','observed_at':2,'text':'测试文字\n\n✅ 第1天·第1条'}]
        with ExitStack() as mocks:
            for obj, name, value in [(gate,'ROOT',root), (gate,'SESSION_DIR',folder)]:
                mocks.enter_context(patch.object(obj,name,value))
            for obj, name, value in [(gate,'current_session',state), (gate,'load_session',state),
                                     (gate,'saved_session',{}), (sync,'git_dir',root/'.git')]:
                mocks.enter_context(patch.object(obj,name,return_value=value))
            mocks.enter_context(patch.object(gate,'release_evidence',side_effect=self.release))
            with patch.object(source,'automatic_sources',side_effect=source.Unavailable('线程不可达')):
                with self.assertRaisesRegex(ValueError,'线程不可达'):
                    gate.automatic_readback_files('GPT')
                self.assertFalse(list(folder.rglob('*.json')))
            import 实发核对 as proof
            original = proof.save_problems
            published = {}
            def overlap(*args, additional_reports=(), **kwargs):
                if additional_reports:
                    self.assertFalse(list(folder.rglob('*.json')))
                    published.update(gate.automatic_readback_files('GPT'))
                return original(*args, additional_reports=additional_reports, **kwargs)
            with patch.object(source, 'automatic_sources', return_value=[(live, None)]):
                with patch.object(proof, 'save_problems', side_effect=overlap):
                    planned = gate.automatic_readback_files('GPT', preview=True)
                self.assertEqual(planned, published)
                self.assertEqual(len(planned), 1)
                target = root / next(iter(planned))
                self.assertEqual(target.read_bytes(), next(iter(planned.values())).read_bytes())
            with patch.object(source, 'automatic_sources', side_effect=AssertionError('已有真实回执不应再次读取')):
                self.assertEqual(gate.automatic_readback_files('GPT', preview=True), planned)
                self.assertTrue(target.is_file())
                self.assertEqual(gate.automatic_readback_files('GPT'), planned)
                self.assertEqual(gate.automatic_readback_files('Claude'), {})
            self.assertEqual(len(list(folder.rglob('*.json'))),1)

    def test_partial_batch_retains_seen_messages_and_detects_conflicts(self):
        from unittest.mock import patch
        from 工具 import Codex平台读回 as source
        rows = [{'序号': n, '时间': '1970-01-01T00:00:01+00:00'} for n in (1, 2, 3)]
        def sample(n):
            return {'id': f'm{n}', 'text': f'测试文字\n\n✅ 第1天·第{n}条', 'observed_at': 2}
        def read(items):
            with patch.object(source, 'automatic_sources', return_value=[(items, None)]):
                return source.release_reports('thread', 1, rows, lambda d, n: self.expected[1], allow_pending=True)
        self.assertEqual(read([]), [])
        self.assertEqual([r['起号'] for r in read([sample(1), sample(3)])], [1, 3])
        for invalid in ([sample(3), sample(1)], [sample(1), sample(1)],
                        [sample(1), {'id':'extra', 'text':'额外消息'}, sample(3)],
                        [dict(sample(3), text='错误正文\n\n✅ 第1天·第3条')]):
            with self.assertRaises(ValueError):
                read(invalid)

    def test_unreadable_sibling_cannot_hide_real_differences(self):
        from unittest.mock import patch
        from 工具 import Codex平台读回 as source
        rows = [{'序号': n, '时间': '1970-01-01T00:00:01+00:00'} for n in (1, 2)]
        def item(n):
            return {'id': f'm{n}', 'text': f'测试文字\n\n✅ 第1天·第{n}条', 'observed_at': 2}
        def read(items):
            with patch.object(source, 'automatic_sources', return_value=[(items,None)]):
                return source.release_reports('t',1,rows,lambda d,n:self.expected[1],allow_pending=True)
        unknown_time = dict(item(1), observed_at=None)
        unknown_format = dict(item(1), account_content={'content_type':'unknown','parts':['✅ 第1天·第1条']})
        for unknown in (unknown_time,unknown_format):
            self.assertEqual([r['起号'] for r in read([unknown,item(2)])], [2])
            with self.assertRaisesRegex(ValueError,'文字与放行不符'):
                read([unknown,dict(item(2),text='错文\n\n✅ 第1天·第2条')])
            with self.assertRaisesRegex(ValueError,'额外发言'):
                read([unknown,{'id':'extra','text':'额外'},item(2)])
        with self.assertRaisesRegex(ValueError,'文字与放行不符'):
            read([dict(item(1),text='错文\n\n✅ 第1天·第1条'),dict(item(2),observed_at=None)])

    def test_pending_is_durable_and_only_missing_slots_are_deferred(self):
        from 实发核对 import record_report
        tracked = {(1, 1), (1, 2)}
        def status():
            result = {}
            problems = save_problems(self.evidence, self.release, lambda day: 2, new_gpt_releases=tracked,
                                     tracked=tracked, outstanding=result)
            return problems, result
        self.assertEqual(status()[1], {number: '平台消息待核' for number in tracked})
        self.assertTrue(save_problems(self.evidence, self.release, lambda d:2, new_gpt_releases=tracked))
        self.observe(self.part(1,1))
        self.expected[2] = self.expected[2] * 2
        def observe_parts(a, b):
            parts = [{'类型':'图', '哈希': value} for value in (a,b)]
            report = {'天':1, '起号':2, '止号':2, '来源':'真实来源夹具', '消息':[
                {'消息ID':'p2', '图文':parts, '末标':'✅ 第1天·第2条'}]}
            record_report(report, self.evidence)
        h = self.expected[2][0]['哈希']
        observe_parts(h, None)
        self.assertEqual(status(), ([], {(1,2):'第2段图片字节待核'}))
        observe_parts(None, h)
        self.assertEqual(status(), ([], {}))
        observe_parts(None, '0'*64)
        self.assertTrue(status()[0])

    def test_pending_persists_across_day_and_only_closes_with_evidence(self):
        import 发送闸门 as gate
        import 协作同步 as sync
        from 工具 import Codex平台读回 as source
        from contextlib import ExitStack
        from unittest.mock import patch
        root = self.export.parent
        row = {'序号':1,'课堂条号':1,'时间':'1970-01-01T00:00:01+00:00',
               '授课权依据':{'端':'GPT'},'Codex线程':'原会话','实发核验':'随进度跟踪'}
        with ExitStack() as stack:
            folder = root / '会话'
            folder.mkdir()
            (folder/'第01天.json').write_text(json.dumps({'天':1,'归档放行':[row]}))
            stack.enter_context(patch.object(gate,'ROOT',root))
            stack.enter_context(patch.object(gate,'SESSION_DIR',folder))
            stack.enter_context(patch.object(gate,'current_session',return_value={'天':2}))
            stack.enter_context(patch.object(gate,'saved_session',return_value={}))
            stack.enter_context(patch.object(gate,'release_evidence',side_effect=self.release))
            stack.enter_context(patch.object(sync,'git_dir',return_value=root/'.git'))
            with patch.object(source,'automatic_sources',side_effect=source.Unavailable('线程缺失')):
                self.assertEqual(gate.automatic_readback_files('GPT'), {})
                self.assertEqual(gate.pending_receipt_status(), ['第1天第1条（流水1）：平台消息待核'])
            live = [{'id':'m','text':'测试文字\n\n✅ 第1天·第1条', 'observed_at':3}]
            with patch.object(source,'automatic_sources',return_value=[(live,None)]) as observed:
                preview = gate.automatic_readback_files('GPT',preview=True)
                self.assertFalse(gate.pending_receipt_status(preview.values()))
                self.assertTrue(gate.pending_receipt_status())
                gate.automatic_readback_files('GPT')
                observed.assert_called_with('原会话')
            self.assertFalse(gate.pending_receipt_status())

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
