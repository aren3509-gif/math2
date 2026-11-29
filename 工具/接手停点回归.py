"""检查接手使用本轮正式放行、当前段阶段与日表顺序；所有输入均为合成状态。"""
from pathlib import Path
import copy
import importlib.util
import json
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 发送闸门 as gate

events = [{'id': 'D03-opening-01', 'kind': 'opening'},
          {'id': 'D03-retest-01', 'kind': 'retest'}, {'id': 'D03-concept-03', 'kind': 'concept'}]
opening, retest, concept = [e['id'] for e in events]


class Handoff(unittest.TestCase):
    def setUp(self):
        self.state = {'天': 3, '已开课': True, '恢复事件': opening, '放行': [{'序号': 1, '类型': '事务'}],
                      '归档放行': [{'序号': 8, '类型': '收口'}], '事件已完成': {}}

    def progress(self):
        return gate.intake_progress(self.state, 3, opening, events)

    def test_empty_restarted_or_different_day(self):
        for current in [None, self.state, dict(self.state, 天=2), dict(self.state, 已开课=False)]:
            pos, note = gate.intake_progress(current, 3, opening, events)
            self.assertEqual(pos, opening)
            self.assertIn('尚无教学放行', note)

    def test_opening_completed_then_waiting(self):
        self.state.update(位置={'事件': opening, '段': 1}, 阶段='段完', 事件已完成={opening:True})
        self.state['放行'].append({'序号': 2, '类型': '开场'})
        self.assertEqual(self.progress(), (retest, '上次教学放行第2条（开场）。下一项为复验净题（D03-retest-01）。'))
        self.state.update(位置={'事件': retest, '段': 1}, 阶段='待提交')
        self.state['放行'].extend([{'序号':3, '类型':'净题'}, {'序号':4, '类型':'事务'}])
        self.assertEqual(self.progress(), (retest, '上次教学放行第3条（净题）。当前第1段，等待作答提交。'))
        self.state['放行'].append({'序号':5, '类型':'核答'})
        self.state.update(阶段='段完', 事件已完成={opening:True,retest:True})
        self.assertEqual(self.progress()[0], concept)

    def test_current_segment_and_close(self):
        self.state['放行'].append({'序号':2,'类型':'讲解'})
        self.state.update(位置={'事件':concept,'段':2})
        for phase, note in [('待重做','等待重新作答'),
                            ('待续讲','继续本段讲解'), ('段完','本事件第3段')]:
            self.state['阶段']=phase
            self.assertEqual(self.progress()[0],concept)
            self.assertIn(note,self.progress()[1])
        self.state['事件已完成'][concept]=True
        self.assertIn('日表已到末项',self.progress()[1])
        self.state['放行'].append({'序号': 3, '类型': '收口', '事件': concept, '段': '2'})
        self.assertNotIn('本轮已收口', self.progress()[1])
        close = 'D03-closing-01'
        self.state['放行'].append({'序号': 4, '类型': '收口', '事件': close, '段': '1'})
        self.state.update(位置={'事件': close, '段': 1}, 事件已完成={close: True})
        self.assertIn('本轮已收口', gate.intake_progress(
            self.state, 3, opening, events + [{'id': close, 'kind': 'closing'}])[1])

    def test_actual_feedback_before_prepared_answer(self):
        self.state.update(位置={'事件': retest, '段': 1}, 阶段='待提交')
        self.state['放行'].append({'序号': 2, '类型': '净题', '事件': retest, '段': '1'})
        self.assertIn('等待作答提交', self.progress()[1])
        with self.assertRaisesRegex(SystemExit, '待真实提交'):
            gate.next_prepared_material({}, [], self.state)
        with self.assertRaisesRegex(SystemExit, '尚无已过闸的真实提交核答'):
            gate.next_prepared_material({}, [], dict(self.state, 阶段='已交待核'))

        raw = ('---\n类型：核答\n天：3\n事件：' + retest +
               '\n段：1\n学生原答：合成原答\n下一步：接规范答卷\n---\n【核答】\n合成原答：对。')
        with tempfile.TemporaryDirectory(dir=gate.ROOT) as folder:
            path = Path(folder) / '合成核答.md'
            path.write_text(raw, encoding='utf-8')
            header, body = gate.parse_draft(raw)
            gate.advance(self.state, header, body)
            gate.log_release(self.state, path, header, raw, '当场')
            self.assertEqual(self.state['阶段'], '已交待核')
            self.assertIn('实际原答已核，接下来取本段规范答卷', self.progress()[1])
            answer = (Path('规范答卷.md'), dict(事件=retest, 段='1', 类型='核答', 预写='是'), '')
            self.assertEqual(gate.next_prepared_material({}, [answer], self.state), answer)


class TaskProjection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.original = root / '系统原件'
        path = cls.original / '方案/系统维护/当前叙述核验.py'
        spec = importlib.util.spec_from_file_location('narrative', path)
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)
        cls.source = json.loads((cls.original / '学习记录/系统状态.json').read_bytes())

    def test_course_day_matches_ledger_not_first_day(self):
        capacity = self.module.read(self.original / '方案/覆盖与容量/容量计算.json')
        for day in (1, 2, 3, 4):
            with self.subTest(day=day):
                trial = copy.deepcopy(self.source)
                trial['currentTask']['contentDay'] = day
                result = self.module.state_view(self.original, trial)['currentTask']['standardSequence']
                budget = next(row for row in capacity['daily'] if row['day'] == day)
                self.assertIn(f'第{day}课次计划', result)
                self.assertIn(budget['title'], result)
                four = next(b for b in budget['budgets'] if b['window'] == 240)
                self.assertIn(f"4小时窗计划排入{four['scheduledMinutes']}分钟", result)
        trial['currentTask']['contentDay'] = 31
        self.assertIn('第31课次', self.module.state_view(self.original, trial)['currentTask']['standardSequence'])

    def test_reissue_counts_only_matching_release(self):
        request = {'day': 3, 'number': 17, 'event': concept, 'segment': 5, 'afterRelease': 34}
        task = {'pendingClassroomReissue': request}
        row = {'序号': 37, '课堂条号': 17, '事件': concept, '段': '5', '类型': '重讲'}
        for mismatch in ({'序号': 34}, {'课堂条号': 18}, {'事件': retest}, {'段': 6}, {'类型': '事务'}):
            self.assertIsNone(self.module.reissue_outcome(task, {'天': 3, '放行': [row | mismatch]}))
        self.assertIsNone(self.module.reissue_outcome(task, {'天': 4, '放行': [row]}))
        self.assertEqual(self.module.reissue_outcome(task, {'天': 3, '放行': [row]})['release'], 37)
        self.assertEqual(self.module.reissue_outcome(task, {'天': 3, '归档放行': [row]})['release'], 37)
        self.assertEqual(request['afterRelease'], 34)


if __name__ == '__main__':
    unittest.main()
