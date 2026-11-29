"""以第3天第5段真实停点为起点，核查课内分支。所有学生输入和放行均为临时测试数据。"""
import copy
from functools import lru_cache
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 发送闸门 as gate

BASE = 'e5075445c5c1cbc9d4f2d1d10abe25f1144540c0'
FEEDBACK = '【核答】\n隔离测试。\n\n【规范答卷】\n隔离测试。'
SUMMARY = '【小总结】\n隔离测试。\n\n【段尾】\n隔离测试。'


def require(condition, message):
    if not condition:
        raise ValueError(message)


class RouteCheck:
    def __init__(self, folder):
        self.folder = folder
        self.plan = gate.preparation_plan(3)
        self.events = gate.day_events(3)
        self.drafts = gate.prepared_drafts(gate.PREP_DIR / '第03天')
        self.labels = {p: gate.material_next_labels(self.plan, self.drafts, i)
                       for i, (p, _, _) in enumerate(self.drafts)}
        self.entries = {row['事件']: row for row in self.plan['事件']}
        self.visited = set()
        self.errors = set()
        self.completed = 0

    def stage_errors(self, state, header, body):
        ctx = {'全日流程': True, 'events': self.events}
        return gate.check_progress(header['类型'], dict(header, _body=body), gate.sections(body),
                                   3, header['事件'], int(header['段']), state, ctx)

    def record(self, state, header, body, path=None):
        if path is None:
            raw = '---\n' + '\n'.join(
                f'{k}：' + ('、'.join(v) if isinstance(v, list) else v)
                for k, v in header.items()) + '\n---\n' + body
            path = self.folder / (gate.sha256(raw.encode()) + '.md')
            path.write_text(raw)
        gate.advance(state, header, body)
        state['放行'].append(dict(header, 序号=state['放行'][-1]['序号'] + 1,
                                文件=gate.relpath(path), 哈希=gate.sha256(path.read_bytes())))

    def feedback(self, state):
        pos = state['位置']
        event, seg = pos['事件'], pos['段']
        header = dict(天='3', 类型='核答', 事件=event, 段=str(seg), 学生原答=['隔离测试原答'])
        ids = self.entries[event]['原题']
        if ids:
            header['原题'] = ids
        if not state.get('待发小结'):
            header['下一步'] = '接规范答卷'
        elif any(gate.draft_slot(h) == (event, seg, '答卷') and h.get('本事件完') == '是'
                 for _, h, _ in self.drafts):
            header['本事件完'] = '是'
        require(self.stage_errors(state, dict(header, 学生原答=[]), FEEDBACK), '没有原答也允许核答')
        redo = dict(header, 下一步='等重做')
        redo.pop('本事件完', None)
        for item in (redo, header):
            errors = self.stage_errors(state, item, FEEDBACK)
            require(not errors, (pos, item, errors))
            self.record(state, item, FEEDBACK)

    def summary(self, state):
        waiting = state['待发小结']
        brief = gate.intake_progress(state, 3, '', self.events)[1]
        require('继续' in brief and '小结' in brief, (state['位置'], brief))
        if state.get('事件已完成', {}).get(waiting['事件']):
            pause = dict(state['放行'][-1], 类型='收口', 序号=state['放行'][-1]['序号'] + 1)
            paused = dict(state, 放行=[*state['放行'], pause])
            require('小结' in gate.intake_progress(paused, 3, '', self.events)[1],
                    '临时收口误报日结，跳过本段小结')
        h = dict(天='3', 类型='答疑', 用途='续发小结', 学生提问=['继续'],
                 事件=waiting['事件'], 段=str(waiting['段']), 下一段=waiting['下一段'])
        require(self.stage_errors(state, dict(h, 学生提问=['先等等']), SUMMARY), '错误口令提前发小结')
        errors = self.stage_errors(state, h, SUMMARY)
        require(not errors, (h, errors))
        self.record(state, h, SUMMARY)

    def walk(self, state):
        while True:
            if state['阶段'] in ('待提交', '待重做'):
                self.feedback(state)
            if state.get('待发小结'):
                self.summary(state)
            try:
                item = gate.next_prepared_material(self.plan, self.drafts, state)
            except SystemExit as exc:
                pos = state['位置']
                require(self.entries[pos['事件']]['种类'] == 'closing'
                        and '当场核发收口' in str(exc), (pos, str(exc)))
                require('当场收口' in gate.intake_progress(state, 3, '', self.events)[1], '日末交接误报下一段')
                h = dict(类型='收口', 天='3', 事件=pos['事件'], 段=str(pos['段']), 本事件完='是')
                require(not self.stage_errors(state, h, ''), '应收口时被拦')
                self.record(state, h, '')
                require('日结' in gate.intake_progress(state, 3, '', self.events)[1], '收口后未提示日结')
                self.completed += 1
                return
            slot = gate.draft_slot(item[1])
            choices = [row for row in self.drafts if gate.draft_slot(row[1]) == slot]
            for other in choices:
                if other[0] != item[0]:
                    # 单独核验备选教学稿能够实际承接自己的学生状态；生产课堂仍遵守选题策略。
                    branch = copy.deepcopy(state)
                    self.take(branch, other)
                    self.walk(branch)
            self.take(state, item)

    def take(self, state, item):
        p, _, _ = item
        result, h, b, _, _ = gate.gate_one(p, state, package=True, expect_next=self.labels[p], actor='GPT')
        self.visited.add(p)
        for code, reason in result.errors:
            self.errors.add((p.name, code, reason))
        self.record(state, h, b, p)


