"""核对净题题面的位置、使用次数和独审考核的公开错处。"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 发送闸门 as gate


class QuotationTests(unittest.TestCase):
    def setUp(self):
        self.pid = 'M2-2018-Q08'
        self.header = {'原题': [self.pid + '-WHOLE']}
        self.question = gate.problem_index()[self.pid]
        choices = [f"{op['label']}. {op['text']}" for op in self.question['options']]
        self.stem = '\n'.join(['2018年数学二第8题', '【题目与条件】', self.question['stem'], *choices])
        self.choice = self.question['options'][0]['text']

    def test_only_original_occurrence_is_a_question(self):
        for section in ['【作答要求】', '作答要求：', '### 作答要求']:
            with self.subTest(section=section):
                clean = self.stem + '\n' + section + '\n独立完成。'
                self.assertEqual(gate.clean_extra(self.header, clean), [])
                self.assertTrue(gate.clean_extra(self.header, clean + '\n' + self.choice))
                self.assertTrue(gate.clean_extra(self.header, self.stem + '\n' + self.choice + '\n' + section))

    def test_next_registered_question_can_begin_after_requirements(self):
        pid = 'M2-2020-Q14'
        header = {'原题': [self.pid, pid]}
        two = (self.stem + '\n【作答要求】\n独立完成。\n2020年数学二第14题\n【题目与条件】\n'
               + gate.problem_index()[pid]['stem'] + '\n作答要求：独立完成。')
        self.assertEqual(gate.clean_extra(header, two), [])

    def test_student_instructions_in_all_indexed_exam_retests(self):
        index = gate.SYS / '资料/教学备课母本/N1训练与补救/训练执行索引.json'
        for row in json.loads(index.read_bytes())['retests']:
            event = row['eventId']
            path = gate.SYS / row['cleanDelivery']
            if path.name != event + '.md':
                continue  # 自编题以自身题名直接取题。
            with self.subTest(event=event):
                task = gate.clean_source(event).strip()
                self.assertTrue(task)
                self.assertNotIn('来源：', task)
                self.assertNotIn('本次指定的片段', task)
                first_line = path.read_text(encoding='utf-8-sig').splitlines()[0]
                if not first_line.startswith('#'):
                    self.assertTrue(task.startswith(first_line))
                day = int(event[1:3])
                header = {'天': str(day), '事件': event, '类型': '净题'}
                state = {'天': day, '已开课': True}
                body = '【作答要求】\n' + task
                context = gate.build_ctx(state, header, actor='GPT')
                result = gate.run_checks(path, header, body, body, state, context, simulate=True)
                self.assertEqual([entry for entry in result.errors if entry[0].startswith('闸F')], [])
                self.assertEqual(gate.clean_extra(header, body), [])

    def test_every_rejected_exam_excerpt_contains_a_registered_anchor(self):
        for name, excerpt, source in gate.frozen_pool():
            if source != '好样例':
                with self.subTest(name=name):
                    self.assertTrue(gate.anchor_windows(name, excerpt))


if __name__ == '__main__':
    unittest.main()
