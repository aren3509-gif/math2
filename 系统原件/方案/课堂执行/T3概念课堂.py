"""从已核概念原稿取一段完整课堂；不发送、不修改任何学习事实。

python T3概念课堂.py --prepare --event D02-concept-02 --stage 1
--prepare 是教师备课，允许预览任一阶段；正式取用去掉它并给真实 --context。
只有 studentPayload 可作为当前学生正文，teacherAfterSubmission 须实际提交后使用。
程序验证证据结构和版本，教师仍须核真实原答、帮助和数学判断。
"""
from pathlib import Path
import argparse
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parents[2]
MAPPING = '资料/教学备课母本/分阶段课堂/T3概念分段映射.json'
ORIGINAL_ROOT = 'D:/ChatGPT/数二手册/带学系统/'


def read(rel):
    return json.loads(local(rel).read_text(encoding='utf-8-sig'))


def local(rel):
    p = (ROOT / rel).resolve()
    if not p.is_relative_to(ROOT.resolve()) or not p.is_file():
        raise ValueError('当前来源缺失或越界：' + rel)
    return p


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cut(text, start, end=None):
    """人工绑定精确标题或唯一原文锚点，失配拒绝而非猜取相邻段落。"""
    if text.count(start) != 1:
        raise ValueError('起点缺失或不唯一：' + start)
    tail = text.split(start, 1)[1]
    if end is not None:
        if tail.count(end) != 1:
            raise ValueError('终点缺失或不唯一：' + end)
        tail = tail.split(end, 1)[0]
    return tail.strip()


def resources(text, source_path):
    """原稿绝对路径或相对图链在当前恢复根解析；不改变源字节。"""
    def replace(m):
        target = m[1].strip('<> ')
        if target.startswith(('https:', 'http:', 'data:', '#')):
            return m[0]
        normalized = target.replace('\\', '/')
        if normalized.casefold().startswith(ORIGINAL_ROOT.casefold()):
            p = ROOT / normalized[len(ORIGINAL_ROOT):]
        else:
            p = Path(target)
            if not p.is_absolute():
                p = (ROOT / source_path).parent / p
        p = p.resolve()
        if not p.is_relative_to(ROOT.resolve()) or not p.is_file():
            raise ValueError('课堂资源缺失或越界：' + target)
        return '](' + p.as_posix() + ')'
    return re.sub(r'\]\(([^\n]+?)\)', replace, text)


def current_formal_permission(state):
    active = state.get('activeMaintenance', {})
    if not (state.get('formalTeachingStarted') is True
            and active.get('overallAccepted') is True and active.get('batch')):
        return False
    receipt = (active.get('finalAcceptanceReceipt') if active.get('acceptanceMode') == 'direct_update_no_restore_user_requested'
               else active.get('finalRestoreReceipt'))
    if not receipt:
        return False
    try:
        accepted = read(receipt)
    except (ValueError, OSError):
        return False
    return accepted.get('passed') is True and accepted.get('batch') == active['batch']


def evidence_context(evidence):
    """完成入口接受原记录中的conceptStageEvidence列表，不另写学习账。"""
    if isinstance(evidence, list):
        return {'stageEvidence': evidence}
    if isinstance(evidence, dict):
        return evidence
    raise ValueError('阶段证据须为列表或含stageEvidence的对象')


def require_stage_evidence(spec, event_id, fingerprint, records, through_stage):
    """推进与整包完成共用同一结构门；凭据真实性和数学仍由教师核读。"""
    if not isinstance(records, list) or any(not isinstance(r, dict) for r in records):
        raise ValueError('阶段证据必须为原答/反馈记录列表')
    for r in records:
        if r.get('eventId') == event_id and (type(r.get('stage')) is not int
                or not 1 <= r['stage'] <= len(spec['stages'])):
            raise ValueError('本事件阶段证据序号不合法')
    for number in range(1, through_stage + 1):
        matches = [r for r in records if r.get('eventId') == event_id and r.get('stage') == number]
        if len(matches) != 1:
            raise ValueError('缺此前阶段唯一真实提交与反馈证据，不能乱序取用或认整包完成')
        r = matches[0]
        if not (r.get('sourceFingerprint') == fingerprint and r.get('stageCompleted') is True
                and all(isinstance(r.get(k), str) and r[k].strip()
                        for k in ('submissionEvidenceRef', 'feedbackEvidenceRef'))):
            raise ValueError('此前阶段未完成、证据不足或来源已变，返回原断点')
        if spec['stages'][number - 1].get('continuationRequired') is True:
            if not (r.get('continuationCompleted') is True
                    and isinstance(r.get('continuationEvidenceRef'), str)
                    and r['continuationEvidenceRef'].strip()):
                raise ValueError('第' + str(number) + '阶段必需续讲未实际完成或缺续讲凭据')


