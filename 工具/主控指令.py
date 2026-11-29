"""从现行课堂、稿件和审查包生成只读的教师指令。学生输出由原闸门独立生成。"""
from copy import deepcopy
from functools import lru_cache
import json
from pathlib import Path
import shlex
import sys


# 每项依次给出责任人、动作、验收证据和退回去向。与原命令的返回码配合使用。
STAGES = {
    '接手': ('主控', '独立检出指定 main，核远端释放点之后的提交和本会话授课凭据，读当日交接及课前必读。',
           '远端提交、授课端、实际事件和待答位置均有原件可查。', '他会话持权就告知学生；停在只读核对。'),
    '备课': ('作者', '从日表定位本段的条件和全部所求，逐问重算并在首次使用前解释术语；逐图核对读图次序。',
           '当前稿、母本范围、图序及适用的四宽预览可复查。净题只含题面和作答要求。', '题意、运算或呈现有误交作者修正，再按新版出包。'),
    '冷读': ('新冷读者', '只读分配的学生材料，按初学者看到的次序逐句说明此时能做什么；逐张核图。',
           '本人保留首次判词，标出原句、卡点、是否必改，绑定本稿及图文；必改清零才送独审。', '必改交作者，新稿换未读过本段者冷读。'),
    '独审': ('独立审查者', '从本稿正式包逐项、逐处核题意与数学，独立完成考核，提交自己的首次原件。',
           '正常闸门校验身份、版本、图文、引用、考核及适用冷读；固定稿须两份不同审者有效回执。', '正文错交作者；回执自身不合格保留首件，换合格独立审者。'),
    '取稿': ('主控', '按当前事件和待答位置用取 --只验；在教师隔离快照上验证错序、单审、缺审及恢复。',
           '应放行者退出0，应拦者非0且原因正确，恢复后再次放行；只验前后真实课堂哈希相同。', '按原闸门原因回到课序、作者或独审环节，复验同一失败。'),
    '课堂': ('持权教师', '核对学生此刻的真实原话，分别辨别正式开课、指定原号重发和课内继续；按触发走正常入口。',
           '真实口令能定位；发送时仅用闸门放行图文，按原号、图序及平台实发凭据逐项核对。', '缺真实触发停在待命；缺平台回件记待核。教师快照只作演练。'),
    '保存': ('主控与独立流程审查者', '从本次改动生成流程审查包，审者独立核原件；主控按同一基线预演、保存并回读远端。',
           '流程首次原件被正常保存入口接受，远端 main 完整 SHA 等于本地保存提交，课堂记录可对账。', '流程卷不合格保全原件再独审；远端前进先核差异及持权。'),
    '验收': ('主控', '逐项连接问题、修订和正常入口正反例；分开记录教师等待、真实课堂、平台回执和用量。',
           '每个通过项都有同版可复跑证据；缺件写待核，附缺哪件及下一步。', '将失败分到具体责任人，复测失败点及受影响的正常路径。'),
}

# 同一环节的目标、输入、权限与产物随正常入口发给主控，也供逐环节读回。
STAGE_SCOPE = {
    '接手': ('确认本会话可维护的课次和停点', '远端 main、授课权、本天交接及真实流水', '只核对持权身份；他会话持权须停。', '完整提交号、持权核验及待办位置'),
    '备课': ('交可交审的本段学生稿', '本段日表、母本、学生已学词与真实反馈', '受保护的题面、方法与答案按原定教学时点释放。', '逐问对应的图文稿及复算'),
    '冷读': ('查出本稿初学者第一次读不懂的位置', '本稿学生冷读目录的图文、已学词及原反馈', '只给本稿学生输入；作者、往轮读者和正式审者不能兼任。', '绑定本稿的首次逐句判词'),
    '独审': ('判定本版是否满足正式审查包全部适用项', '当次正式包、本稿空白回执、适用时的本版冷读原件', '本端独立判卷，隐藏其他审者判词；首次退回原样保留。', '带身份、逐项、逐处与考核的首次回执'),
    '取稿': ('验证此停点可取的唯一成品', '真实停点、同版图文及正式回执，教师验证用隔离副本', '教师快照只写隔离目录；真实课堂取用须有当次口令。', '退出码、原判、图文及只验前后状态哈希'),
    '课堂': ('按学生真实触发交付本条并核实实发', '当次真实原话、实际停点、已放行图文及平台回件', '教师不得把候选、演练、示例或代答登记为学生作答。', '本条放行和平台核对证据，缺项写待核'),
    '保存': ('让远端 main 能完整复原本轮成果', '本次差分、保存基线、独立流程卷与实际持权凭据', '只有持权端执行实际保存；禁止把教师演练并入课堂流水。', '预演结果、独立首件、提交及远端读回'),
    '验收': ('判断每项整改是否在正常入口兑现', '原始失败、同版修订、正常入口结果及实际耗时', '主控自验；教师实测、真实课堂与账户消耗分别据实记录。', '逐项结论、证据、未决项和退回去向'),
}

