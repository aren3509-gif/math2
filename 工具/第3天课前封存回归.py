"""独立运行 python3 -B 工具/第3天课前封存回归.py。

运行真实入口的阶段和结构回归。合成课堂在临时目录，学生示例不进学习记录。
只在正向状态转接中替代无关的外部授课权、签名和交付；另测无回执不能封存。
"""
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import copy
import shutil
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 发送闸门 as gate


def draft(day, event, kind, number=1, name='当前分段', **fields):
    return {'天': str(day), '事件': event, '类型': kind, '段': str(number), '段名': name, **fields}


def raw_text(header, body):
    text = '\n'.join(f'{key}：{item}' for key, value in header.items()
                     for item in (value if isinstance(value, list) else [value]))
    return f'---\n{text}\n---\n{body}'


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.original = gate.PREP_DIR / '第03天'
        stack = ExitStack()
        self.addCleanup(stack.close)
        folder = Path(stack.enter_context(TemporaryDirectory(prefix='.整日课前回归-', dir=gate.ROOT)))
        self.prep = folder / '备课'
        self.session = folder / '会话'
        self.day = self.prep / '第03天'
        self.day.mkdir(parents=True)
        self.stdout = StringIO()
        stack.enter_context(redirect_stdout(self.stdout))
        stack.enter_context(patch.multiple(gate, PREP_DIR=self.prep, SESSION_DIR=self.session))
        stack.enter_context(patch.object(gate, 'teaching_authority', return_value={'端':'GPT'}))
        stack.enter_context(patch.object(gate, 'require_intake'))
        stack.enter_context(patch.object(gate, 'require_confirmed_rule_files'))

    def fresh(self, **state):
        return {'天': 3, '已开课': True, '恢复事件': 'D03-opening-01', '位置': None, '阶段': None,
                '新要求': [], '放行': [], '本次已讲': [], '已复习': [], '事件已完成': {}, **state}

    def actual_row(self, name):
        return next(row for row in gate.preparation_plan(3)['事件'] if row['事件'] == name)

    def items(self, rows):
        out = []
        for i, (h, body) in enumerate(rows, 1):
            path = self.day / f'{i:02d}.md'
            path.write_text(raw_text(h, body), encoding='utf-8')
            out.append((path, h, body))
        return out

    def test_unsaved_stage_after_two_local_releases_needs_entire_preparation(self):
        # 本地已有两次放行，但尚无对应的已提交教学放行。
        for src in gate.package_files(self.original)[:2]:
            shutil.copyfile(src, self.day / src.name)
        state = self.fresh(放行=[{'序号':1, '类型':'事务'}, {'序号':2, '类型':'开场'}])
        self.assertFalse(gate.saved_course_continuation(state))
        gate.save_session(state)
        before = gate.session_path(3).read_bytes()
        with self.assertRaisesRegex(SystemExit, '当日固定教学材料未备齐'):
            gate.cmd_take(SimpleNamespace(文件=None, 按用户选择='', 只验=False))
        with patch.object(gate, 'selftest', return_value=True), self.assertRaisesRegex(SystemExit, '当日固定教学材料未备齐'):
            gate.cmd_open(SimpleNamespace(天='3', 原话='开始第3天', 重开=False))
        self.assertEqual(gate.session_path(3).read_bytes(), before)

    def test_live_copied_fixed_draft_is_rejected_even_inside_session_folder(self):
        orig = next(p for p in gate.package_files(self.original) if 'D03-retest-01' in p.name)
        p = self.session / '草稿/第03天/复制.md'
        p.parent.mkdir(parents=True)
        shutil.copyfile(orig, p)
        state = self.fresh(恢复事件='D03-retest-01')
        with patch.object(gate, 'check_reviews', return_value=[]):
            result = gate.gate_one(p, state, actor='GPT')[0]
        self.assertTrue(any(code == '闸S19' and '课前成品须用' in message for code, message in result.errors))
        for typ in ('事务', '答疑', '重讲', '核答', '收口'):
            h = draft(3, 'D03-retest-01', typ)
            self.assertEqual(gate.prepared_draft_route(state, h, gate.day_events(3)), '')
        h = draft(3, 'D03-retest-01', '核答', 预写='是')
        self.assertIn('只能按提交', gate.prepared_draft_route(state, h, gate.day_events(3)))
        h = draft(25, 'D25-paper-01', '讲解')
        self.assertIn('整卷入口', gate.prepared_draft_route({'天':25}, h, gate.day_events(25)))

    def test_old_session_cannot_continue_by_numbering_live_transaction_or_reply(self):
        gate.save_session(self.fresh(位置={'事件':'D03-retest-01','段':1},阶段='待提交'))
        before = gate.session_path(3).read_bytes()
        plan = gate.preparation_plan(3)
        with TemporaryDirectory() as folder, patch.object(gate, 'ROOT', Path(folder)), \
                patch.object(gate, 'preparation_plan', return_value=plan):
            directory = Path(folder) / '发送闸门/会话/草稿/第03天'
            directory.mkdir(parents=True)
            for header, body in [
                    ({'类型':'事务'}, '收到。'),
                    (draft(3,'D03-retest-01','答疑',学生提问=['隔离合成问题']), '回到：原题。')]:
                path = directory / (header['类型'] + '.md')
                path.write_text(raw_text(header, body), encoding='utf-8')
                with self.assertRaisesRegex(SystemExit,'当日固定教学材料未备齐'):
                    gate.cmd_check(SimpleNamespace(草稿=[str(path)]))
        self.assertEqual(gate.session_path(3).read_bytes(),before)

    def test_changed_saved_handoff_rejects_preparation_without_altering_session(self):
        plan = {'天':3,'事件':[self.actual_row('D03-opening-01')]}
        rows = self.items([(draft(3,'D03-opening-01','开场'),'待审的合成开场')])
        seal = {'天':3,'全部通过':True,'审查负责端':'GPT','规则版本':gate.rules_version(),
                '备课清单':gate.preparation_fingerprint(plan),'备课交接':'旧日结摘要',
                '成品':[{'文件':rows[0][0].name}]}
        gate.save_json(self.day / '封存.json',seal)
        with patch.object(gate,'preparation_plan',return_value=plan), \
                patch.object(gate,'preparation_handoff',return_value=('新日结摘要','隔离交接')):
            with self.assertRaisesRegex(SystemExit,'当日须按现行整日清单'):
                gate.require_day_preparation(3,[],'GPT')
        self.assertFalse(self.session.exists())

    def test_real_roster_counts_scope_and_future_review_blindness(self):
        plan = gate.preparation_plan(3)
        self.assertEqual({entry['事件']: sum(1 for s in entry['固定段'] if s['接手'])
                          for entry in plan['事件'] if entry['种类'] == 'concept'},
                         {'D03-concept-03':3, 'D04-concept-02':1, 'D04-concept-03':1, 'D06-concept-02':1})
        self.assertEqual(sum(len(entry['固定段']) for entry in plan['事件'] if entry['种类'] == 'concept'),29)
        p1 = self.actual_row('D04-question-01')
        self.assertEqual(p1['原题'],['M2-2016-Q22-P01'])
        self.assertTrue(p1['固定段'][0]['互斥首稿'])
        self.assertEqual(self.actual_row('D03-retest-01')['固定段'][0]['首稿'],['净题'])
        self.assertEqual([s['原题'][0] for s in self.actual_row('D03-closing-01')['固定段']],
                         ['M2-2017-Q01-WHOLE','M2-2023-Q22-P01'])
        for n in (25, 27, 28):
            rows = [e for e in gate.preparation_plan(n)['事件'] if e['种类'] == 'paper']
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['模式'],'当场')
            self.assertTrue(rows[0]['资料']['路径'].endswith('.pdf'))
        for n in (26, 29):
            rows = gate.preparation_plan(n)['事件']
            self.assertFalse(any(e['种类'] == 'paper' for e in rows))
            self.assertTrue(any(e['种类'] == 'paper_teach' and e['模式'] == '当场' for e in rows))
        self.assertFalse(self.session.exists())

    def test_alternative_roster_contains_both_firsts_and_one_answer(self):
        entry = self.actual_row('D04-question-01')
        plan = {'天': 3, '事件': [entry]}
        event = entry['事件']
        pid = entry['原题']
        rows = self.items([
            (draft(3,event,'净题',原题=pid),'本原问的原题题面'),
            (draft(3,event,'讲解',原题=pid),'【接手】\n这是一个完整接手。'),
            (draft(3,event,'核答',原题=pid,预写='是',本事件完='是'),'【规范答卷】\n本问完整答卷。'),
        ])
        self.assertFalse(gate.validate_day_materials(plan,rows))
        self.assertTrue(gate.validate_day_materials(plan,[rows[0],rows[2]]))
        self.assertTrue(gate.validate_day_materials(plan,[rows[0],rows[1],rows[1],rows[2]]))
        self.assertTrue(gate.validate_day_materials(plan,[rows[0],rows[1]]))
        state = self.fresh(恢复事件=event)
        for typ in ('净题', '讲解'):
            with patch.object(gate,'prepared_question_type',return_value=typ):
                active = gate.next_prepared_material(plan,rows,state)
            self.assertEqual(active[1]['类型'],typ)
            progress = copy.deepcopy(state)
            gate.advance(progress, active[1], active[2])
            with self.assertRaisesRegex(SystemExit,'待真实提交'):
                gate.next_prepared_material(plan,rows,progress)
        false_answer = (rows[2][0], dict(rows[2][1], 学生原答=['合成答案']), rows[2][2])
        self.assertTrue(gate.validate_day_materials(plan,[*rows[:2],false_answer]))

    def test_partial_exam_scope_has_common_condition_and_only_assigned_question(self):
        pid = 'M2-2016-Q22-P01'
        p = gate.problem_index()[pid.rsplit('-',1)[0]]
        chosen, siblings = gate.question_scope(p['stem'],pid)
        second, _ = gate.question_scope(p['stem'],'M2-2016-Q22-P02')
        self.assertIn('无解',chosen)
        self.assertIn('（Ⅰ）',chosen)
        self.assertNotIn('（Ⅱ）',chosen)
        self.assertIn('无解',second)
        self.assertNotIn('（Ⅰ）',second)
        self.assertEqual(len(siblings),1)
        h = draft(3,'D04-question-01','净题',原题=[pid])
        body = '2016年数学二第22题：\n\n' + chosen + '\n\n【作答要求】\n写出完整过程，写完拍照发我。'
        p1 = self.items([(h,body)])[0][0]
        state = self.fresh(恢复事件=h['事件'])
        with patch.object(gate, 'check_reviews', return_value=[]):
            good = gate.gate_one(p1,state,package=True,actor='GPT')[0]
            p1.write_text(raw_text(h,body.replace(chosen,p['stem'])),encoding='utf-8')
            bad = gate.gate_one(p1,state,package=True,actor='GPT')[0]
        self.assertFalse([e for e in good.errors if e[0] in ('闸S03','闸S11')],good.errors)
        self.assertTrue(any(code == '闸S03' and '未释放' in message for code,message in bad.errors))

    def test_closing_signal_scope_does_not_waive_the_ordinary_partial_boundary(self):
        pid = 'M2-2023-Q22-P01'
        whole = gate.problem_index()[pid.rsplit('-',1)[0]]['stem']
        h = draft(3,'D03-closing-01','净题',number=2,原题=[pid])
        text = ('2023年数学二第22题：\n\n' + whole + '\n\n【作答要求】\n'
                '本次只识别第（1）问。\n\n' + gate.SIGNAL_REQUEST)
        self.assertTrue(gate.clean_extra(h,text))
        self.assertFalse(gate.clean_extra(h,text,signal=pid))
        gate.check_signal_activation(3,pid)
        with self.assertRaisesRegex(SystemExit,'须核到实际做过'):
            gate.check_signal_activation(3,'M2-2026-Q22-WHOLE')

    def test_normal_take_requires_real_same_stage_feedback_and_never_skips(self):
        event = 'D03-retest-01'
        opening = draft(3,'D03-opening-01','开场')
        first = draft(3,event,'净题',原题=['M2-2020-Q14-WHOLE'])
        answer = draft(3,event,'核答',原题=['M2-2020-Q14-WHOLE'],预写='是',本事件完='是')
        later = draft(3,'D03-concept-03','讲解',下一段='随后一段')
        drafts = self.items([(opening,'开场'),(first,'局部题面的完整正文'),
                            (answer,'【规范答卷】\n等待真实作答后的答卷。'),(later,'随后一段')])
        self.assertIsNone(gate.check_retest_activation(dict(self.actual_row(event),天=3)))
        state = self.fresh()
        gate.advance(state,opening,'开场')
        gate.save_session(state)
        seal = {'全部通过':True,'规则版本':gate.rules_version(),'成品':[]}
        for p,h,b in drafts:
            seal['成品'].append({'文件':p.name,'通过':True,'类型':h['类型'],
                                 '规则版本':gate.receipt_version(p,[],h['类型'],'GPT'),
                                 '哈希':gate.sha256(p.read_bytes()),'审查绑定':[]})
        take = SimpleNamespace(文件=None, 按用户选择='', 只验=False)
        def effects(path,_state,**_kwargs):
            return gate.Result(), *gate.parse_draft(path.read_text()), path.read_text(), {}
        with patch.multiple(gate, require_day_preparation=lambda *_: (self.day,seal,drafts),
                            needs_review=lambda *_a,**_k:False, gate_one=effects,
                            check_delivery=lambda *_a,**_k:([],[])):
            with self.assertRaisesRegex(SystemExit,'只能按封存顺序取'):
                gate.cmd_take(SimpleNamespace(文件=drafts[2][0].name, 按用户选择='', 只验=False))
            gate.cmd_take(take)
            now = gate.current_session()
            self.assertEqual([x['类型'] for x in now['放行']],['净题'])
            with self.assertRaisesRegex(SystemExit,'待真实提交'):
                gate.cmd_take(take)
            now['阶段'] = '已交待核'
            gate.save_session(now)
            with self.assertRaisesRegex(SystemExit,'尚无已过闸的真实提交核答'):
                gate.cmd_take(take)
            feedback = draft(3,event,'核答', 下一步='接规范答卷', 学生原答=['隔离合成原答'])
            src = self.session / '合成反馈.md'
            raw = raw_text(feedback,'【核答】\n① 隔离合成原答：对。')
            src.write_text(raw,encoding='utf-8')
            gate.log_release(now,src,feedback,raw,'当场')
            gate.save_session(now)
            gate.cmd_take(take)
            now = gate.current_session()
            self.assertEqual([x['类型'] for x in now['放行']],['净题','核答','核答'])
            self.assertEqual(now['阶段'],'段完')
            self.assertIsNone(now['放行'][-1]['学生原答'])
            gate.cmd_take(take)
            self.assertEqual(gate.current_session()['位置'],{'事件':'D03-concept-03','段':1})

    def test_available_and_required_live_steps_remain_distinct(self):
        state = self.fresh(天=29, 恢复事件='D28-error_analysis-01')
        with self.assertRaisesRegex(SystemExit,'先按真实凭据办理'):
            gate.next_prepared_material(gate.preparation_plan(29),[],state)
        state = self.fresh(位置={'事件':'D03-repair-01','段':1},阶段='段完')
        with patch.object(gate,'reserved_work_due',return_value=True):
            with self.assertRaisesRegex(SystemExit,'已有真实占槽'):
                gate.next_prepared_material(gate.preparation_plan(3),[],state)

    def test_required_t3_continuation_cannot_be_skipped_or_claimed_done(self):
        event = 'D10-concept-01'
        plan = gate.preparation_plan(10)
        self.assertTrue(next(e for e in plan['事件'] if e['事件']==event)['固定段'][0]['续讲'])
        feedback = draft(10,event,'核答',预写='是')
        continuation = draft(10,event,'讲解',续讲='是',下一段='第二段')
        second = draft(10,event,'讲解',number=2)
        fixtures = self.items([(feedback,'段后答卷'),(continuation,'必讲下一小节'),(second,'第二段')])
        state = self.fresh(天=10,位置={'事件':event,'段':1},阶段='已交待核')
        gate.advance(state,feedback,fixtures[0][2])
        self.assertEqual(state['阶段'],'待续讲')
        with self.assertRaisesRegex(SystemExit,'尚无已过闸'):
            gate.next_prepared_material(plan, fixtures, state)
        p,h,b = fixtures[0]
        gate.log_release(state,p,h,p.read_text(encoding='utf-8'),'封存')
        self.assertEqual(gate.next_prepared_material(plan,fixtures,state)[0],fixtures[1][0])
        gate.advance(state,continuation,fixtures[1][2])
        with self.assertRaisesRegex(SystemExit,'须收到继续'):
            gate.next_prepared_material(plan,fixtures,state)
        gate.advance(state,draft(10,event,'答疑',用途='续发小结'), '本段小结和段尾')
        self.assertEqual(gate.next_prepared_material(plan,fixtures,state)[0],fixtures[2][0])

    def test_declaring_registered_synonym_does_not_register_other_terms(self):
        state = self.fresh()
        h = draft(3,'D03-concept-03','讲解',新讲=['逆矩阵（可逆、伴随矩阵）'])
        gate.advance(state,h,'这个方阵有逆矩阵时称它可逆。')
        self.assertEqual(state['本次已讲'],['逆矩阵','可逆'])

    def test_preparation_with_empty_reviews_still_fails_gate(self):
        p = next(p for p in gate.package_files(self.original) if 'D03-retest-01' in p.name)
        target = self.day / p.name
        shutil.copyfile(p,target)
        h,b = gate.parse_draft(target.read_text())
        state = self.fresh(恢复事件='D03-retest-01')
        issues = gate.gate_one(target,state,package=True,simulate=True,actor='GPT')[0].errors
        self.assertTrue(any(code == '闸S24' and '需要 2 份' in msg and '现有效 0 份' in msg
                            for code,msg in issues),issues)


if __name__ == '__main__':
    unittest.main()