def validate_event_completion(event_id, evidence):
    """纯校验：全阶段及末段必需续讲齐备才返回True；不足抛ValueError。

    evidence可直接为S2记录conceptStageEvidence列表，或{'stageEvidence':列表}。
    每条须绑定eventId/stage/当前事件sourceFingerprint/stageCompleted及原答、反馈引用；
    continuationRequired阶段还须continuationCompleted与continuationEvidenceRef。
    当前事件fingerprint由整份映射、声明源、日序和预算共同确定，不包含stage号。
    校验只核结构和当前版本，不证明引用内容真实、已经教会或答对，不写学习事实。
    """
    card = prepare(event_id, 1, evidence_context(evidence), teacher_prepare=True)
    verification = card['eventCompletionVerification']
    if not verification['passed']:
        raise ValueError('概念整包未完成：' + verification['error'])
    return True


def prepare(event_id, stage_number, context=None, teacher_prepare=False):
    context = context or {}
    mapping = read(MAPPING)
    spec = next((s for s in mapping['events'] if s['eventId'] == event_id), None)
    if spec is None:
        raise ValueError('本入口没有该概念事件')
    ledger = read('方案/覆盖与容量/逐日执行事件.json')
    event = next((e for e in ledger['events'] if e['id'] == event_id), None)
    if event is None or event['kind'] != 'concept' or event['minutes'] != spec['originalEventMinutes']:
        raise ValueError('原事件或共享预算已变化，先复核映射')
    if type(stage_number) is not int or not 1 <= stage_number <= len(spec['stages']):
        raise ValueError('阶段序号越界')
    # 多源仅组合已核正文的精确片段，不复制认可稿或另建数学主线。
    declared = [{'path': spec['source'], 'sha256': spec['sourceSHA256']}]
    declared += spec.get('additionalSources', [])
    sources = {}
    for entry in declared:
        if entry['path'] in sources:
            raise ValueError('概念来源声明重复')
        path = local(entry['path'])
        if sha(path) != entry['sha256']:
            raise ValueError('概念源字节已变化，先核原文并重新验映射')
        sources[entry['path']] = path.read_text(encoding='utf-8-sig')
    fingerprint = hashlib.sha256((sha(local(MAPPING)) + json.dumps(declared, sort_keys=True) +
                                  event_id + str(event['minutes']) + str(event['day']) +
                                  str(event['order'])).encode()).hexdigest()
    records = context.get('stageEvidence', [])
    if not teacher_prepare:
        require_stage_evidence(spec, event_id, fingerprint, records, stage_number - 1)
    stage = spec['stages'][stage_number - 1]
    source_path = stage.get('source', spec['source'])
    if source_path not in sources:
        raise ValueError('本阶段引用未核声明来源')
    text = sources[source_path]
    block = cut(text, stage['start'], stage['end'])
    marker = stage['handoffMarker']
    if block.count(marker) != 1:
        raise ValueError('当前阶段不是唯一接手，须人工重核')
    teaching, handoff_tail = block.split(marker, 1)
    # 接手是原稿的一段完整任务；其后教师等待/提醒不夹入学生正文。
    if stage.get('handoffToStageEnd') is True:
        # 含独立显示公式的完整题面可以跨段；明确绑定后不按空行截掉所求。
        stop = stage.get('handoffStopBefore')
        if stop:
            if handoff_tail.count(stop) != 1:
                raise ValueError('完整接手与教师等待边界失配')
            handoff_tail, wait = handoff_tail.split(stop, 1)
            wait = stop + wait
        else:
            wait = ''
        handoff = marker + handoff_tail.strip()
    else:
        handoff = marker + handoff_tail.split('\n\n', 1)[0]
        wait = handoff_tail.split('\n\n', 1)[1].strip() if '\n\n' in handoff_tail else ''
    prefixes = []
    for part in stage.get('teachingParts', []):
        if part['source'] not in sources:
            raise ValueError('前接正文引用未核声明来源')
        prefixes.append(resources(cut(sources[part['source']], part['start'], part['end']), part['source']))
    payload_text = '\n\n'.join(prefixes + [resources(teaching.strip() + '\n\n' + handoff.strip(), source_path)])
    normative = cut(text, stage['answerStart'], stage.get('answerEnd'))
    source_feedback = ''
    if stage.get('normativeStopBefore'):
        stop = stage['normativeStopBefore']
        if normative.count(stop) != 1:
            raise ValueError('规范答卷与教师收口边界失配')
        normative, source_feedback = normative.split(stop, 1)
        source_feedback = stop + source_feedback
    continuation_required = stage.get('continuationRequired') is True
    continuation = None
    if continuation_required:
        continuation = resources(cut(text, stage['continuationStart'], stage['continuationEnd']), source_path)
        if not continuation:
            raise ValueError('本阶段必需续讲正文缺失')
    try:
        require_stage_evidence(spec, event_id, fingerprint, records, len(spec['stages']))
        completion = {'passed': True, 'error': None}
    except ValueError as exc:
        completion = {'passed': False, 'error': str(exc)}
    completion.update({'onlyEvidenceStructureAndCurrentSourcesChecked': True,
                       'actualTruthOrMathematicalCorrectnessCertified': False,
                       'learningRecordWritten': False})
    last_stage = stage_number == len(spec['stages'])
    whole_summary, whole_framework = spec['wholeSectionSummary'], spec['wholeSectionFramework']
    if spec.get('afterWholeSectionSource'):
        final = spec['afterWholeSectionSource']
        whole_summary = resources(cut(sources[spec['source']], final['summaryStart'], final['summaryEnd']), spec['source'])
        whole_framework = resources(cut(sources[spec['source']], final['frameworkStart'], final['frameworkEnd']), spec['source'])
    actual = context.get('currentReturn', {})
    if actual and (actual.get('eventId') != event_id or actual.get('stage') != stage_number
                   or not actual.get('evidenceRef') or not actual.get('lastEstablishedStep')
                   or not actual.get('unfinishedAction')):
        raise ValueError('实际返回必须绑定本事件本阶段、原答证据和具体成立步骤/未完动作')
    state = read('学习记录/系统状态.json')
    allowed = current_formal_permission(state)
    repair = next((e for e in ledger['events'] if e['id'] == spec['repairEventId']), None)
    if not repair or repair['kind'] != 'repair' or repair['day'] != event['day']:
        raise ValueError('同日补救原位已变化，先复核当前路由')
    # 仅列真正依赖当前概念的后继；此清单不表示已经占到补救容量。
    blocked, dependency_ids = [], {event_id}
    while True:
        added = [e for e in ledger['events'] if e['id'] not in dependency_ids and
                 dependency_ids.intersection(e.get('knowledgePrerequisiteEventIds', []))]
        if not added:
            break
        dependency_ids.update(e['id'] for e in added)
        blocked.extend({'eventId': e['id'], 'day': e['day'], 'minutes': e['minutes']} for e in added)
    return {
        'teacherOnly': True, 'preparationOnly': teacher_prepare,
        'eventId': event_id, 'stage': stage_number, 'stageCount': len(spec['stages']),
        'day': event['day'], 'eventOrder': event['order'],
        'formalMayDeliver': allowed, 'notLearningFacts': True, 'learningRecordWritten': False,
        'source': {'path': spec['source'], 'sha256': spec['sourceSHA256']},
        'sources': declared, 'currentStageSource': source_path,
        'sourceFingerprint': fingerprint,
        'eventCompletionRequirements': {
            'validator': 'T3概念课堂.py:validate_event_completion(eventId, conceptStageEvidence)',
            'stageCount': len(spec['stages']), 'allStagesRequired': True,
            'sourceFingerprint': fingerprint, 'fingerprintSharedAcrossEventStages': True,
            'recordField': 'conceptStageEvidence',
            'requiredStageFields': ['eventId', 'stage', 'sourceFingerprint', 'stageCompleted',
                                    'submissionEvidenceRef', 'feedbackEvidenceRef'],
            'continuationRequiredStages': [i + 1 for i, s in enumerate(spec['stages'])
                                           if s.get('continuationRequired') is True],
            'continuationRequiredFields': ['continuationCompleted', 'continuationEvidenceRef'],
            'meaning': '末段同样核必需续讲；全阶段原答、反馈与续讲真实完成后才可据实记整包，字段本身不证明真实性。'},
        'eventCompletionVerification': completion,
        'budget': {'sharedEventId': event_id, 'originalEventMinutes': event['minutes'],
                   'stageEstimateMinutes': stage.get('estimateMinutes'),
                   'stageEstimateMeaning': '只复用源稿估计；讲授、实做、反馈合计占原事件一次，未实测。',
                   'newSlotCreated': False, 'timeSavingClaimed': False},
        'studentPayload': {'phase': 'teaching', 'text': payload_text,
                           'stopAfter': '本段原接手；等待真实作答，不连发核答或下一段'},
        'teacherAfterSubmission': {
            'teacherOnly': True, 'releaseAfter': '本阶段真实提交；先逐式核原答及全部所求',
            'normativeAnswer': resources(normative, source_path),
            'stageFeedback': {'taskReview': stage['review'],
                              'specificFeedback': stage['failureReturn'],
                              'instruction': '先按同序规范答卷逐项核真实原答；只就实际正确、错误或缺项反馈，再给本题复盘。'},
            'continuationRequired': continuation_required,
            'continuationAfterFeedback': continuation,
            'continuationReleaseAfter': '当前原接手已提交并逐项反馈，续讲实际完成须另存引用，不由stageCompleted替代。' if continuation_required else None,
            'afterWholeSection': {'summary': whole_summary, 'framework': whole_framework,
                                 'releaseAfter': '本事件所有阶段及必需续讲已实际完成；整节小结与类型框架各发一次。',
                                 'releaseAllowedByCurrentEvidence': completion['passed']} if last_stage else None,
            'deliveryOrder': ['normativeAnswer', 'stageFeedback']
                             + (['continuationAfterFeedback'] if continuation_required else [])
                             + (['afterWholeSection（先核全阶段完成）'] if last_stage else []),
            'review': stage['review'],
            'summary': whole_summary if last_stage else '',
            'framework': whole_framework if last_stage else '',
            'compatibilityAliasesOnly': {'review': 'stageFeedback.taskReview',
                                         'summary': 'afterWholeSection.summary',
                                         'framework': 'afterWholeSection.framework'},
            'compatibilityDeliveryRule': '旧字段只作同内容兼容引用；按deliveryOrder发送，不能再把别名重复发送。',
            'sourceFeedbackContextTeacherOnly': source_feedback,
            'waitingAndHelpFromSource': wait,
            'failureReturn': stage['failureReturn'],
            'preserveCorrectWork': stage['preserveCorrectWork'],
            'actualReturn': actual or None,
            'returnLocation': {'eventId': event_id, 'stage': stage_number,
                               'unfinishedAction': actual.get('unfinishedAction') if actual else None,
                               'lastEstablishedStep': actual.get('lastEstablishedStep') if actual else None,
                               'outsideOriginalEvent': '原位不足则保留具体未完，先经S2真实占槽核足额可用补救；未占槽不授补救容量。'},
            'overrunRoute': {
                'firstCandidateRepairEvent': repair['id'], 'sharedRepairMinutes': repair['minutes'],
                'plannedDayMinutes': sum(e['minutes'] for e in ledger['events'] if e['day'] == event['day']),
                'availability': '同日补救池共享，先核S2真实占用及净节余；计划余量和15分钟不作为已获容量。',
                'noCapacityAction': '保留本stage最后成立式和具体未完输出；原事件未完成不释放后继。须S2核出具体下一槽及置换对象后再续，不只登记以后补，不暗加第31天。',
                'blockedDependentEventsIfUnfinished': blocked,
            },
            'nextStage': stage_number + 1 if stage_number < len(spec['stages']) else None,
            'nextStageCondition': '真实提交、反馈及本段完成据实绑定；必需续讲还须continuationCompleted及continuationEvidenceRef，末段亦然。当前不代表保持或迁移。',
        },
    }


if __name__ == '__main__':
    # 仅CLI配置管道编码；导入时不改变宿主的stdout/stderr。
    # Windows默认GBK不能表示数学减号等原文，统一UTF-8保留完整负载。
    import sys
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--prepare', action='store_true', help='仅教师备课，可预览指定阶段，不授正式课权限')
    ap.add_argument('--event', required=True)
    ap.add_argument('--stage', type=int, default=1)
    ap.add_argument('--complete-check', action='store_true', help='只核真实全阶段及必需续讲凭据，不写学习账')
    ap.add_argument('--context')
    a = ap.parse_args()
    try:
        context = json.loads(Path(a.context).read_text(encoding='utf-8-sig')) if a.context else None
        result = ({'passed': validate_event_completion(a.event, context or {}),
                   'onlyEvidenceStructureAndCurrentSourcesChecked': True,
                   'learningRecordWritten': False} if a.complete_check
                  else prepare(a.event, a.stage, context, a.prepare))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError) as exc:
        raise SystemExit('停止取用：' + str(exc)) from None
