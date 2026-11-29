"""只同步并核对现行说明中的事实；不生成课稿、题面、答案或事件。"""
from pathlib import Path
import argparse, copy, hashlib, importlib.util, json, re

ROOT = Path(__file__).resolve().parents[2]
CONFIG = '方案/系统维护/当前叙述绑定.json'
FIRST_DAY_MD = '方案/课堂执行/课前证据复用与正式首日接续.md'
FIRST_DAY_JSON = '方案/课堂执行/课前证据复用与正式首日接续.json'


def first_day_facts(root):
    """首日预算及试课停点直接取真实源；不以已验哈希代替事实相符。"""
    state = read(root / '学习记录/系统状态.json')
    events = read(root / '方案/覆盖与容量/逐日执行事件.json')['events']
    first = sorted((e for e in events if e['day'] == 1), key=lambda e: e['order'])
    if not first or len({e['id'] for e in first}) != len(first):
        raise ValueError('正式首日事件为空或重复')
    sessions = state['sessionEvidence']
    interactions = state['teachingInteractionEvents']
    cids = [e['id'] for e in sessions]
    eids = [e['id'] for e in interactions]
    for ids, prefix, width in [(cids, 'C', 2), (eids, 'E', 3)]:
        if not ids or ids != [f'{prefix}{n:0{width}d}' for n in range(1, len(ids) + 1)]:
            raise ValueError('试课原证据编号缺失、重复或乱序：' + prefix)
    for entry in sessions:
        if not (entry.get('task') and entry.get('support') and entry.get('result')
                and (entry.get('studentQuote') or entry.get('studentAnswerTranscription'))):
            raise ValueError('试课C证据缺原答、帮助或判断：' + entry['id'])
    event_record = '学习记录/学习事件记录.md'
    recorded = re.findall(r'^## (E\d{3})[｜|]', local(root, event_record).read_text(encoding='utf-8-sig'), re.M)
    if eids != recorded:
        raise ValueError('状态E证据与实际学习事件全文不完整或不同序')
    for entry in interactions:
        if entry.get('path') != event_record or not entry.get('identity'):
            raise ValueError('试课E证据来源或历史身份缺失：' + entry['id'])
    trial_eids = [entry['id'] for entry in interactions
                  if '课前' in entry['identity'] or '试课' in entry['identity']]
    if not trial_eids:
        raise ValueError('原课前试课证据身份缺失')
    task = state['currentTask']
    started = state['formalTeachingStarted'] is True
    if not started and task['lastEvidence'] != trial_eids[-1]:
        raise ValueError('当前试课停点不是最新实际学习事件')
    if not task.get('currentTopic') or not task.get('nextAction'):
        raise ValueError('当前试课主题或具体下一动作缺失')
    c_range, e_range = f'{cids[0]}—{cids[-1]}', f'{trial_eids[0]}—{trial_eids[-1]}'
    day = state['dailyRecords']['enteredNaturalDay'] or 0
    dates = [state.get('formalTeachingStartDate'), state.get('formalTeachingEndDate')]
    status = f"正式{'已开课' if started else '未开课'}，当前待续第{task.get('contentDay', day)}天；课次由用户明确开课口令指定，不按自然日期追赶。原登记日期{'为空' if not any(dates) else '、'.join(str(x or '空') for x in dates)}仅作历史记录。"
    stop = f"历史试课停点：{trial_eids[-1]}；当前任务证据：{task['lastEvidence']}；试课暂停：{'是' if state.get('trialPaused') else '否'}；当前主题：{task['currentTopic']}。下一动作：{task['nextAction']}"
    evidence = f'{c_range}及{e_range}保留原答、帮助和接触史；试课不抵扣正式内容或分钟，不推定独立、保持或迁移。'
    minutes = sum(e['minutes'] for e in first)
    budget = f'首日完整准备基准为{minutes}分钟，由当前逐日执行事件中day=1的全部事件求和；3/4/5小时截止按当前事件账本，不以短窗口截取合计代替全日基准，不预填试课节省。保留原30个教学课次及总预算；日期不自动推进课次，超时保留具体任务及真实返回占用。'
    return {'minutes': minutes, 'eventIds': [e['id'] for e in first], 'sessionEvidenceIds': cids,
            'interactionEvidenceIds': trial_eids, 'lastEvidence': task['lastEvidence'],
            'lastTrialEvidence': trial_eids[-1],
            'formalTeachingStarted': started, 'formalNaturalDay': day,
            'formalTeachingStartDate': dates[0], 'formalTeachingEndDate': dates[1],
            'trialPaused': state.get('trialPaused') is True, 'currentTopic': task['currentTopic'],
            'nextAction': task['nextAction'], 'status': status, 'stop': stop,
            'evidence': evidence, 'budget': budget, 'evidenceRange': f'{c_range}/{e_range}'}