COMMAND_STAGES = {
    '状态': '接手', '接手报告模板': '接手', '备课清单': '备课', '审查包': '独审',
    '封存': '独审', '试': '取稿', '取': '取稿', '核': '课堂', '开课': '课堂',
    '实发核对': '课堂', '流程审查包': '保存', '日结检查': '保存', '备课检查': '验收',
    '日报': '验收', '自检': '验收', '对照表': '验收', '确认规则文件': '验收',
    '确认对照': '验收', '落地要求': '验收', '新要求': '课堂', '考核锚点': '独审',
}
DISPATCH = '相同输入一次出包。检索、逐字节比对由程序做；独立冷读与数学复算按风险选能胜任的最低档。可独立的任务并行；发现重复等待、误判或档位不合适即调整，记录原因和同口径用时。'
TRIGGER = '维护、教师演练和交接示例均无课堂触发效力。开课、原号重发、课内继续分别取学生当次真实原话。'
SOURCE_INDEX = '资料/教学备课母本/同型训练索引.json'
FORMAL_REVIEW_ACTION = '一次走完本版全部适用项。每条必改写明原句或图格、问题、具体改法和验收办法。'


@lru_cache(maxsize=2)
def source_rows(index):
    return {row['rangeId']: row for row in json.loads(index.read_bytes())['ranges']}


def source_refs(gate, header):
    result = []
    ids = gate.split_items(header.get('原题', []))
    if ids:
        index = gate.SYS / SOURCE_INDEX
        rows = source_rows(index)
        for key in ids:
            row = rows.get(key, {})
            result.append({'范围': key, '原件': str((gate.SYS / row['stepsSource']).relative_to(gate.ROOT))
                           if row.get('stepsSource') else '母本定位待核', '逐问所求': row.get('requiredOutputs') or '待核'})
    elif header.get('事件'):
        result.append({'日表事件': header['事件'], '段': header.get('段'), '范围': header.get('段名'),
                       '查阅': '按本天备课清单定位此事件的资料和段序'})
    return result


def card(role, target, inputs, actions, boundary, artifact, acceptance, retry):
    return {'责任人': role, '目标': target, '可见输入': inputs, '执行动作': actions, '权限边界': boundary,
            '交付物': artifact, '通过条件': acceptance, '退回处理': retry}


def draft_scope(gate, path, header, fixed):
    scope = {'天': header['天'], '事件': header.get('事件'), '段': header.get('段'),
             '类型': header['类型'], '用途': header.get('用途') or ('课前固定稿' if fixed else '当场课堂稿'),
             '课题': header.get('段名'), '原题标识': gate.split_items(header.get('原题'))}
    prefix = path.name.partition('-')[0]
    if fixed and prefix.isdecimal():
        scope['备课文件序号'] = prefix
    if header['类型'] == '重讲' and header.get('重发原条'):
        scope['课堂原条号'] = header['重发原条']
    return scope


def cold_scope_action(scope):
    action = '以本稿范围确定要读的课题和任务。学生原话是核对相关障碍的证据。'
    if '课堂原条号' in scope:
        action += f"本稿按课堂原号重发第{scope['课堂原条号']}条，核对同一事件同一段的相关反馈。"
    else:
        if '备课文件序号' in scope:
            action += f"备课文件序号{scope['备课文件序号']}只定位备课文件。"
        action += '课堂流水由实际放行产生。历史重发口令只定位其原课堂条目。'
    return action + '将与本稿对应的具体卡点及同类讲解问题用于本次判断。'


def cold_instructions(scope):
    goal = '按学生实际可见顺序读' + (f"《{scope['课题']}》" if scope['课题'] else '本次图文')
    return goal, [cold_scope_action(scope), STAGES['冷读'][1], '标明哪句话第一次用到未学的词，图上哪一格、哪一步找不到。']