def check_reissue_help(state, folder):
    """只检验事务内容准入。正式发送仍须有本次接手报告、独审与放行登记。"""
    unknown = '闸门未识别这次重发请求。请确认条号。要重发第17条，请说“重新输出第17条”。'
    wrong_number = '当前登记的是第17条。请确认你要重发的课堂条号。'
    examples = [
        ('重新讲一下第17条', unknown, True),
        ('重新输出第19条', wrong_number, True),
        ('重新输出第17条', unknown, False),
        ('重新讲一下第17条', unknown + '先算行列式。', False),
        ('重新输出第19条', unknown, False),
        ('', unknown, False),
    ]
    ambiguous = ['先别重新输出第17条。', '如果要重新输出第17条，应该怎么说？',
                 '不要重发第17条，重发第19条。', '重新输出第17条？', '“重新输出第17条”']
    scope = dict(事件='D03-concept-03', 段=5, 原条=17)
    opened = dict(state, 开课记录=[{'原号续课': scope}])
    reissue = dict(类型='重讲', 天='3', 事件=scope['事件'], 段='5', 重发原条='17')
    original = gate.SESSION_DIR / '草稿/第03天/45-D03-concept-03-5-第17条待口令候选.md'
    raw = original.read_text()
    header, delimiter, body = raw.partition('\n---\n')
    require(bool(delimiter), '原第17条缺少稿头')
    lines = [line for line in header.splitlines() if not line.startswith('学生原话：')]
    path = folder / '本次原号重发.md'
    path.write_text('\n'.join([*lines, '学生原话：重新输出第17条']) + delimiter + body)
    result, actual, new_body, *_ = gate.gate_one(path, opened, actor='GPT', review=False)
    require(result.ok and gate.registered_reissue_draft(opened, actual), ('原定稿替换本轮请求', result.errors))
    require(new_body == gate.parse_draft(raw)[1] and
            [kind for kind, _ in gate.prepare_delivery(new_body, opened, actor='GPT')] ==
            ['文字', '图', '文字', '图', '文字', '图', '文字', '图', '文字'], '原第17条正文或四图次序异常')
    for quotes, ok in [(['重新输出第17条'], True), (['你重新讲第17条吧'], True),
                       (['改改第17条然后重新输出'], True), (['重新输出第19条'], False),
                       (['别发', '重新输出第17条'], False), *[([q], False) for q in ambiguous]]:
        draft = dict(reissue, 学生原话=quotes)
        require(gate.registered_reissue_draft(opened, draft) == ok, ('原号准入', quotes))
        require((not gate.reissue_problem(draft, opened)) == ok, ('原号检查', quotes))
    examples.extend((quote, unknown, True) for quote in ambiguous)
    path = folder / '测试事务.md'
    for quote, body, allowed in examples:
        path.write_text(f'---\n类型：事务\n用途：重发口令说明\n天：3\n学生原话：{quote}\n---\n{body}')
        result, *_ = gate.gate_one(path, state, actor='GPT', review=False)
        require(result.ok == allowed, (quote, result.errors))
        if allowed:
            official, *_ = gate.gate_one(path, state, actor='GPT')
            require(not official.ok and any(code == '闸S24' for code, _ in official.errors),
                    '未审查的口令说明不应放行')