def first_day_json_view(root, current):
    """兼容原正式执行字段；只同步当前事实，不删除旧动作与帮助身份。"""
    facts = first_day_facts(root)
    result = copy.deepcopy(current)
    result['formalStartGate'] = '用户于2026-11-10明确正式开课；日期保留历史身份，当前课次按用户明确口令与真实停点接续，不按自然日追赶，准备接受不改变学习事实。'
    result['basis'] = facts['evidence']
    result['baseline']['day'] = 1
    result['baseline']['minutes'] = facts['minutes']
    result['baseline'].update(subtractWholeEvents=False, noAssumedSavedMinutes=True,
                              trialCreditMinutes=0, trialAllowsSkipping=False)
    result['baseline']['minutesSource'] = '方案/覆盖与容量/逐日执行事件.json：day=1全部事件'
    result['baseline']['eventIds'] = facts['eventIds']
    result['evidenceSources'] = {'sessions': '学习记录/系统状态.json#sessionEvidence',
                                 'interactions': '学习记录/系统状态.json#teachingInteractionEvents',
                                 'originalEvents': '学习记录/学习事件记录.md'}
    result['sourceEvidenceIds'] = {'sessionEvidence': facts['sessionEvidenceIds'],
                                    'teachingInteractionEvents': facts['interactionEvidenceIds']}
    result['currentLearningState'] = {key: facts[key] for key in
        ['formalTeachingStarted', 'formalNaturalDay', 'formalTeachingStartDate', 'formalTeachingEndDate',
         'trialPaused', 'lastTrialEvidence', 'lastEvidence', 'currentTopic', 'nextAction']}
    result['execution'][1] = facts['evidence']
    result['execution'][3] = facts['budget']
    result['resumeTrial'] = facts['stop']
    known = set(facts['sessionEvidenceIds'] + facts['interactionEvidenceIds'])
    for entry in result['reuse']:
        if not entry.get('evidence') or not set(entry['evidence']).issubset(known):
            raise ValueError('首日历史动作映射引用不存在的证据')
    return result


def check_first_day(root):
    errors = []
    try:
        facts = first_day_facts(root)
        actual = read(local(root, FIRST_DAY_JSON))
        if actual != first_day_json_view(root, actual):
            errors.append('正式首日JSON预算/停点/完整证据不同于真实来源')
        config = read(root / CONFIG)
        blocks = config['documents'].get(FIRST_DAY_MD, [])
        required = {'formal-firstday-status', 'formal-firstday-evidence', 'formal-firstday-budget', 'formal-firstday-stop'}
        if {b['name'] for b in blocks} != required:
            errors.append('正式首日MD事实绑定不完整')
        text = local(root, FIRST_DAY_MD).read_text(encoding='utf-8-sig')
        for block in blocks:
            key = block['name'].removeprefix('formal-firstday-')
            if key not in ('status', 'evidence', 'budget', 'stop') or block['template'] != '{{firstday:' + key + '}}':
                errors.append('正式首日绑定不得用固定旧值代替真实来源：' + block['name'])
                continue
            pattern = rf'<!-- FACT:{re.escape(block["name"])} -->\n(.*?)\n<!-- /FACT:{re.escape(block["name"])} -->'
            found = re.findall(pattern, text, re.S)
            if len(found) != 1 or found[0] != facts[key]:
                errors.append('正式首日MD事实不同于真实来源：' + block['name'])
        minutes = re.findall(r'首日完整准备基准(?:仍)?(?:为|是)(\d+)分钟', text)
        if minutes != [str(facts['minutes'])]:
            errors.append('正式首日MD存在遗漏、重复或冲突的完整分钟声明')
        if any(eid != facts['lastTrialEvidence'] for eid in re.findall(r'试课暂停于(E\d{3})', text)):
            errors.append('正式首日MD有冲突的旧试课停点')
    except (ValueError, KeyError, OSError, TypeError, IndexError) as exc:
        errors.append('正式首日来源或镜像不可用：' + str(exc))
    return {'passed': not errors, 'errors': errors}


