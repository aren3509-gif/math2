"""运行 python3 -B 工具/课中要求局部封存回归.py。

真实入口、封存和放行都指向本回归的临时目录。测试回执均带仅回归标记。
"""
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import shutil
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 发送闸门 as gate


FIRST = 'TEST-opening'
PAST = 'TEST-past'
RETEST = 'TEST-retest'
LESSON = 'TEST-lesson'
QUESTION = 'M2-2000-Q01-WHOLE'
STEM = '求一与一相加所得的结果。'
TOPIC = '本段考试动作'
TAKE = SimpleNamespace(文件=None, 按用户选择='', 只验=False)
SEAL = SimpleNamespace(天='第03天', 恢复=None)


def stage(typ, handoff):
    return {'首稿': [typ], '接手': handoff, '续讲': False}


def row(event, kind, *stages, ranges=()):
    return {'事件':event, '种类':kind, '模式':'固定', '原题':list(ranges),
            '固定段':list(stages), '须净题':kind == 'retest'}


PLAN = {'天':3, '事件': [
    row(FIRST, 'opening', stage('开场', False)),
    row(PAST, 'concept', stage('讲解', True)),
    row(RETEST, 'retest', stage('净题', True), ranges=(QUESTION,)),
    row(LESSON, 'concept', stage('讲解', False), stage('讲解', True)),
]}


class ScopedSealTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.folder = Path(stack.enter_context(TemporaryDirectory(prefix='课中要求局部封存-')))
        self.prep = self.folder / '发送闸门/备课'
        self.session = self.folder / '发送闸门/会话'
        self.classdir = self.prep / '第03天'
        self.classdir.mkdir(parents=True)
        for name in ('进度','开课简报.py','CLAUDE.md','发送闸门.py','实发核对.py','协作同步.py'):
            (self.folder / name).symlink_to(gate.ROOT / name)
        self.log = StringIO()
        stack.enter_context(redirect_stdout(self.log))
        events = [{'id':item['事件'], 'kind':item['种类'], 'rangeIds':item['原题']}
                  for item in PLAN['事件']]
        validator = gate.validate_review

        def check_test_review(review, digest, body, header, secs, typ, ctx):
            self.assertIs(review.get('仅回归'), True)
            return validator(dict(review, 仅回归=False), digest, body, header, secs, typ, ctx)

        stack.enter_context(patch.multiple(
            gate, ROOT=self.folder, PREP_DIR=self.prep, SESSION_DIR=self.session,
            preparation_plan=lambda day: PLAN, day_events=lambda day: events,
            preparation_handoff=lambda day: ('临时交接摘要','回归'),
            teaching_authority=lambda **kw: {'端':'GPT'},
            require_confirmed_rule_files=lambda: None, require_intake=lambda: None,
            check_retest_activation=lambda _: None,
            private_requirement_file=lambda req_id: self.folder/'私有证据'/f'{req_id}.json',
            system_task=lambda: {'contentDay':3, 'currentEventId':FIRST},
            selftest=lambda **kw: True, validate_review=check_test_review,
            main_methods=lambda: {'特-1':'回归用首选办法'},
            problem_index=lambda: {QUESTION.rsplit('-', 1)[0]: {'stem':STEM}},
        ))
        self.pic = self.classdir / '样例.png'
        # 图片字节参与正式交付指纹。采用窄图，封存漂移测试无需调用宽图排版。
        existing = gate.SYS / '资料/图解/教学准备/D2Fix-行列式-二阶.png'
        shutil.copyfile(existing, self.pic)
        self.prepared()
        self.seal_file = self.classdir / '封存.json'

    def file(self, name, event, typ, body, *, directory=None, segment=1, label=None, **metadata):
        header = {'类型':typ, '天':3, '事件':event, '段':segment,
                  '段名':label or name, **metadata}
        src = (directory or self.classdir) / name
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text('---\n' + '\n'.join(f'{k}：{v}' for k,v in header.items())
                       + '\n---\n' + body + '\n', encoding='utf-8')
        return src

    def teacher_answer(self, name, event, label, following, **fields):
        operand, result = ('一', '二') if event == RETEST else ('三', '六')
        text = ('【规范答卷】\n题意要求两个相同的数相加。\n\n'
                f'这两个数分别取{operand}，所得结果是{result}。\n\n'
                f'答题写出本次所求的{result}。')
        return self.file(name, event, '核答', text, 预写='是', 本事件完='是',
                         主法='特-1', 下一段=following, label=label, **fields)

    def lesson(self, name, event, label, following, *, handoff=False, picture=False, segment=1):
        body = (f'{label}\n学完能在考试中检查一次简单加法。\n'
                f'从头讲起，{TOPIC}是把相同的数加在一起。\n\n'
                '【题目与条件】\n已知用两个位置分别记录同一个数。\n\n'
                '【步骤】\n第1步：相加这两个位置的数\n两个位置各取一，合起来是二。\n'
                '这样可以对照题目检查应当交的结果。\n')
        if picture:
            body += f'\n看图，区分第一行的两个位置。\n![隔离样例]({gate.relpath(self.pic)})\n'
        head = {}
        if handoff:
            head['接手对应'] = '①第1步'
            body += '\n【接手】\n① 把两处各改成三，写出修改后相加的结果。\n'
        body += (f'\n【段尾】\n本段计划5分钟，还剩1段。下一段是{following}。\n'
                 '写完按本段要求交回。')
        return self.file(name, event, '讲解', body, segment=segment, label=label,
                         下一段=following, **head)

    def prepared(self):
        self.opening = self.file('01.md', FIRST, '开场',
                                 '本日顺序\n学完会知道本日练习的安排。\n\n'
                                 '1. 先核先前学过的内容。\n2. 完成下一道复验题。\n3. 理解最后两段示例。')
        self.past = self.lesson('02.md', PAST, '第一讲', '复验题', handoff=True)
        self.past_answer = self.teacher_answer('03.md', PAST, '第一讲', '复验题')
        self.clean = self.file('04.md', RETEST, '净题',
                               f'2000年数学二第1题\n\n【题目与条件】\n{STEM}'
                               '\n\n【作答要求】\n独立完成，写完拍照发我。',
                               原题=QUESTION, label='复验题')
        self.clean_answer = self.teacher_answer('05.md', RETEST, '复验题', '后续第一讲', 原题=QUESTION)
        self.target = self.lesson('06.md', LESSON, '后续第一讲', '后续第二讲')
        self.later = self.lesson('07.md', LESSON, '后续第二讲', '全日结束', handoff=True,
                                 picture=True, segment=2)
        self.later_answer = self.teacher_answer('08.md', LESSON, '后续第二讲', '全日结束', segment=2)
        for path in gate.package_files(self.classdir):
            self.review(path, [], '甲旧')
            self.review(path, [], '乙旧')

    def review(self, draft, requirements, tag, *, actor='GPT', reviewer=None):
        raw = draft.read_text(encoding='utf-8')
        header, body = gate.parse_draft(raw)
        state = {'天':3, '新要求':requirements}
        build_ctx = gate.build_ctx
        with patch.object(gate, 'build_ctx', lambda s, h: build_ctx(s, h, package=draft.is_relative_to(self.prep))):
            test_path = gate.make_fixture(draft, header, body, raw, state)
        item = gate.load_json(next(test_path.parent.glob('*.审查*.json')))
        shutil.rmtree(test_path.parent)
        for key, value in item['逐项'].items():
            if key.startswith('备课交接·'):
                value.update(依据位置=gate.relpath(draft) + ':1', 说明='合成回归核对同一备课交接及对应的材料。')
        item.update(写稿端=actor, 审查端=actor, 审查会话=reviewer or tag,
                    审查者=f'{tag}（独立审查子代理）',
                    图文指纹=gate.delivery_digest(gate.delivery_record(gate.prepare_delivery(body,state))))
        path = Path(str(draft) + f'.审查-{tag}.json')
        gate.save_json(path, item)
        return path

    def guarded(self, callback, *args):
        """失败时保留公用入口的实际拦截原因。"""
        try:
            return callback(*args)
        except SystemExit as exc:
            self.fail(f'{exc}\n{self.log.getvalue()}')

    def start(self, legacy=False):
        self.guarded(gate.cmd_seal, SEAL)
        if legacy:
            seal = gate.load_json(self.seal_file)
            for item in seal['成品']:
                item.pop('封存要求版本', None)
            gate.save_json(self.seal_file, seal)
        self.guarded(gate.cmd_open, SimpleNamespace(天=3, 原话='开始第3天', 重开=False))
        self.guarded(gate.cmd_take, TAKE)
        self.guarded(gate.cmd_take, TAKE)
        self.feedback(PAST)
        self.guarded(gate.cmd_take, TAKE)
        self.assertTrue(gate.current_session()['事件已完成'][PAST])

    def feedback(self, event):
        fields = {'原题':QUESTION} if event == RETEST else {}
        result = '二' if event == RETEST else '六'
        answer = f'此次作答的结果写成{result}'
        draft = self.file(f'{event}.md', event, '核答',
                          f'【核答】\n① {answer}：对。\n你写出的结果已对照条件核实。'
                          '\n这次提交只包含这一项结果。',
                          directory=self.session/'草稿/第03天',
                          学生原答=answer, 下一步='接规范答卷', **fields)
        self.review(draft, gate.current_session()['新要求'], '当场甲')
        self.guarded(gate.cmd_check, SimpleNamespace(草稿=[str(draft)]))

    def add_requirement(self):
        gate.cmd_require(SimpleNamespace(原话='请以后说清楚这里。', 要求='讲解标出考试动作。',
                                     适用=['讲解'], 替换=None, 禁用=None, 必含=[TOPIC]))
        return gate.current_session()['新要求']

    def test_retains_issued_lecture_and_later_block_from_legacy_full_seal(self):
        self.start(legacy=True)
        prior = gate.session_releases(gate.current_session())
        old = gate.load_json(self.seal_file)['成品']
        reqs = self.add_requirement()
        for typ in ('净题','核答'):
            self.assertEqual(gate.rules_version([],typ), gate.rules_version(reqs,typ))
        self.assertNotEqual(gate.rules_version([],'讲解'), gate.rules_version(reqs,'讲解'))
        with self.assertRaisesRegex(SystemExit,'本类型当前要求双审'):
            gate.require_day_preparation(3, reqs, 'GPT')
        with self.assertRaisesRegex(SystemExit,'本类型当前要求双审'):
            gate.cmd_open(SimpleNamespace(天=3, 原话='重新开始第3天', 重开=True))
        self.guarded(gate.cmd_open, SimpleNamespace(天=3, 原话='开始今天的课', 重开=False))
        self.guarded(gate.cmd_take, TAKE)
        self.assertEqual(gate.current_session()['放行'][-1]['类型'],'净题')
        self.feedback(RETEST)
        self.assertEqual(gate.current_session()['放行'][-1]['来源'],'当场')
        self.guarded(gate.cmd_take, TAKE)
        before = gate.session_path(3).read_bytes()
        with self.assertRaisesRegex(SystemExit,'本类型当前规则重审'):
            gate.cmd_take(TAKE)
        self.review(self.target,reqs,'甲新')
        self.review(self.target,reqs,'他端',actor='Claude')
        self.guarded(gate.cmd_seal, SEAL)
        with self.assertRaisesRegex(SystemExit,'本类型当前规则重审'):
            gate.cmd_take(TAKE)
        good_seal = self.seal_file.read_bytes()
        self.review(self.target,reqs,'乙新',reviewer='甲新')
        with self.assertRaises(SystemExit):
            gate.cmd_seal(SEAL)
        self.assertEqual(self.seal_file.read_bytes(),good_seal)
        self.assertEqual(gate.session_path(3).read_bytes(),before)
        self.review(self.target,reqs,'乙新')
        with self.assertRaisesRegex(SystemExit,'本类型当前规则重审'):
            gate.cmd_take(TAKE)
        self.guarded(gate.cmd_seal, SEAL)
        resealed = gate.load_json(self.seal_file)['成品']
        for i, (before_item, after_item) in enumerate(zip(old,resealed)):
            if i == 5:
                self.assertEqual(after_item['规则版本'],gate.rules_version(reqs,'讲解'))
                self.assertEqual(len(after_item['审查']),2)
            else:
                self.assertEqual(before_item,{k:v for k,v in after_item.items() if k!='封存要求版本'})
        self.guarded(gate.cmd_take, TAKE)
        entries = gate.session_releases(gate.current_session())
        self.assertEqual(entries[:len(prior)],prior)
        self.assertEqual(entries[-1]['规则版本'],gate.rules_version(reqs,'讲解'))
        with self.assertRaisesRegex(SystemExit,'本类型当前规则重审'):
            gate.cmd_take(TAKE)

    def test_live_rechecks_whole_seal_and_refuses_drift(self):
        self.start()
        reqs = self.add_requirement()
        before = gate.session_path(3).read_bytes()
        old = self.seal_file.read_bytes()
        with self.assertRaisesRegex(SystemExit,'整日清单'):
            gate.require_day_preparation(3, reqs, 'Claude', True)
        draft = self.later.read_bytes()
        self.later.write_bytes(draft + '改动。'.encode())
        with self.assertRaisesRegex(SystemExit,'实物或双审绑定已变'):
            gate.cmd_take(TAKE)
        self.later.write_bytes(draft)

        picture = self.pic.read_bytes()
        self.pic.write_bytes(picture + b'drift')
        with self.assertRaisesRegex(SystemExit,'课前复核未通过'):
            gate.cmd_take(TAKE)
        self.assertIn('未核准本次准备发送的图文',self.log.getvalue())
        self.pic.write_bytes(picture)

        receipt = gate.review_files(self.later)[0]
        saved = receipt.read_bytes()
        rv = gate.load_json(receipt)
        rv['考核池长度'] -= 1
        gate.save_json(receipt, rv)
        with self.assertRaisesRegex(SystemExit,'实物或双审绑定已变'):
            gate.cmd_take(TAKE)
        altered = gate.load_json(self.seal_file)
        altered['成品'][6]['审查绑定'] = gate.review_bindings(self.later,gate.rules_version([], '讲解'),'GPT')
        gate.save_json(self.seal_file, altered)
        with self.assertRaisesRegex(SystemExit,'课前复核未通过'):
            gate.cmd_take(TAKE)
        self.assertIn('考核池长度必须照当前审查包填写',self.log.getvalue())
        receipt.write_bytes(saved)

        rv = gate.load_json(receipt)
        handoff = next(key for key in rv['逐项'] if key.startswith('备课交接·'))
        del rv['逐项'][handoff]
        gate.save_json(receipt, rv)
        altered['成品'][6]['审查绑定'] = gate.review_bindings(self.later,gate.rules_version([], '讲解'),'GPT')
        gate.save_json(self.seal_file, altered)
        with self.assertRaisesRegex(SystemExit,'课前复核未通过'):
            gate.cmd_take(TAKE)
        self.assertIn('漏审 备课交接·',self.log.getvalue())
        receipt.write_bytes(saved)

        altered['成品'][6]['封存要求版本'] = '0' * 16
        gate.save_json(self.seal_file, altered)
        with self.assertRaisesRegex(SystemExit,'快照无法核回'):
            gate.cmd_take(TAKE)
        self.assertEqual(gate.session_path(3).read_bytes(),before)
        self.seal_file.write_bytes(old)
        self.guarded(gate.cmd_take, TAKE)


if __name__ == '__main__':
    unittest.main()