def confirmed_net_predecessor(gate, state, event, segment):
    if (state.get('阶段') != '已交待核' or state.get('待发小结')
            or state.get('位置') != {'事件': event, '段': segment}
            or not gate.actual_feedback(state, '接规范答卷', prepared=False)):
        return False
    for row in reversed(gate.session_releases(state)):
        if row.get('类型') not in ('开场', '净题', '讲解', '重讲'):
            continue
        if (row['类型'] != '净题' or row.get('来源') != '封存' or not row.get('包')
                or row.get('事件') != event or str(row.get('段')) != str(segment)
                or not row.get('文件') or not row.get('哈希')):
            return False
        path = gate.ROOT / row['文件']
        for source in (path, path.parent / '审查原稿' / (row['哈希'] + '.md')):
            if not source.resolve().is_relative_to(gate.ROOT.resolve()) or not source.is_file():
                continue
            raw = source.read_text(encoding='utf-8')
            if gate.sha256(raw.encode()) == row['哈希']:
                header, _ = gate.parse_draft(raw)
                return header.get('类型') == '净题' and gate.draft_slot(header)[:2] == (event, segment)
        return False
    return False


def selected_first_type(gate, entry, choices):
    if len(choices) == 1:
        return choices[0][0]['类型']
    try:
        return gate.prepared_question_type(entry)
    except SystemExit:
        return '未获许可'


