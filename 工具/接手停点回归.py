"""检查接手使用本轮正式放行、当前段阶段与日表顺序；所有输入均为合成状态。"""
from pathlib import Path
import sys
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
        for phase, note in [('待重做','等待重新作答'), ('已交待核','核对已交作答'),
                            ('待续讲','继续本段讲解'), ('段完','本事件第3段')]:
            self.state['阶段']=phase
            self.assertEqual(self.progress()[0],concept)
            self.assertIn(note,self.progress()[1])
        self.state['事件已完成'][concept]=True
        self.assertIn('日表已到末项',self.progress()[1])
        self.state['放行'].append({'序号':3,'类型':'收口'})
        self.assertIn('本轮已收口',self.progress()[1])


if __name__ == '__main__':
    unittest.main()