@lru_cache(maxsize=None)
def snapshot_json(path):
    data = subprocess.check_output(['git', 'show', f'{BASE}:{path}'], cwd=gate.ROOT)
    return json.loads(data)


def main():
    state = copy.deepcopy(snapshot_json('发送闸门/会话/第03天.json'))
    task = snapshot_json('系统原件/学习记录/系统状态.json')['currentTask']
    # 从同一保存点核登记、历史放行和本轮截止流水，只在临时内存模拟一次新重发。
    previous = next(e for e in reversed(state['放行'])
                    if e['类型'] == '重讲' and gate.classroom_number(e) == 17)
    released = dict(previous, 序号=state['放行'][-1]['序号'] + 1)
    with tempfile.TemporaryDirectory(dir=gate.ROOT) as folder:
        (Path(folder) / '.gitignore').write_text('*\n')
        with patch.object(gate, 'system_task', return_value=task), patch.object(gate, 'head_json', snapshot_json):
            require(gate.outstanding_reissue(state, task['pendingClassroomReissue']), '快照缺本轮重发登记')
            check_reissue_help(state, Path(folder))
            pending = dict(task['pendingClassroomReissue'], afterRelease=34)
            with patch.object(gate, 'system_task', return_value=dict(task, pendingClassroomReissue=pending)):
                require(gate.registered_reissue_scope(state) is None, '旧登记截止流水不能替代本轮登记')
        state['放行'].append(released)
        audit = RouteCheck(Path(folder))
        # 同一轮验收的题库、站卡与登记原话只读；缓存不依赖学生提交的选题策略查询。
        policy = gate.prepared_question_type
        @lru_cache(maxsize=None)
        def default_route(event, words):
            return policy(audit.entries[event], words)
        with patch.object(gate, 'prepared_question_type', lambda row, words: default_route(row['事件'], words)):
            audit.walk(state)
        for issue in sorted(audit.errors):
            print(*issue)
        print(f'教师模拟遍历到收口的组合共 {audit.completed} 条，检查 {len(audit.visited)} 份固定稿。组合覆盖包含备选路线，遇资格阻断仍继续检查下游。')
        require(not audit.errors, '存在分支取稿问题')
        alternatives = {gate.draft_slot(h) for p,h,_ in audit.drafts if p in audit.visited and h['类型']=='净题'}
        forks = sum(sum(gate.draft_slot(h) == slot for _,h,_ in audit.drafts)>1 for slot in alternatives)
        require(audit.completed == 2**forks and forks == 7, '原题路线未覆盖全部七组选项')
        remaining = {p for p, _, _ in audit.drafts if int(p.name[:2]) >= 12}
        references = sorted(int(p.name[:2]) for p in remaining - audit.visited)
        require(references == [32, 40, 50], ('课堂实际未取用的材料', references))
        print('另有3份接手讲解的教师参考答卷，由全稿复查单独核对。')


if __name__ == '__main__':
    main()