def delivery_scope(gate, path, header, body, state, fixed):
    """只提供教师用的投放阶段；不复述作答、题解或审查结论。"""
    classroom_state = state
    if fixed:
        state = {'天': int(header['天']), '新要求': state.get('新要求', [])}
    typ = header['类型']
    event, segment, _ = gate.draft_slot(header)
    sections = gate.sections(body)
    waiting = state.get('待发小结') or {}
    has_pending_summary = (waiting.get('事件'), waiting.get('段')) == (event, segment)
    feedback_first = has_pending_summary and gate.feedback_before_summary(state)
    sources = ['本稿稿头与正文分节', '发送闸门.py 的 check_progress、advance、pending_tail_release']
    stages = [label for label in ('核答', '规范答卷', '小总结', '段尾') if gate.has_section(sections, label)]
    delivery = '本稿正文与原位图片同一课堂条发送'
    if stages:
        delivery += '，本条包含' + '、'.join(stages)
    before = '按当前获准的备课或课堂入口交付本稿'
    next_step = '按本稿段尾及正常闸门状态办理后续'

    if fixed and state['天'] >= 3 and (typ == '净题' or header.get('预写') == '是'):
        day = int(header['天'])
        drafts = gate.prepared_drafts(gate.PREP_DIR / f'第{day:02d}天')
        choices = [(h, b) for _, h, b in drafts if gate.draft_slot(h) == (event, segment, '首稿')]
        entry = next((item for item in gate.preparation_plan(day)['事件'] if item['事件'] == event), {})
        segments = entry.get('固定段') or []
        policy = segments[segment - 1] if 0 < segment <= len(segments) else {}
        planned = set(policy.get('首稿', []))
        actual = {h['类型'] for h, _ in choices}
        if typ == '净题':
            if '净题' not in planned or actual != planned or len(choices) != len(planned):
                raise ValueError('净题的同段首稿与现行备课清单不一致')
            first = selected_first_type(gate, entry, choices)
            sources += ['同段备课清单、实际首稿和 next_prepared_material',
                        '备选首稿按 prepared_question_type 与现行 T1 题源选择']
            delivery = '只发题面和作答要求（题面原有图片随题原位发）'
            if first != '净题':
                return {'本稿前': f'日表列有净题备选，现行题源首稿为{first}。本稿可作条件备课；只有正常选择器依法取到本稿才可起用',
                        '本稿发送': f'当前不可向学生起用本稿。若正常取到本稿，{delivery}',
                        '继续时机': '若依法发出净题，随后等学生实际提交，再针对原答核答',
                        '依据': sources}
            return {'本稿前': '到本段并由正常选择器取到本稿后发题', '本稿发送': delivery,
                    '继续时机': '发题后等学生实际提交，再针对原答核答', '依据': sources}
        if (planned == actual == {'讲解'} and len(choices) == 1 and policy.get('接手')
                and gate.has_section(gate.sections(choices[0][1]), '接手')
                and gate.separate_summary(state, '讲解') and gate.feedback_before_summary(state)):
            return {'本稿前': '本段日表只排带接手的讲解；本稿是课前预写的教师参考答卷，可在备课中独审',
                    '本稿发送': '仅供教师参考，无学生投放；收到实际接手作答后另写针对原答的核答并过闸',
                    '继续时机': '按实际核答完成后学生另说“继续”的时点，另发该段小总结和段尾',
                    '依据': [*sources, '本段备课清单首稿及接手标记、稿头“预写：是”',
                             '正常选择器按实际核答进入下一阶段；接手段适用 RQ-3097aa43520e4e00']}
        if '净题' not in planned or '净题' not in actual:
            raise ValueError('预写规范答卷没有正常选择器可取的独立净题前序；请按讲解或重讲后的当场核答路径派工')
        sources += ['同段备课清单列有独立净题；当前首稿由 prepared_question_type 和 T1 题源决定',
                    'next_prepared_material 的已交待核分支及 actual_feedback']
        before = '须有同段已合法放行的独立净题和学生实际作答，且针对原答的核答已放行并登记“下一步：接规范答卷”'
        if len(choices) > 1:
            first = selected_first_type(gate, entry, choices)
            if first != '净题':
                confirmed = confirmed_net_predecessor(gate, classroom_state, event, segment)
                if confirmed:
                    try:
                        confirmed = gate.continuation_fixed_material(classroom_state)[1].resolve() == path.resolve()
                    except SystemExit:
                        confirmed = False
                if not confirmed:
                    after = '独立净题路线合法取到本稿后，发完再按本稿段尾办理'
                    if first == '讲解':
                        after = '走当前接手讲解时先核答，再等“继续”另发小结和段尾；' + after
                    return {'本稿前': f'日表列有净题备选，现行题源首稿为{first}。本稿可作条件备课独审。{before}',
                            '本稿发送': f'当前不可向学生起用本稿。若实况满足前序并按正常选择器取到本稿，{delivery}',
                            '继续时机': after,
                            '依据': sources}
                before = f'现行题源首稿为{first}。本段已有经哈希核对的净题放行和真实核答凭据，仍须由正常选择器取用'
    elif gate.separate_summary(state, typ):
        sources.append('现行登记的正文与小结分发要求（separate_summary、feedback_before_summary）')
        if gate.feedback_before_summary(state) and gate.has_section(sections, '接手'):
            next_step = '发本稿后等作答；放行针对原答的核答后再等“继续”，另发小总结和段尾'
        else:
            next_step = '发本稿后等“继续”，另发小总结和段尾'
        delivery += '；小总结与段尾另发'
        if typ == '重讲':
            before = '同段重讲按当前课堂阶段办理；标记原号时须核对原放行及本次明确请求'
        elif header.get('续讲') == '是':
            before = '同段针对原答核答后，到达待续讲阶段再取本稿'
        elif fixed:
            before = '前序教学办完后，按本事件本段的正常选稿结果取讲解；前条段尾若等“继续”，先核该回复'
    elif typ == '核答' and feedback_first:
        if header.get('预写') == '是' or header.get('下一步') == '接规范答卷' or '段尾' in stages:
            raise ValueError('本段当前是接手后的当场核答路径，不能套用独立净题预写答卷')
        before = '同段讲解或重讲已经发送，收到学生本次实际接手作答后才发本稿'
        sources.append('同事件同段的当前待发小结登记，以及 RQ-3097aa43520e4e00')
        next_step = ('先等学生重做并核完，再等“继续”另发小总结和段尾'
                     if header.get('下一步') == '等重做' else '本稿核答完成后等学生说“继续”，另发小总结和段尾')
    elif typ == '核答':
        before = '收到学生实际提交后，按当前同段待提交或待重做状态针对原答核答'
        if header.get('下一步') == '接规范答卷':
            next_step = '放行本条核答后按已交待核状态取规范答卷'
        elif header.get('下一步') == '等重做':
            next_step = '先等实际重做并核答'
    elif header.get('用途') == '续发小结':
        before = '同段正文已发；有接手时须先核答完成，此后收到单独的“继续”才发本稿'

    if '段尾' in stages:
        after = deepcopy(state)
        gate.advance(after, header, body)
        after['放行'] = [{'类型': typ, '文件': gate.relpath(path),
                           '哈希': gate.sha256(path.read_text(encoding='utf-8').encode())}]
        if gate.pending_tail_release(after):
            next_step = '本条发完，收到学生随后单独的“继续”，绑定本条放行流水才开下一段'
    return {'本稿前': before, '本稿发送': delivery, '继续时机': next_step, '依据': sources}