def first_day_preparation_hash(root, rel):
    """真实学习镜像正常推进不使准备失效；非当前实值及静态改动仍锁字节。"""
    path = local(root, rel)
    try:
        facts = first_day_facts(root)
        if rel == FIRST_DAY_MD:
            text = path.read_text(encoding='utf-8-sig')
            for key in ('status', 'evidence', 'stop'):
                name = 'formal-firstday-' + key
                original = f'<!-- FACT:{name} -->\n{facts[key]}\n<!-- /FACT:{name} -->'
                # 仅完整匹配现行实值才投影；伪造政策或旧停点不会被豁免。
                if text.count(original) == 1:
                    text = text.replace(original, f'<!-- FACT:{name} -->\n{{{{firstday:{key}}}}}\n<!-- /FACT:{name} -->')
            return hashlib.sha256(text.encode('utf-8')).hexdigest()
        if rel == FIRST_DAY_JSON:
            actual = read(path)
            expected = first_day_json_view(root, actual)
            projection = copy.deepcopy(actual)
            for key in ('basis', 'sourceEvidenceIds', 'currentLearningState', 'resumeTrial'):
                if key in actual and actual[key] == expected[key]:
                    # 保留字段形状；只用标记替换已经逐值核过的学习镜像。
                    value = actual[key]
                    projection[key] = ({k: '{{live:' + key + '.' + k + '}}' for k in value}
                                       if isinstance(value, dict) else '{{live:' + key + '}}')
            if actual['execution'][1] == expected['execution'][1]:
                projection['execution'][1] = '{{firstday:evidence}}'
            return hashlib.sha256(json.dumps(projection, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()
    except (ValueError, KeyError, OSError, TypeError, IndexError):
        pass  # 异常或失配从不整文件免检；实值核验另行拒绝。
    return sha(path)

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def local(root, rel):
    path = (root / rel).resolve()
    if root != path and root not in path.parents:
        raise ValueError('说明引用越出当前系统：' + rel)
    return path

def actual_versions(root):
    result = {}
    for key, rel, pattern in [
        ('rules', '方案/教学规则.md', r'^版本：([\d.]+)'),
        ('plan', '方案/30天带学规划.md', r'^版本：([\d.]+)'),
        ('daily', '方案/每日教学安排.md', r'^版本([\d.]+)')]:
        match = re.search(pattern, (root / rel).read_text(encoding='utf-8-sig'), re.M)
        if not match:
            raise ValueError('主文件没有唯一版本：' + rel)
        result[key] = match[1].rstrip('.')
    result['unchangedBaselineEvents'] = read(root / '方案/覆盖与容量/逐日执行事件.json')['version']
    result['adaptiveExecution'] = read(root / '资料/教学备课母本/N1训练与补救/S2容量资源.json').get('executionVersion', 'S2')
    return result

def context(root):
    events = read(root / '方案/覆盖与容量/逐日执行事件.json')['events']
    items = read(root / '资料/教学备课母本/概念与方法/考纲子项对应.json')['items']
    event_map = {e['id']: e for e in events}
    assert len(event_map) == len(events)
    for item in items:
        event = event_map[item['firstTeachingEvent']]
        assert event['day'] == item['firstTeachingDay']
        assert event['day'] in item['plannedDays']
    return event_map, items

def render(template, root, config, ctx=None):
    events, items = ctx or context(root)
    def replace(match):
        field, key = match[1], match[2]
        if field in ('day', 'order', 'minutes'):
            return str(events[key][field])
        if field == 'version':
            return actual_versions(root)[key]
        if field == 'firstday' and key in ('status', 'evidence', 'budget', 'stop'):
            return first_day_facts(root)[key]
        if field == 'intro' and key == 'firstfive':
            rows = []
            for day in range(1, 6):
                selected = sorted((e for e in events.values() if e['day'] == day), key=lambda e: e['order'])
                rows += [f'## 第{day}天', '',
                         f"基准安排合计{sum(e['minutes'] for e in selected)}分钟；完整顺序、原问和补救见[当日教师稿](../逐日实施稿/第{day:02d}天.md)。以下只列概念入口，分钟已计在基准内。", '',
                         '| 实际序号 | 概念任务 | 分钟 |', '|---|---|---|']
                for e in selected:
                    if e['kind'] == 'concept':
                        rows.append(f"| {e['order']} | `{e['id']}` {e['label']} | {e['minutes']} |")
                rows.append('')
            return '\n'.join(rows).rstrip()
        if field == 'syllabus' and key == 'all':
            rows = ['| 要求ID | 要求摘要 | 本版关联课次 |', '|---|---|---|']
            for rid, title in config['syllabusTitles'].items():
                days = sorted({day for x in items if x['requirementId'] == rid for day in x['plannedDays']})
                assert days, rid
                rows.append(f"| {rid} | {title} | {'、'.join(map(str, days))} |")
            return '\n'.join(rows)
        raise ValueError('未知事实占位：' + match[0])
    return re.sub(r'\{\{([a-z]+):([^{}]+)\}\}', replace, template)

def document_views(root):
    config = read(root / CONFIG)
    ctx = context(root)
    result = {}
    for rel, blocks in config['documents'].items():
        text = local(root, rel).read_text(encoding='utf-8-sig')
        for block in blocks:
            name = block['name']
            pattern = rf'<!-- FACT:{re.escape(name)} -->.*?<!-- /FACT:{re.escape(name)} -->'
            if len(re.findall(pattern, text, re.S)) != 1:
                raise ValueError('事实段缺失或重复：' + rel + ':' + name)
            replacement = f"<!-- FACT:{name} -->\n{render(block['template'], root, config, ctx)}\n<!-- /FACT:{name} -->"
            text = re.sub(pattern, lambda _: replacement, text, flags=re.S)
        result[rel] = text
    return result

def reissue_outcome(task, session):
    """原登记供历史重放。是否已履行取同一天、段、原号及截点之后的教学放行。"""
    request = task.get('pendingClassroomReissue') or {}
    cutoff = request.get('afterRelease')
    if type(cutoff) is not int or session.get('天') != request.get('day'):
        return None
    for entry in session.get('归档放行', []) + session.get('放行', []):
        if (entry.get('序号', 0) > cutoff and entry.get('类型') == '重讲'
                and entry.get('课堂条号', entry.get('序号')) == request.get('number')
                and entry.get('事件') == request.get('event')
                and str(entry.get('段')) == str(request.get('segment'))):
            return {'release': entry['序号'], 'status': '已按原号重发。原登记保留供放行回放。'}
    return None


def state_view(root, state):
    s = copy.deepcopy(state)
    active = s['activeMaintenance']
    versions = actual_versions(root)
    active['versions'] = versions
    s['rules']['version'] = versions['rules']
    s['rules']['sha256'] = sha(root / s['rules']['path'])
    s['planLocation']['version'] = versions['plan']
    prep = s['preparation']
    ledger = read(root / '方案/覆盖与容量/逐日执行事件.json')
    capacity = read(root / '方案/覆盖与容量/容量计算.json')
    prep['capacityEstimateMinutes'] = sum(e['minutes'] for e in ledger['events'])
    prep['maximumWindowMinutes'] = capacity['maximumThirtyDayMinutes']
    task = s['currentTask']
    day = task.get('contentDay')
    schedule = next((row for row in capacity['daily'] if str(row['day']) == str(day)), None)
    if schedule:
        cutoff = next(b for b in schedule['budgets'] if b['window'] == 240)
        task['standardSequence'] = (
            f"第{day}课次计划：{schedule['title']}。全日预计{schedule['plannedWindowMinutes']}分钟，"
            f"4小时窗计划排入{cutoff['scheduledMinutes']}分钟。具体顺序取逐日执行事件的day/order；"
            "实际续课从最后放行和学生作答接续。")
    elif day:
        task['standardSequence'] = f"第{day}课次的安排读对应日程；从最后真实停点接续。"
    else:
        task['standardSequence'] = "尚未指定正式课次；从最后真实停点核对。"
    request = task.get('pendingClassroomReissue') or {}
    request_day = request.get('day')
    if type(request_day) is int:
        release_file = root.parent / '发送闸门/会话' / f'第{request_day:02d}天.json'
        if release_file.is_file():
            outcome = reissue_outcome(task, read(release_file))
            if outcome:
                task['classroomReissueOutcome'] = outcome
            else:
                task.pop('classroomReissueOutcome', None)
    else:
        task.pop('classroomReissueOutcome', None)
    prep['summary'] = prep['currentAudit'] = active['executionEntry']
    if active.get('finalAcceptanceReceipt'):
        prep['finalAcceptanceReceipt'] = active['finalAcceptanceReceipt']
        prep['acceptanceMode'] = active.get('acceptanceMode')
        prep['restorationRequired'] = active.get('restorationRequired')
        prep.pop('finalRestoreReceipt', None)
    else:
        prep['finalRestoreReceipt'] = active['finalRestoreReceipt']
    prep['status'] = active['status']
    prep['currentReview'] = active['scope']
    prep['auditCompleteWithinScope'] = active.get('overallAccepted') is True
    prep['executionVersion'] = versions['unchangedBaselineEvents']
    prep['currentMetadataSource'] = 'activeMaintenance；本区镜像由当前叙述核验同步，不独立维护。'
    prep['finalDeliveryCondition'] = active['acceptanceCondition']
    if active.get('verificationReceipt'):
        prep['substantiveVerification'] = active['verificationReceipt']
        prep['currentVerificationCounts'] = {'receipt': active['verificationReceipt'], 'notLearningEvidence': True}
    if active.get('overallAccepted') is True:
        s['lastCompletedMaintenance'] = copy.deepcopy(active)
    return s

def dependency_map(root):
    config = read(root / CONFIG)
    paths = set(config['documents']) | set(config['currentEntryFiles']) | set(config['reviewedNarrativeFiles'])
    for rel in config.get('scanRoots', []):
        for p in local(root, rel).rglob('*'):
            if p.is_file() and p.suffix.lower() in ('.md', '.txt'):
                paths.add(p.relative_to(root).as_posix())
    paths.update(config.get('sourceFiles', []))
    paths.add(FIRST_DAY_JSON)
    paths.update([CONFIG, '方案/系统维护/当前叙述核验.py', '方案/系统维护/当前预算视图.py',
                  '方案/覆盖与容量/逐日执行事件.json', '方案/覆盖与容量/容量计算.json',
                  '资料/教学备课母本/概念与方法/考纲子项对应.json',
                  '方案/教学规则.md', '方案/每日教学安排.md'])
    # 学习档案的真实作答可正常追加；其中当前维护入口仍由事实段逐次核对。
    paths.difference_update(config.get('mutableRecordFiles', []))
    return {rel: (first_day_preparation_hash(root, rel) if rel in (FIRST_DAY_MD, FIRST_DAY_JSON)
                  else sha(local(root, rel))) for rel in sorted(paths)}

def input_digest(root):
    s = read(root / '学习记录/系统状态.json')
    a = s['activeMaintenance']
    relevant = {k: a.get(k) for k in ('batch', 'versions', 'executionEntry', 'verificationReceipt',
                                     'finalRestoreReceipt', 'finalAcceptanceReceipt', 'acceptanceMode', 'restorationRequired')}
    payload = {'files': dependency_map(root), 'currentMetadata': relevant}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()

def budget_narrative_facts(root):
    """事件是分钟权威；容量缓存及S2资源须逐值与事件相符，不能互证旧数。"""
    ledger = read(root / '方案/覆盖与容量/逐日执行事件.json')
    capacity = read(root / '方案/覆盖与容量/容量计算.json')
    resources = read(root / '资料/教学备课母本/N1训练与补救/S2容量资源.json')
    events = ledger['events']
    by_id = {e['id']: e for e in events}
    if len(by_id) != len(events):
        raise ValueError('预算事件身份重复')
    days = {d['day']: d for d in capacity['daily']}
    if len(days) != len(capacity['daily']) or set(days) != {e['day'] for e in events}:
        raise ValueError('预算日集合与事件不同')
    for e in events:
        if not isinstance(e['minutes'], (int, float)) or isinstance(e['minutes'], bool) or e['minutes'] < 0:
            raise ValueError('事件分钟非法：' + e['id'])
    total = sum(e['minutes'] for e in events)
    shared_events = [e for e in events if e['kind'] == 'review_spare']
    shared = sum(e['minutes'] for e in shared_events)
    task = total - shared  # 开收口、缓冲、必要补救及恢复全部保留。
    maximum = sum(d['maximumWindowMinutes'] for d in days.values())
    paper_days = {e['day'] for e in events if e['kind'] == 'paper'}
    review_days = {e['day'] for e in events if e['kind'] in ('error_analysis', 'paper_rebuild')}
    if (paper_days != {int(d) for d in capacity['mockDays']} or paper_days & review_days
            or review_days != {int(d) for d in capacity['reviewDays']}):
        raise ValueError('纸卷/复盘日身份与事件冲突')
    summary = {'plannedWindowMinutes': total, 'fullDemandEstimateMinutes': total,
               'unallocatedReviewReserveMinutes': shared, 'tasksAndProtectedReservesMinutes': task,
               'maximumWindowMinutes': maximum, 'unbookedMaximumWindowMinutes': maximum - total}
    errors = []
    def equal(actual, expected, label):
        if actual != expected:
            errors.append(f'预算权威量不符：{label}；实际{actual}，事件应为{expected}')
    for key, expected in summary.items():
        equal(capacity['capacitySummary'].get(key), expected, '容量摘要.' + key)
        equal(ledger['capacitySummary'].get(key), expected, '事件摘要.' + key)
    for key, value in [('totalThirtyDayWindowEstimate', total), ('maximumThirtyDayMinutes', maximum),
                       ('unallocatedReviewReserveMinutes', shared), ('totalTaskAndProtectedReserveMinutes', task)]:
        equal(capacity.get(key), value, '容量.' + key)
    for day, row in days.items():
        equal(row['plannedWindowMinutes'], sum(e['minutes'] for e in events if e['day'] == day), f'D{day}全日')
    resource_map = {r['resourceId']: r for r in resources['resources']}
    if len(resource_map) != len(resources['resources']):
        errors.append('预算共享资源身份重复')
    for e in shared_events:
        resource = resource_map.get(e['id'], {})
        equal((resource.get('day'), resource.get('maximumMinutes')), (e['day'], e['minutes']), 'S2共享.' + e['id'])
    for key, value in [('baselineMinutes', total), ('maximumMinutes', maximum),
                       ('headroomMinutes', maximum-total), ('reviewSpareMinutes', shared)]:
        equal(resources['summary'].get(key), value, 'S2摘要.' + key)
    uniform = []
    for row in capacity['uniformWindowLowerBounds']:
        window = row['ordinaryAndReviewMinutes']
        limit = sum(row['mockMinutes'] if d in paper_days else window for d in days)
        deficit = max(0, task-limit)
        equal(row.get('maximumTotalMinutes'), limit, f'短窗{window}.总量')
        equal(row.get('assignedTaskAndSupportShortfall'), deficit, f'短窗{window}.缺口')
        uniform.append({'window': window, 'maximum': limit, 'deficit': deficit})
    for row in capacity['globalRouteUpperBounds']:
        limit = sum(60*(row['mockHours'] if d in paper_days else
                         row['reviewHours'] if d in review_days else row['ordinaryHours']) for d in days)
        equal(row.get('maximumMinutes'), limit, '分日短窗.总量')
        equal(row.get('baselineShortfallMinutes'), max(0, task-limit), '分日短窗.任务缺口')
        equal(row.get('fullDemandShortfallMinutes'), max(0, total-limit), '分日短窗.全量缺口')
    # 另算纸卷仅4h的情景时，扣除同一新增共享池之前的恢复，而非硬编码30。
    activations = {e.get('activation') for e in shared_events if e.get('sourcePaperEventId')}
    recovery = sum(e['minutes'] for e in events if e['kind'] == 'buffer'
                   and e.get('activation') and e['activation'] in activations)
    # 可陈述的总窗从实际日分类和窗口条件重算，禁止用正文的错总窗自算出“正确缺口”。
    route_totals = sorted({sum(60*(mock if d in paper_days else review if d in review_days else ordinary)
                                   for d in days)
                           for ordinary in (3, 4, 5) for review in (3, 4, 5) for mock in (4, 5)})
    return {'total': total, 'shared': shared, 'task': task, 'maximum': maximum,
            'extra': maximum-total, 'paperRecovery': recovery, 'uniform': uniform,
            'dayCount': len(days), 'paperDays': sorted(paper_days), 'routeTotals': route_totals,
            'reviewDayCount': len(review_days),
            'firstDay': sum(e['minutes'] for e in events if e['day'] == min(days)),
            'conceptMinutes': {name: by_id[eid]['minutes'] for name, eid in
                               [('矩阵', 'D01-concept-03'), ('基本函数', 'D02-concept-01'), ('导数', 'D02-concept-02')]},
            'errors': errors}


def active_budget_lines(text):
    """只排除明确界定的历史引文/代码；同段出现“当前”不因含历史二字豁免。"""
    history = False
    history_heading = None
    fence = False
    for number, line in enumerate(text.splitlines(), 1):
        heading = re.match(r'^(#{1,6})\s+(.+)', line)
        if heading:
            level, title = len(heading[1]), heading[2]
            if history_heading and level <= history_heading:
                history_heading = None
            if re.search(r'(?:\d{4}-\d{2}-\d{2}.*历史|历史(?:实质优化|修订|原文|版本|准备).*记录)', title):
                history_heading = level
        if '<!-- HISTORY:begin -->' in line:
            history = True
            continue
        if '<!-- HISTORY:end -->' in line:
            history = False
            continue
        if line.lstrip().startswith('```'):
            fence = not fence
            continue
        if history or history_heading or fence or re.match(r'^\s*>\s*(?:历史原文|旧版原文|历史记录)[：:]', line):
            continue
        yield number, line
    if history or fence:
        raise ValueError('历史或代码区域未闭合，不能跳过后续当前正文')


def budget_claim_errors(text, facts, rel='<正文>'):
    """逐项核现行预算语义；不以出现某个正确数、总表正确或哈希通过代替正文。"""
    errors, checked = [], 0
    number = r'(\d+(?:[./]\d+)*)'
    support = r'(?:任务(?:及|和|与)?(?:必须|必要)?支持|已配任务和必要支持)'
    support_patterns = [support + r'(?:需求)?(?:合计|共|为|是|[:：])?\s*' + number,
                        number + r'(?:分钟)?(?:为|是)' + support]
    for lineno, line in active_budget_lines(text):
        # 句号隔开的明确另一情景独立计算，不能污染前面的现行量。
        for sentence in re.split(r'[。！]', line):
            alternate = bool(re.search(r'(?:不含|不启用).{0,30}(?:恢复|新增)', sentence)
                             and re.search(r'(?:纸卷|短窗|任务支持)', sentence))
            task = facts['task'] - (facts['paperRecovery'] if alternate else 0)
            def verify(actual, expected, label):
                nonlocal checked
                checked += 1
                if actual != expected:
                    errors.append(f'当前预算正文不符：{rel}:{lineno} {label}={actual}，事件应为{expected}')
            support_count = 0
            for match in re.finditer(r'(?:现行|全程)基线\s*(\d+)小时(\d+)分', sentence):
                verify(int(match[1])*60+int(match[2]), facts['total'], '现行总基线')
            for match in re.finditer(r'(?:现行|全程)基线\s*(\d+)分钟', sentence):
                verify(int(match[1]), facts['total'], '现行总基线')
            if '299−25＋20＝294' in sentence and not re.search(r'不再|撤销|旧分支', sentence):
                errors.append(f'当前预算正文沿用已撤D24置换分支：{rel}:{lineno}')
            for pattern in support_patterns:
                for match in re.finditer(pattern, sentence):
                    support_count += 1
                    verify(float(match[1]), task, '任务及必要支持')
            if not support_count and re.search(support + r'(?:需求)?(?:合计|共|为|是|[:：])', sentence):
                errors.append(f'当前预算正文缺少任务支持数值：{rel}:{lineno}')
            for pattern, expected, label in [
                (r'首日完整(?:基础线|准备基准)(?:仍)?(?:为|是)?(\d+)分钟', facts['firstDay'], '首日完整基础线'),
                (r'(?:原|当前)?\d+事件[/／](\d+)分钟(?:保留|基线)?', facts['total'], '事件总分钟'),
                (r'(\d+)分钟复盘待分配余量', facts['shared'], '共享余量'),
                (r'另(\d+)(?:分钟)?为共享余量', facts['shared'], '共享余量'),
                (r'另(\d+)分钟散在各日窗口外', facts['extra'], '窗外余量'),
                (r'最大窗外(\d+)', facts['extra'], '窗外余量')]:
                for match in re.finditer(pattern, sentence):
                    verify(int(match[1]), expected, label)
            if re.search(r'当前|现行|沿用|首日|基线', sentence):
                for name, expected in facts['conceptMinutes'].items():
                    for match in re.finditer(re.escape(name) + r'(?:完整|概念|教学)?(?:为|是|用|共)?(\d+)分钟', sentence):
                        verify(int(match[1]), expected, name+'概念分钟')
            # 本句各总窗与各缺口保持同序，兼容“5760…7380…分别少a/b”及分号复述。
            total_pattern = r'总(?:上限|窗|量)?(?:对应|为|是)?\s*(\d+(?:/\d+)*)'
            totals = [int(v) for m in re.finditer(total_pattern, sentence)
                      for v in m[1].split('/')]
            gaps = [int(v) for m in re.finditer(r'(?:至少(?:分别)?(?:差|少)|最低缺口(?:分别)?|缺口(?:为|是))\s*(\d+(?:/\d+)*)', sentence)
                    for v in m[1].split('/')]
            if gaps or re.search(r'(?:普通|其余).{0,16}(?:小时|h)', sentence):
                for limit in totals:
                    checked += 1
                    if limit not in facts['routeTotals']:
                        errors.append(f'当前预算正文总窗无事件依据：{rel}:{lineno} 总窗{limit}')
                previous_end = 0
                for match in re.finditer(total_pattern, sentence):
                    clause = sentence[previous_end:match.start()]
                    previous_end = match.end()
                    hours = re.findall(r'(?:普通(?:日|及复盘|/复盘)?|其余)(?:均)?([345](?:/[345])?)(?:小时|h)', clause)
                    if not hours:
                        continue
                    ordinary = [int(h) for h in hours[-1].split('/')]
                    claimed = [int(v) for v in match[1].split('/')]
                    mock = re.findall(r'纸卷(?:日|保|只留)?([345])(?:小时|h)', sentence[:match.start()])
                    review = re.findall(r'复盘(?:日|也给|给)([345])(?:小时|h)', clause)
                    if len(ordinary) != len(claimed):
                        errors.append(f'当前预算正文窗口与总量不齐全：{rel}:{lineno}')
                        continue
                    for hour, limit in zip(ordinary, claimed):
                        paper_hour = int(mock[-1]) if mock else 5
                        review_hour = int(review[-1]) if review else hour
                        expected = 60*(len(facts['paperDays'])*paper_hour + facts['reviewDayCount']*review_hour
                                       + (facts['dayCount']-len(facts['paperDays'])-facts['reviewDayCount'])*hour)
                        verify(limit, expected, f'普通{hour}h/复盘{review_hour}h/纸卷{paper_hour}h总窗')
            if gaps:
                if len(totals) == len(gaps):
                    for limit, actual in zip(totals, gaps):
                        verify(actual, max(0, task-limit), f'总窗{limit}最低缺口')
                else:
                    errors.append(f'当前预算正文口径不完整：{rel}:{lineno} 总窗与最低缺口须同序齐全')
            elif re.search(r'(?:至少(?:分别)?(?:差|少)|最低缺口|缺口(?:为|是))', sentence) and totals:
                errors.append(f'当前预算正文缺少缺口数值：{rel}:{lineno}')
    return {'errors': errors, 'checkedClaims': checked}


def route_capacity_claim_errors(value, events, label):
    """Check projected pool maxima against the current stable event identity."""
    errors, checked = [], 0
    def visit(node, path):
        nonlocal checked
        if isinstance(node, dict):
            for event_key, minutes_key in (
                ('eventId', 'availableBeforeOtherAllocationMinutes'),
                ('unallocatedEventId', 'unallocatedMaximumMinutes'),
            ):
                if minutes_key in node:
                    checked += 1
                    event = events.get(node.get(event_key))
                    if event is None or node[minutes_key] != event['minutes']:
                        errors.append('当前路由容量投影与事件不符：' + path + ':' + minutes_key)
            for key, child in node.items():
                visit(child, path + '/' + str(key))
        elif isinstance(node, list):
            for i, child in enumerate(node):
                visit(child, path + '/' + str(i))
    visit(value, label)
    return {'errors': errors, 'checkedClaims': checked}


def check_route_capacity_projections(root):
    events, _ = context(root)
    base = '资料/教学备课母本/N1训练与补救/'
    errors, checked = [], 0
    for name in ('训练执行索引.json', 'S2容量资源.json'):
        result = route_capacity_claim_errors(read(local(root, base + name)), events, base + name)
        errors.extend(result['errors'])
        checked += result['checkedClaims']
    for folder in ('复验核答', '保护后讲练'):
        for file in local(root, base + folder).glob('*.md'):
            for lineno, line in enumerate(file.read_text(encoding='utf-8-sig').splitlines(), 1):
                for prefix in ('当前预算路由：', '当前已定位资源：'):
                    if line.startswith(prefix):
                        label = file.relative_to(root).as_posix() + ':' + str(lineno)
                        try:
                            result = route_capacity_claim_errors(json.loads(line[len(prefix):]), events, label)
                        except ValueError:
                            errors.append('当前预算路由不是完整JSON：' + label)
                            continue
                        errors.extend(result['errors'])
                        checked += result['checkedClaims']
    return {'passed': not errors, 'errors': errors, 'checkedClaims': checked}


def check_budget_narratives(root):
    try:
        facts = budget_narrative_facts(root)
        errors = list(facts['errors'])
        schedule_spec = importlib.util.spec_from_file_location('current_schedule_prose', root / '方案/系统维护/当前日程叙述核验.py')
        schedule_module = importlib.util.module_from_spec(schedule_spec)
        schedule_spec.loader.exec_module(schedule_module)
        schedule_prose = schedule_module.check(root)
        errors.extend(schedule_prose['errors'])
        config = read(root / CONFIG)
        paths = set(config['documents']) | set(config['currentEntryFiles']) | set(config['reviewedNarrativeFiles'])
        # 只读现行正文目录，不沿sourceFiles扫历轮审计及修改前原文。
        for base in config.get('scanRoots', []):
            paths.update(p.relative_to(root).as_posix() for p in local(root, base).rglob('*.md')
                         if not any(x in {'历史', '历史规划', '整理记录', '修改前'} for x in p.relative_to(root).parts))
        checked = schedule_prose['checkedClaims']
        for rel in sorted(paths):
            if not rel.endswith(('.md', '.txt')) or rel.startswith('方案/准备验收/'):
                continue
            result = budget_claim_errors(local(root, rel).read_text(encoding='utf-8-sig'), facts, rel)
            errors.extend(result['errors'])
            checked += result['checkedClaims']
        return {'passed': not errors, 'errors': errors, 'facts': facts,
                'checkedClaims': checked, 'scope': '现行正文预算事实；不证明教学效果或学生掌握'}
    except (ValueError, KeyError, OSError, TypeError, IndexError) as exc:
        return {'passed': False, 'errors': ['当前预算权威来源不可用：' + str(exc)]}


def check(root=ROOT, ready=False):
    errors = []
    config = read(root / CONFIG)
    events, _ = context(root)
    errors.extend(check_first_day(root)['errors'])
    narrative_budget = check_budget_narratives(root)
    errors.extend(narrative_budget['errors'])
    route_capacities = check_route_capacity_projections(root)
    errors.extend(route_capacities['errors'])
    for rel, expected in document_views(root).items():
        if local(root, rel).read_text(encoding='utf-8-sig') != expected:
            errors.append('正文事实不同于当前事件：' + rel)
    state = read(root / '学习记录/系统状态.json')
    if state != state_view(root, state):
        errors.append('当前状态的版本/回执/说明镜像未同步')
    for rel in config['currentEntryFiles']:
        head = '\n'.join(local(root, rel).read_text(encoding='utf-8-sig').splitlines()[:8])
        if re.search(r'(?:规则|主规划|规划|每日)\d+\.\d+', head) and '历史修订日期' not in head:
            errors.append('次级入口重新写入版本副本：' + rel)
    inline_count = 0
    range_events = {rid: e for e in events.values() if e.get('coversOriginalRange')
                    for rid in e.get('rangeIds', [])}
    for base in config.get('scanRoots', []):
        for p in local(root, base).rglob('*.md'):
            if '历史' in p.parts:
                continue
            for line in p.read_text(encoding='utf-8-sig').splitlines():
                for match in re.finditer(r'(D\d{2}-[a-z_]+-\d+)`?\s*[（(]?第(\d+)天[、，]第(\d+)序[，,]\s*(\d+)分钟', line):
                    eid, day, order, minutes = match.groups()
                    event = events.get(eid)
                    inline_count += 1
                    if not event or tuple(map(int, (day, order, minutes))) != tuple(event[k] for k in ('day', 'order', 'minutes')):
                        errors.append('正文事件引用不符：' + p.relative_to(root).as_posix() + ':' + eid)
                # 同一现行定位也写在前置引用和计划范围中，不能只核第一种带分钟的标题。
                for match in re.finditer(r'`?(D\d{2}-[a-z_]+-\d+)`?\s*[（(]第(\d+)天·序(\d+)[）)]', line):
                    eid, day, order = match.groups();event = events.get(eid);inline_count += 1
                    if not event or (int(day), int(order)) != (event['day'], event['order']):
                        errors.append('正文前置引用不符：' + p.relative_to(root).as_posix() + ':' + eid)
                for match in re.finditer(r'第(\d+)天·序(\d+)，`(D\d{2}-[a-z_]+-\d+)`', line):
                    day, order, eid = match.groups();event = events.get(eid);inline_count += 1
                    if not event or (int(day), int(order)) != (event['day'], event['order']):
                        errors.append('正文任务或核答位置不符：' + p.relative_to(root).as_posix() + ':' + eid)
                for match in re.finditer(r'(M2-\d{4}-Q\d{2}-(?:P\d{2}|WHOLE))\s+第(\d+)天·序(\d+)（(\d+)分钟原问事件）', line):
                    rid, day, order, minutes = match.groups();event = range_events.get(rid);inline_count += 1
                    if not event or tuple(map(int, (day, order, minutes))) != tuple(event[k] for k in ('day', 'order', 'minutes')):
                        errors.append('正文原问计划范围不符：' + p.relative_to(root).as_posix() + ':' + rid)
    figure_day = None
    for binding in config.get('pairedEventNarratives', []):
        text = local(root, binding['path']).read_text(encoding='utf-8-sig')
        matches = re.findall(binding['pattern'], text)
        if len(matches) != 1:
            errors.append('并列事件叙述缺失或不唯一：' + binding['path'])
            continue
        day, order1, minutes1, order2, minutes2 = map(int, matches[0])
        first, second = (events[eid] for eid in binding['eventIds'])
        if ((day, order1, minutes1) != tuple(first[k] for k in ('day', 'order', 'minutes'))
                or (day, order2, minutes2) != tuple(second[k] for k in ('day', 'order', 'minutes'))):
            errors.append('并列事件叙述与底账不符：' + binding['path'])
    figure_count = 0
    for line in (root / '方案/课堂执行/逐日配图与展示.md').read_text(encoding='utf-8-sig').splitlines():
        heading = re.match(r'## 第(\d+)天', line)
        if heading:
            figure_day = int(heading[1])
        item = re.match(r'- `(D\d{2}-[a-z_]+-\d+)`', line)
        if item:
            figure_count += 1
            if events[item[1]]['day'] != figure_day:
                errors.append('配图入口的实际日次不符：' + item[1])
    # 日稿中的事件日次、顺序、分钟直接对底账，不由历史ID前缀推断。
    for day in range(1, 31):
        rel = f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md'
        text = (root / rel).read_text(encoding='utf-8-sig')
        headers = re.findall(r'^### (D\d{2}-[a-z_]+-\d+)：.*?（([\d.]+)分钟）', text, re.M)
        expected = sorted((e for e in events.values() if e['day'] == day), key=lambda e: e['order'])
        if [x[0] for x in headers] != [e['id'] for e in expected]:
            errors.append('日稿事件顺序不符：' + rel)
        for eid, minutes in headers:
            if events[eid]['day'] != day or float(minutes) != events[eid]['minutes']:
                errors.append('日稿日期/分钟不符：' + eid)
    spec = importlib.util.spec_from_file_location('current_budget', root / '方案/系统维护/当前预算视图.py')
    budget = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(budget)
    if not budget.check(root)['passed']:
        errors.append('预算正文或30日总览与底账不符')
    if ready:
        # 当前版本与历史材料分界；正常学习状态镜像不在不可变清单内。
        version_spec = importlib.util.spec_from_file_location('ready_current_version', root / '方案/系统维护/当前版本核验.py')
        version_module = importlib.util.module_from_spec(version_spec)
        version_spec.loader.exec_module(version_module)
        version_check = version_module.check(root)
        errors.extend(version_check['errors'])
        active = state['activeMaintenance']
        if not active.get('overallAccepted') or active.get('remainingWork') or active.get('knownOpenPreparationDefects'):
            errors.append('当前仍有待修准备项')
        direct_update = active.get('acceptanceMode') == 'direct_update_no_restore_user_requested'
        if direct_update and (active.get('restorationRequired') is not False
                or not active.get('finalAcceptanceReceipt') or 'finalRestoreReceipt' in active):
            errors.append('直接更新验收模式或唯一当前回执不一致，不能混用旧恢复回执')
        rel = active.get('finalAcceptanceReceipt') or active.get('finalRestoreReceipt')
        path = local(root, rel) if rel else None
        if path is None or not path.is_file():
            errors.append('当前最终回执缺失')
        else:
            receipt = read(path)
            if not receipt.get('passed') or receipt.get('batch') != active['batch']:
                errors.append('回执不是当前批次通过证据')
            if direct_update and (receipt.get('acceptanceMode') != active['acceptanceMode']
                    or receipt.get('restorationPerformed') is not False or receipt.get('archiveCreated') is not False):
                errors.append('本批只直接更新，回执不得冒称恢复或创建恢复包')
            if receipt.get('acceptedInputDigest') != input_digest(root):
                errors.append('正文、来源或当前入口已变更，旧验收不能复用')
            verification = local(root, active['verificationReceipt'])
            if not verification.is_file():
                errors.append('当前定向验收依据缺失')
            else:
                proof = read(verification)
                if not proof.get('passed') or proof.get('batch') != active['batch'] or receipt.get('verificationSha256') != sha(verification):
                    errors.append('当前定向验收依据不符或已改变')
    return {'passed': not errors, 'errors': errors, 'factBlocks': sum(map(len, config['documents'].values())),
            'currentEntryFiles': len(config['currentEntryFiles']), 'dailyDrafts': 30,
            'inlineEventReferences': inline_count, 'figureReferences': figure_count,
            'budgetNarratives': narrative_budget, 'routeCapacityProjections': route_capacities,
            'readyCheck': ready, 'inputDigest': input_digest(root), 'scope': '当前叙述与入口同步，不证明学生掌握'}

def sync(root=ROOT):
    # 只写绑定清单内的说明段及状态镜像，不修改任何教学事件或数学。
    for rel, text in document_views(root).items():
        p = local(root, rel)
        if p.read_text(encoding='utf-8-sig') != text:
            p.write_bytes(text.encode('utf-8'))
    first_path = local(root, FIRST_DAY_JSON)
    first_before = read(first_path)
    first_after = first_day_json_view(root, first_before)
    if first_before != first_after:
        first_path.write_bytes((json.dumps(first_after, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    p = root / '学习记录/系统状态.json'
    before = read(p)
    after = state_view(root, before)
    if before != after:
        p.write_bytes((json.dumps(after, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))

if __name__ == '__main__':
    import sys
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--sync', action='store_true')
    parser.add_argument('--ready', action='store_true')
    args = parser.parse_args()
    if args.sync:
        sync()
    result = check(ready=args.ready)
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(0 if result['passed'] else 1)
