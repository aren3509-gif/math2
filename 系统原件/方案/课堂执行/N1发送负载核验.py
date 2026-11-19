"""按当前题面白名单核一次待发送负载；不发送、不修改学习状态。

运行：python N1发送负载核验.py 待发负载.json
phase 为 independent/teaching/feedback；自编旧题续做的resume另核真实已开始claim。
questionIds 为本轮原题身份。
text/attachments 一起检查；图片须登记在本题原图或教师已亲核的教学图中。
保护目录内的本题 PNG 只有在提交后才可例外使用，亲核记录须含
path、parentId、sha256、reviewEvidence；提交凭据按题号登记。
复验净题须给 retestEventId、retestActivationEvidence、retestCleanSHA256，
按现行训练索引绑定本次事件、全部题号与净题当前字节；启用凭据须来自真实教学记录。
整卷须给 paperEventId、paperSourceSHA256、paperActivationEvidence（eventId、
readinessEvidence、startEvidence）；提交后另给 paperSubmittedEvidence（eventId、evidence）。
全部 questionIds 须恰为现行整卷全部父题；整份解析 PDF 不作学生附件或链接。
脚本只拦可判定的泄漏，数学含义与图片内容仍由教师亲核，不能用通过替代判断。
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import sys
import unicodedata
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
PRIVATE_MARKERS = ('教师专用预留题', '逐题教师备课', '有效备课修订', '保护题实际修订',
                   '教师核源', '保护类型包', '保护后讲练', '复验核答', '逐题备课',
                   '训练执行索引', '同型训练索引', '答案解析', '公开对照卷及解析',
                   '单题类型训练接续', '20261108-S1-用户指定题面/训练组织',
                   'S2训练任务', 'S2容量资源', 'S2实际占用账', 'S2训练实证', 'S2训练执行',
                   'T1课堂任务', 'T1专项训练', 'T2专项训练', 'T3专项训练', 'T3原题动作路线',
                   'T3原题路线', 'T3概念课堂', '分阶段课堂', '20261109-T3-150小时应试深化',
                   'T4完整保持', 'T4优先保持路线', '20261109-T4-适配与可靠交付',
                   '20261109-T2-训练均衡与可靠执行', '20261108-T1-训练负荷与教学执行',
                   '20261108-S2-训练容量维护/训练候选', '20261108-S2-训练容量维护/容量候选')


def _local_path(value):
    """统一本地相对/绝对路径，并拒绝越出系统根或伪装的 URL。"""
    if not isinstance(value, str):
        return None
    value = unquote(value.strip().strip('<>')).replace('\\', '/')
    if re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', value) and not re.match(r'^[a-zA-Z]:/', value):
        return None
    try:
        path = Path(value)
        path = (path if path.is_absolute() else ROOT / path).resolve()
        return path, path.relative_to(ROOT.resolve()).as_posix()
    except (OSError, ValueError):
        return None


def _submission_for(payload, q, ids):
    """单题兼容旧字符串凭据；多题必须逐题给出可定位的凭据文本。"""
    record = payload.get('submittedEvidence')
    if isinstance(record, dict):
        value = record.get(q)
        if record.get('parentId') == q:
            value = record.get('evidence')
    elif isinstance(record, list):
        value = next((r.get('evidence') for r in record
                      if isinstance(r, dict) and r.get('parentId') == q), None)
    else:
        value = record if ids == [q] else None
    return isinstance(value, str) and bool(value.strip())


def _reviewed_image(payload, rel, parent_id=None):
    """保护图不接受仅列路径；须绑定本题、当前字节和本次亲核凭据。"""
    for record in payload.get('personallyReviewedTeachingImages', []):
        if isinstance(record, str):
            normalized = _local_path(record)
            if parent_id is None and normalized and normalized[1] == rel:
                return True
            continue
        if not isinstance(record, dict):
            continue
        normalized = _local_path(record.get('path'))
        if not normalized or normalized[1] != rel:
            continue
        path = normalized[0]
        evidence = record.get('reviewEvidence')
        if parent_id is not None and record.get('parentId') != parent_id:
            continue
        if not isinstance(evidence, str) or not evidence.strip() or not path.is_file():
            continue
        if record.get('sha256') == hashlib.sha256(path.read_bytes()).hexdigest():
            return True
    return False


def _private_image_exception(payload, asset, ids, phase, paper_submitted_ids=None):
    if phase not in ('teaching', 'feedback'):
        return False
    normalized = _local_path(asset)
    if not normalized:
        return False
    path, rel = normalized
    if not rel.startswith('资料/教学备课母本/教师专用预留题/') or path.suffix.lower() != '.png':
        return False
    if any(m in rel for m in PRIVATE_MARKERS if m != '教师专用预留题') or not path.is_file():
        return False
    # 文件名明确属于一个当前题号；路径中夹带别题身份也不放行。
    identities = set(re.findall(r'M2-\d{4}-Q\d{2}', rel))
    match = re.match(r'^(M2-\d{4}-Q\d{2})(?:[-_.]|$)', path.name)
    if not match:
        return False
    q = match[1]
    return (q in ids and identities == {q}
            and (q in (paper_submitted_ids or set()) or _submission_for(payload, q, ids))
            and _reviewed_image(payload, rel, q))


def _retest_clean_path(payload, ids, phase, parents, errors):
    """只扩展当前一个已启用复验事件的净题，不放开教师材料目录。"""
    event_id = payload.get('retestEventId')
    if event_id is None:
        return set()
    if phase != 'independent':
        errors.append('复验净题白名单只用于本次独立复验阶段')
        return set()
    training = json.loads((ROOT / '资料/教学备课母本/N1训练与补救/训练执行索引.json')
                          .read_text(encoding='utf-8-sig'))
    matches = [r for r in training['retests'] if r.get('eventId') == event_id]
    if len(matches) != 1:
        errors.append('复验事件不在当前唯一执行索引中')
        return set()
    retest = matches[0]
    if isinstance(retest.get('RF7FullPractice'), dict):
        try:
            spec = importlib.util.spec_from_file_location('n1_rf7_final_send', ROOT / '方案/课堂执行/RF7完整复练.py')
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); mod.ROOT = ROOT
            mod.validate_payload(payload)
        except (ValueError, KeyError, TypeError, OSError, AssertionError) as exc:
            errors.append('完整复练最终发送重核失败：' + str(exc))
            return set()
    expected_ids = set()
    for range_id in retest.get('rangeIds', []):
        match = re.fullmatch(r'(M2-\d{4}-Q\d{2})-(?:WHOLE|P\d+)', range_id)
        if not match or match[1] not in parents:
            errors.append('复验原问身份无法与当前题面库对应')
            return set()
        expected_ids.add(match[1])
    if set(ids) != expected_ids:
        errors.append('复验全部原题身份与本轮题号不一致')
        return set()
    evidence = payload.get('retestActivationEvidence')
    if not isinstance(evidence, str) or not evidence.strip():
        errors.append('复验尚无满足现行启用条件的真实教学记录凭据')
        return set()
    if any(parents[q]['protected'] and not _submission_for(payload, q, ids)
           for q in expected_ids):
        errors.append('保护题复验尚无本题首次实际提交凭据')
        return set()
    normalized = _local_path(retest.get('cleanDelivery'))
    if not normalized:
        errors.append('复验净题路径不在当前系统根内')
        return set()
    path, rel = normalized
    if (not rel.startswith('资料/教学备课母本/N1训练与补救/复验净题/')
            or path.suffix.lower() != '.md' or not path.is_file()):
        errors.append('当前索引的复验净题路径无效或指向非净题材料')
        return set()
    if payload.get('retestCleanSHA256') != hashlib.sha256(path.read_bytes()).hexdigest():
        errors.append('复验净题当前字节与本轮绑定校验值不一致')
        return set()
    return {rel}


def _student_paper_path(payload, ids, phase, parents, errors):
    """整卷只按当前事件的无解析原卷路径放行，不能用单题提交解锁全卷。"""
    event_id = payload.get('paperEventId')
    if event_id is None:
        return set(), set()
    ledger = json.loads((ROOT / '方案/覆盖与容量/逐日执行事件.json').read_text(encoding='utf-8-sig'))
    matches = [e for e in ledger['events']
               if e.get('id') == event_id and e.get('kind') == 'paper'
               and e.get('role') == 'protected_first_independent']
    if len(matches) != 1:
        errors.append('整卷事件不在当前保护整卷执行索引中')
        return set(), set()
    event = matches[0]
    expected_ids = set()
    for range_id in event.get('rangeIds', []):
        match = re.fullmatch(r'(M2-\d{4}-Q\d{2})-(?:WHOLE|P\d+)', range_id)
        if not match or match[1] not in parents:
            errors.append('整卷原问身份无法与当前题面库对应')
            return set(), set()
        expected_ids.add(match[1])
    if not expected_ids or set(ids) != expected_ids or len(ids) != len(expected_ids):
        errors.append('整卷必须恰列本卷全部父题身份，不能少题、跨年或混入别卷')
        return set(), set()
    activation = payload.get('paperActivationEvidence')
    if (not isinstance(activation, dict) or activation.get('eventId') != event_id
            or any(not isinstance(activation.get(k), str) or not activation[k].strip()
                   for k in ('readinessEvidence', 'startEvidence'))):
        errors.append('整卷尚无本事件真实公共准备与正式启动凭据')
        return set(), set()
    if phase == 'independent':
        runtime_path = ROOT / '资料/教学备课母本/N1训练与补救/S2训练执行.py'
        spec = importlib.util.spec_from_file_location('n1_paper_start_runtime', runtime_path)
        runtime = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runtime)
        try:
            if not runtime.paper_start_ready(event['day'], runtime.read(runtime.JOURNAL)):
                raise ValueError('同一公共准备与本日已结束开场须有实际记录')
        except (ValueError, KeyError, AssertionError) as exc:
            errors.append('整卷发出前真实准备/开场未通过：' + str(exc))
            return set(), set()
    submitted = payload.get('paperSubmittedEvidence')
    submitted_valid = (isinstance(submitted, dict) and submitted.get('eventId') == event_id
                       and isinstance(submitted.get('evidence'), str) and bool(submitted['evidence'].strip()))
    if phase in ('teaching', 'feedback') and not submitted_valid:
        errors.append('本整卷尚无全卷实际提交凭据，不能提前转讲解或核答')
        return set(), set()
    normalized = _local_path(event.get('studentPaperPath'))
    if not normalized:
        errors.append('本整卷没有系统根内的学生净卷入口')
        return set(), set()
    path, rel = normalized
    years = {q[3:7] for q in expected_ids}
    if (len(years) != 1 or not rel.startswith('资料/真题原卷/')
            or path.suffix.lower() != '.pdf' or not path.is_file()
            or not path.name.startswith(next(iter(years)))
            or any(m in rel for m in PRIVATE_MARKERS)):
        errors.append('整卷入口不是对应年份的无解析原卷')
        return set(), set()
    if payload.get('paperSourceSHA256') != hashlib.sha256(path.read_bytes()).hexdigest():
        errors.append('整卷当前PDF字节与本轮绑定校验值不一致')
        return set(), set()
    return {rel}, expected_ids if submitted_valid else set()


def inspect(payload):
    # 先核负载容器，不能把缺字段、字符串题号或对象附件当作空白教学放行。
    errors = []
    if not isinstance(payload, dict):
        errors.append('待发负载必须是 JSON 对象')
    else:
        if not isinstance(payload.get('phase'), str):
            errors.append('phase 必须是字符串')
        ids = payload.get('questionIds', [])
        if not isinstance(ids, list) or any(not isinstance(q, str) or not q.strip() for q in ids):
            errors.append('questionIds 必须是题号字符串列表，可为空列表')
        elif len(ids) != len(set(ids)):
            errors.append('questionIds 不得包含重复题号')
        if not isinstance(payload.get('text'), str) or not payload['text'].strip():
            errors.append('text 必须是非空正文字符串')
        if 'request' in payload and (not isinstance(payload['request'], str) or not payload['request'].strip()):
            errors.append('request 必须是非空作答要求字符串')
        attachments = payload.get('attachments', [])
        if not isinstance(attachments, list) or any(not isinstance(a, str) or not a.strip() for a in attachments):
            errors.append('attachments 必须是非空路径字符串的列表，可为空列表')
        if 'personallyReviewedTeachingImages' in payload and not isinstance(payload['personallyReviewedTeachingImages'], list):
            errors.append('personallyReviewedTeachingImages 必须是亲核图片记录列表')
    if errors:
        return {'pass': False, 'errors': errors,
                'limit': '负载结构未通过；未执行内容核验，不授发送权限。'}
    index = json.loads((ROOT / '资料/课堂题面/题面索引.json').read_text(encoding='utf-8-sig'))
    parents = {p['parentId']: p for p in index['parents']}
    phase = payload.get('phase')
    resume_request = phase == 'resume'
    # 续做仍按净题的严格防泄漏边界核；身份另须匹配真实已开始的自编任务。
    if resume_request:
        phase = 'independent'
    ids = payload.get('questionIds', [])
    errors = []
    if phase in ('independent', 'teaching') and ids and not any(payload.get(k) for k in ('retestEventId', 's2TaskId')):
        ledger = json.loads((ROOT / '方案/覆盖与容量/逐日执行事件.json').read_text(encoding='utf-8-sig'))
        paper_days = {e['day'] for e in ledger['events'] if e['kind'] == 'paper'}
        paper_day_scopes = [(e['id'], scope) for e in ledger['events'] if e['kind'] == 'question'
                            and e['day'] in paper_days for scope in e['rangeIds']
                            if scope.rsplit('-', 1)[0] in ids]
        if paper_day_scopes:
            spec = importlib.util.spec_from_file_location('n1_paper_day_question', ROOT / '方案/课堂执行/T1课堂任务.py')
            classroom = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(classroom)
            for event_id, scope in paper_day_scopes:
                card = classroom.prepare(event_id, scope)
                if not card['mayDeliverFormalLesson'] or not card['studentPayload']:
                    errors.append('整卷日公开原问须先核真实主块、休整、必要补救及足额窗口')
    # 当前固定完整复练不能通过删掉全部绑定字段退回普通净题路径。
    training = json.loads((ROOT / '资料/教学备课母本/N1训练与补救/训练执行索引.json').read_text(encoding='utf-8-sig'))
    rf7_rows = [r for r in training['retests'] if isinstance(r.get('RF7FullPractice'), dict)]
    if payload.get('rf7FullPractice') and not payload.get('retestEventId'):
        errors.append('完整复练缺当前复验事件身份')
    if not payload.get('retestEventId') and isinstance(payload.get('text'), str):
        normalized_text = re.sub(r'\s+', '', unicodedata.normalize('NFKC', payload['text'] + '\n' + payload.get('request', '')))
        for row in rf7_rows:
            clean = (ROOT / row['cleanDelivery']).read_text(encoding='utf-8-sig')
            normalized_clean = re.sub(r'\s+', '', unicodedata.normalize('NFKC', clean))
            if normalized_clean and normalized_clean in normalized_text:
                errors.append('完整复练净题缺当前实际事件与来源/资源绑定')
                break
    if resume_request and not (payload.get('selfComposedTaskId') or payload.get('s2TaskId') or payload.get('rf7FullPractice')):
        errors.append('续做须绑定当前已开始的完整任务，不可转授其他独立题')
    # 现行训练的完整请求仍能识别全部绑定字段被一并删掉的旧卡。
    if payload.get('request') and not any(key in payload for key in ('s2TaskId','s2ClaimId','s2EvidenceFingerprint')):
        tasks=json.loads((ROOT/'资料/教学备课母本/N1训练与补救/S2训练任务.json').read_text(encoding='utf-8-sig'))['tasks']
        def request_identity(value):return re.sub(r'\s+','',unicodedata.normalize('NFKC',value)) if isinstance(value,str) else ''
        if any(ids==[t['parentId']] and request_identity(payload['request']) in (
                request_identity(t['studentRequest']),request_identity(t['studentRequest']+'\n本次原问全部要求：'+t['completeRequiredOutputs'])) for t in tasks):
            errors.append('完整原题训练缺当前实际占槽绑定')
    if any(key in payload for key in ('s2TaskId','s2ClaimId','s2EvidenceFingerprint')):
        try:
            for key in ('s2TaskId','s2ClaimId','s2EvidenceFingerprint'):
                if not isinstance(payload.get(key),str) or not payload[key].strip():
                    raise ValueError('完整原题训练缺绑定：'+key)
            if payload.get('selfComposedTaskId'):raise ValueError('真题保持与自编身份不能混用')
            runtime_path=ROOT/'资料/教学备课母本/N1训练与补救/S2训练执行.py'
            spec=importlib.util.spec_from_file_location('original_retention_send_runtime',runtime_path)
            runtime=importlib.util.module_from_spec(spec);spec.loader.exec_module(runtime)
            journal=json.loads((ROOT/'资料/教学备课母本/N1训练与补救/S2实际占用账.json').read_text(encoding='utf-8-sig'))
            current=runtime.retention_view(payload['s2TaskId'],journal)
            if payload!=current['studentPayload']:raise ValueError('完整原题负载与当前唯一占槽、净题或来源不符')
            if resume_request!=bool(current['continuationOnly']):raise ValueError('续做不能转授新的完整独立')
        except (ValueError,AssertionError,KeyError) as exc:
            errors.append('当前完整原题保持不可发：'+str(exc))
    if payload.get('selfComposedTaskId'):
        bank=json.loads((ROOT/'资料/教学备课母本/N1训练与补救/T1专项训练/任务索引.json').read_text(encoding='utf-8-sig'))
        task=next((t for t in bank['tasks'] if t['taskId']==payload['selfComposedTaskId']),None)
        if not task or ids:errors.append('自编完整任务身份不符，不能混成真题')
        else:
            clean=ROOT/task['cleanQuestion']
            if payload.get('selfComposedCleanSHA256')!=hashlib.sha256(clean.read_bytes()).hexdigest():errors.append('自编净题字节未绑定')
            if phase=='independent':
                if payload.get('text','').strip()!=clean.read_text(encoding='utf-8-sig').strip():errors.append('自编独立题只能发已审净题正文')
                for identity_key in ('selfComposedAttemptId','selfComposedClaimId','selfComposedMode'):
                    if not isinstance(payload.get(identity_key),str) or not payload[identity_key].strip():
                        errors.append('当前训练负载必须完整绑定身份：'+identity_key)
                journal=json.loads((ROOT/'资料/教学备课母本/N1训练与补救/S2实际占用账.json').read_text(encoding='utf-8-sig'))
                if not any(c.get('taskId')==task['taskId'] and c.get('status') in ('reserved','in_progress') for c in journal.get('claims',[])):
                    errors.append('自编训练没有真实完整时间槽')
                else:
                    # 预留后也可能被真实超时/新债改变；取旧净题不能绕过当前容量复核。
                    try:
                        runtime_path=ROOT/'资料/教学备课母本/N1训练与补救/S2训练执行.py'
                        spec=importlib.util.spec_from_file_location('self_composed_send_runtime',runtime_path)
                        runtime=importlib.util.module_from_spec(spec);spec.loader.exec_module(runtime)
                        view=runtime.practice_view(task['taskId'],journal,payload.get('selfComposedAttemptId'))
                        current=view['studentPayload']
                        for identity_key in ('selfComposedAttemptId','selfComposedClaimId','selfComposedMode'):
                            if identity_key in payload and payload[identity_key] != current.get(identity_key):
                                errors.append('当前训练身份与唯一实际占槽不符：'+identity_key)
                        if resume_request != bool(view.get('continuationOnly')):
                            errors.append('已开始的原题只能按续做取用，不能改成新独立；未开始题不能伪装续做')
                        if current['selfComposedCleanSHA256']!=payload.get('selfComposedCleanSHA256'):
                            errors.append('本轮自编题不是当前可发字节')
                    except (ValueError,AssertionError,KeyError) as exc:
                        errors.append('当前完整训练不可发：'+str(exc))
            elif not payload.get('submittedEvidence'):errors.append('自编任务未提交，不能提前核答')
    if phase not in ('independent', 'teaching', 'feedback'):
        errors.append('未给本轮教学/独立/提交后身份')
    if any(q not in parents for q in ids):
        errors.append('题号不在当前题面库')
    paper_allowed, paper_submitted_ids = _student_paper_path(payload, ids, phase, parents, errors)
    protected = {q for q in ids if q in parents and parents[q]['protected']}
    if phase != 'independent' and any(q not in paper_submitted_ids and not _submission_for(payload, q, ids) for q in protected):
        errors.append('保护题尚无实际提交凭据，不能转入讲解或核答')
    text = payload.get('text', '') + ('\n' + payload['request'] if 'request' in payload else '')
    links = re.findall(r'\]\(([^)]+)\)', text)
    # 本地原卷路径即使写成普通文字，也不能绕开整卷释放身份。
    plain_pdf_paths = re.findall(r'(资料[/\\][^\n<>`"\[\]]*?\.pdf)', text, flags=re.I)
    assets = payload.get('attachments', []) + links + plain_pdf_paths
    # 只剔除已通过本题图片例外的链接目标；链接标签和正文仍检查。
    checked_text = text
    for link in links:
        if _private_image_exception(payload, link, ids, phase, paper_submitted_ids):
            checked_text = checked_text.replace(link, '')
    if any(m in unquote(checked_text) for m in PRIVATE_MARKERS):
        errors.append('正文、链接或附件含教师保护材料入口')
    allowed = {parents[q]['path'].replace('\\', '/') for q in ids if q in parents}
    allowed.update(_retest_clean_path(payload, ids, phase, parents, errors))
    allowed.update(paper_allowed)
    # Original question figures are source images, never explanatory figures.
    for q in ids:
        if q not in parents:
            continue
        for fig in parents[q].get('figures', []):
            if isinstance(fig, dict):
                allowed.update(str(fig[k]).replace('\\', '/') for k in ('path', 'png', 'svg') if fig.get(k))
            elif isinstance(fig, str):
                allowed.add(fig.replace('\\', '/'))
    for a in assets:
        normalized = _local_path(a)
        rel = normalized[1] if normalized else unquote(str(a).strip('<>')).replace('\\', '/')
        private_image = _private_image_exception(payload, a, ids, phase, paper_submitted_ids)
        if any(m in rel for m in PRIVATE_MARKERS) and not private_image:
            errors.append('正文、链接或附件含教师保护材料入口')
        asset_without_fragment = rel.split('#', 1)[0].split('?', 1)[0]
        if asset_without_fragment.lower().endswith('.pdf') and rel not in paper_allowed:
            errors.append('整份PDF未绑定本轮已核学生整卷入口，原卷或解析不可直接附送：' + rel)
        if phase == 'independent' and rel not in allowed:
            errors.append('独立前附件/链接不在本轮净题与原图白名单：' + rel)
        elif phase != 'independent' and rel.lower().endswith(('.png', '.jpg', '.jpeg', '.svg')):
            if rel not in allowed and not private_image and not _reviewed_image(payload, rel):
                errors.append('图片未提供本次教师亲核记录：' + rel)
    if phase == 'independent':
        if any(w in text for w in ('答案为', '选项为', '本题用', '解法：', '先使用', '题型：', '母题：')):
            errors.append('独立题正文含答案、方法或题型提示')
        identities = set(re.findall(r'M2-\d{4}-Q\d{2}', text))
        for year, number in re.findall(r'(?<!\d)(20\d{2})\s*[Qq]\s*0?(\d{1,2})(?!\d)', text):
            identities.add(f'M2-{year}-Q{int(number):02d}')
        for year, number in re.findall(r'(?<!\d)(20\d{2})\s*年(?:数学[二2])?\s*第?\s*0?(\d{1,2})\s*题', text):
            identities.add(f'M2-{year}-Q{int(number):02d}')
        others = (identities & set(parents)) - set(ids)
        if others:
            errors.append('正文引用本轮以外原题身份，须核泄漏：' + ','.join(sorted(others)))
    return {'pass': not errors, 'errors': list(dict.fromkeys(errors)),
            'limit': '文本启发式与资源白名单；提交及亲核凭据仍须教师据真实记录提供，工具不自动证明凭据真实、图片含义、数学正确或隐蔽提示无遗漏。'}


if __name__ == '__main__':
    # 只配置CLI数学正文的UTF-8管道；导入不改变宿主输出流。
    import sys
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    try:
        if len(sys.argv) != 2:
            raise ValueError('用法：python N1发送负载核验.py 待发负载.json')
        data = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig'))
        result = inspect(data)
    except (ValueError, TypeError, KeyError, OSError, AssertionError) as exc:
        result = {'pass': False, 'errors': ['负载读取或核验失败：' + str(exc)],
                  'limit': '核验异常，停止发送；不把无法检查视为通过。'}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result['pass'] else 1)