def handoffs(gate, *, path, header, body, metadata, student_files, packet_name, review_ids, fixed,
             item_folder, reading_manifest=None):
    """调用处已通过正常出包和字节核对，以本次正式包的适用条目决定派工。"""
    binding = {k: metadata[k] for k in ('草稿哈希', '图文指纹', '版本')}
    name = metadata['稿件']
    target = ' '.join(str(part) for part in (f"第{header['天']}天", header.get('事件'),
                     f"第{header['段']}段" if header.get('段') else '', header['类型']) if part)
    cold = gate.COLD_READ_REQUIREMENT in review_ids
    needed = 2 if fixed else 1
    review_input = list(reading_manifest) if reading_manifest else [packet_name]
    tasks = {
        '主控': card('主控', target + ' 的教师侧验收', [name, packet_name, '批次.json'],
                   ['核对稿件、图文及回执哈希。', '先派新冷读，过后才送正式审查。' if cold else '正式包无冷读条目，直接按包独审。',
                    f'派给{needed}名独立审查者，各自首次作答。' + ('收齐同版两份意见，合并后一次交作者。' if fixed else ''), DISPATCH], TRIGGER,
                   '原始退回、同版有效回执、正常取稿或核发的教师侧证据', STAGES['取稿'][2], STAGES['取稿'][3]),
        '作者': card('作者', target + ' 按母本逐问成稿', [name, *source_refs(gate, header)],
                   [STAGES['备课'][1], '核每个条件怎样用于推导，示例与原题的阶数、对象和输出分别对齐。逐项修正，自查图前图后及重复，只改所需。'],
                   '教师来源只在备课侧流转；保留学生自己选择、作答的环节。', '修订稿、逐问复算和相应配图',
                   STAGES['备课'][2], STAGES['备课'][3]),
        '独审': card('独立审查者', target + ' 独立判卷', [*review_input, f'{item_folder}/空白回执.json', *(['本版已过冷读原件'] if cold else [])],
                   [STAGES['独审'][1], '先独立复算，再核逐处引文、考核与所指原页；据实给过、不过或不适用。', FORMAL_REVIEW_ACTION],
                   '本端独立于作者、冷读者及另一正式审者；不读其他正式审者的回执。', '本人独立填写且未被覆盖的首份正式回执',
                   f'本人的回执由正常闸门核验；本稿共需{needed}份有效独审。', STAGES['独审'][3]),
    }
    if header['类型'] in ('讲解', '重讲'):
        terms = gate.terms()['术语']
        used = gate.detect_terms(body, terms)
        tasks['作者']['旧知首用核对'] = {
            '来源': '发送闸门/术语.json',
            '本稿命中': [{'词': term['词'], '已讲课次': term['已讲']}
                         for term in terms if term.get('需复习') and term.get('已讲') and term['词'] in used],
            '核法': '结合本课已复习记录，定位学生第一次需要用它的句或图格。审查前遮住后文，'
                    '核对当时能否由先前的一句话和实例完成这一步。已有合适实例就前移或引用，避免重复讲。'}
    if cold:
        scope = draft_scope(gate, path, header, fixed)
        goal, actions = cold_instructions(scope)
        tasks['冷读'] = card('新冷读者', goal, list(student_files), actions,
                          '只交付学生冷读目录中的列名文件；不提供教师稿、母本、审题考核、答案或以前的判词。',
                          '按阅读顺序写首次原话、必须改之处和本次判定', STAGES['冷读'][2], STAGES['冷读'][3])
        tasks['冷读']['本稿范围'] = scope
    for task in tasks.values():
        task['本次绑定'] = binding.copy()
    for task in tasks.values():
        task['课堂投放'] = deepcopy(metadata['课堂投放'])
    return tasks


def validate_handoffs(tasks, *, review_ids, cold_id, binding, scope):
    """发布派工前逐卡核角色、八个必填项和同版绑定，失败由批次的临时目录整体回滚。"""
    roles = {'主控', '作者', '独审'}
    if cold_id in review_ids:
        roles.add('冷读')
    if set(tasks) != roles:
        raise ValueError('派工角色与本稿正式包不一致')
    expected = {key: binding[key] for key in ('草稿哈希', '版本', '图文指纹')}
    owners = {'主控': '主控', '作者': '作者', '冷读': '新冷读者', '独审': '独立审查者'}
    for role, task in tasks.items():
        if not isinstance(task, dict) or task.get('责任人') != owners[role]:
            raise ValueError(f'{role}派工责任人与正式角色不符')
        if task.get('本次绑定') != expected:
            raise ValueError(f'{role}派工未绑定本稿、图文和规则版本')
        if task.get('课堂投放') != binding['课堂投放']:
            raise ValueError(f'{role}派工的课堂投放路径与当前稿件不一致')
        for field in ('责任人', '目标', '可见输入', '执行动作', '权限边界', '交付物', '通过条件', '退回处理'):
            value = task.get(field)
            if field in ('可见输入', '执行动作'):
                valid = isinstance(value, list) and bool(value) and all(
                    isinstance(item, dict) and bool(item) or isinstance(item, str) and bool(item.strip()) for item in value)
            else:
                valid = isinstance(value, str) and bool(value.strip())
            if not valid:
                raise ValueError(f'{role}派工的{field}缺失或内容为空')
    if '冷读' in tasks:
        cold = tasks['冷读']
        if sorted(cold['可见输入']) != sorted(binding['冷读输入']):
            raise ValueError('冷读派工输入与本稿学生材料不一致')
        goal, actions = cold_instructions(scope)
        if cold.get('本稿范围') != scope or cold['目标'] != goal or cold['执行动作'] != actions:
            raise ValueError('冷读派工范围、目标或动作与当前稿件不一致')


def stage_card(stage):
    role, action, accept, retry = STAGES[stage]
    goal, inputs, boundary, artifact = STAGE_SCOPE[stage]
    return {'环节': stage, **card(role, goal, inputs, action, boundary, artifact, accept, retry)}


def locate(gate, value):
    path = (gate.ROOT / value).resolve()
    fixed = path.is_relative_to(gate.PREP_DIR)
    if not (fixed or path.is_relative_to(gate.SESSION_DIR / '草稿')) or not path.is_file() or path.suffix != '.md':
        raise ValueError('请选择本仓库现行备课稿或会话草稿目录里的实际稿件')
    raw = path.read_text(encoding='utf-8')
    header, body = gate.parse_draft(raw)
    if not header.get('天') or not header.get('类型') or not header.get('事件') and header['类型'] != '事务':
        raise ValueError('稿头缺天、事件或类型')
    if fixed and path not in gate.package_files(gate.PREP_DIR / f"第{int(header['天']):02d}天"):
        raise ValueError('已被修订替代或未入现行固定稿清单；请从正常取稿入口选稿')
    return path, header, body, raw, fixed


def show(gate, args):
    try:
        draft = locate(gate, args.稿) if args.稿 else None
        day = args.天
        if draft:
            chosen = int(draft[1]['天'])
            if day is not None and day != chosen:
                raise ValueError('指定天与稿头不符')
            day = chosen
        if day is not None and day < 1:
            raise ValueError('天数须为正数')
        state = (gate.load_session(day) if day else gate.current_session()) or {}
        day = day or state.get('天') or gate.system_task().get('contentDay')
        stage = args.环节 or ('备课' if draft else '接手')
        releases = state.get('放行') or []
        result = {'教师专用': True, '当前': {'天': day, '持权端': gate.load_json(gate.ROOT / '授课权.json', {}).get('holder'),
                    '位置': state.get('位置'), '阶段': state.get('阶段'), '最近放行流水': releases[-1]['序号'] if releases else None},
                  '当前指令': stage_card(stage), '课堂边界': TRIGGER, '派工策略': DISPATCH,
                  '全程验收': [stage_card(s) for s in STAGES]}
        if draft:
            path, header, body, raw, fixed = draft
            actor = result['当前']['持权端']
            context = gate.build_ctx(state or {'天': day}, dict(header, _body=body), package=fixed, actor=actor)
            context['_body'] = body
            items = [q['编号'] for q in gate.review_items(header['类型'], gate.sections(body), context)]
            result['本稿'] = {'路径': str(path.relative_to(gate.ROOT)), '草稿哈希': gate.sha256(raw.encode()),
                            '事件': header.get('事件'), '段': header.get('段'), '类型': header['类型'],
                            '原件': source_refs(gate, header), '适用审查项': items,
                            '需要冷读': gate.COLD_READ_REQUIREMENT in items,
                            '独审需求': (2 if fixed else 1) if gate.needs_review(header['类型'], state, package=fixed) else 0,
                            '资格核验': '按本次正式包收件，并以正常取稿或核发入口的退出结果为准。'}
            scope = draft_scope(gate, path, header, fixed)
            result['本稿']['范围'] = scope
            if stage in ('备课', '冷读', '独审', '取稿'):
                result['当前指令']['课堂投放'] = delivery_scope(gate, path, header, body, state, fixed)
            if stage == '冷读':
                goal, actions = cold_instructions(scope)
                result['当前指令']['本稿范围'] = scope
                result['当前指令']['目标'] = goal
                result['当前指令']['执行动作'] = ' '.join(actions)
            if result['本稿']['独审需求'] and actor:
                errors = gate.check_reviews(path, raw, header, body, gate.sections(body), header['类型'], context, True)
                result['回执核验'] = {'范围': '当前持权端和规则下的独审回执', '结论': '未通过' if errors else '通过',
                                  '原判': [message for _, message in errors],
                                  '下一步': '逐条核退因，补齐有效独审后再试。' if errors else '按实际停点走正常只验。'}
            elif result['本稿']['独审需求']:
                result['回执核验'] = {'结论': '待核', '下一步': '先确认实际持权端，再判该端的回执。'}
        result['当前指令']['本次对象'] = result['本稿']['路径'] if draft else result['当前']
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            for key, value in result.items():
                if key == '全程验收':
                    print('全程验收')
                    for row in value:
                        print(f"  {row['环节']}（{row['责任人']}） {row['执行动作']} {row['通过条件']} {row['退回处理']}")
                elif key != '教师专用':
                    print(key, json.dumps(value, ensure_ascii=False) if isinstance(value, dict) else value)
    except (KeyError, ValueError, OSError) as error:
        raise SystemExit(f'主控指令无法定位：{error}') from error


def notify(gate, args):
    stage = COMMAND_STAGES.get(args.cmd)
    if not stage:
        return
    role, action, accept, retry = STAGES[stage]
    detail = []
    if getattr(args, '天', None):
        detail += ['--天', str(args.天)]
    files = getattr(args, '草稿', None) or ([args.文件] if args.cmd == '取' and args.文件 else [])
    if files and args.cmd != '取':
        detail += ['--稿', str(files[0])]
    elif files:
        state = gate.current_session() or {}
        if state.get('天'):
            directory = gate.PREP_DIR / f"第{int(state['天']):02d}天"
            requested = Path(files[0])
            candidate = next((p for p in gate.package_files(directory)
                              if requested == Path(p.name) or (directory / requested).resolve() == p), None)
            if candidate:
                detail += ['--稿', gate.relpath(candidate)]
    if args.cmd == '试':
        action = '按本次草稿模拟实际停点、独审、图文和触发条件，保留原始判定。'
        accept = '全部适用检查通过且课堂流水未变；失败按原判返修后复验。'
    elif args.cmd in ('开课', '核'):
        action = TRIGGER + ' ' + action
    command = shlex.join(['python3', '-B', '发送闸门.py', '主控指令', '--环节', stage, *detail])
    state = gate.current_session() or {}
    position = state.get('位置') or {}
    day = getattr(args, '天', None) or state.get('天')
    subject = '、'.join(str(f) for f in files) if files else ' '.join(
        str(value) for value in (position.get('事件'), ('第%s段' % position['段']) if position.get('段') else '',
                                 state.get('阶段')) if value)
    if getattr(args, '天', None) and str(args.天) != str(state.get('天')):
        subject = '所选课次'
    scope = stage_card(stage)
    print(f"【教师侧·{args.cmd}·{role}】对象：第{day or '待核'}天 {subject or '本次操作'}。"
          f"目标：{scope['目标']}。核对：{scope['可见输入']}。动作：{action} 边界：{scope['权限边界']} "
          f"交付：{scope['交付物']}。验收：{accept} 失败：{retry} 详见 {command}", file=sys.stderr)
