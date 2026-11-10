"""教师运行入口：只读当前任务；一份账处理训练、前移和补救占用。

查询不改账。只有显式 reserve 才预留，record 才记录实际；二者均须已正式开课。
测试调用纯函数，不写真实学习账。输出是教师任务卡，不能整卡发学生。
"""
from pathlib import Path
import argparse, copy, hashlib, importlib.util, json, math, os, re, uuid

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]
JOURNAL=OUT/'S2实际占用账.json'
EVIDENCE=OUT/'S2训练实证.json'

def read(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def number(x): return type(x) in (int,float) and math.isfinite(x) and x>=0
def positive(x): return number(x) and x>0

def student_text(task):
    """原图只从当前系统读取；原安装绝对链接在恢复后映射为当前副本。"""
    p=ROOT/task['cleanQuestion'];text=p.read_text(encoding='utf-8-sig')
    def link(match):
        target=match[1].strip('<> ')
        if target.startswith(('https:','http:','data:','#')):return match[0]
        asset=Path(target)
        if not asset.is_absolute():asset=(p.parent/asset).resolve()
        else:
            asset=asset.resolve()
            if ROOT!=asset and ROOT not in asset.parents:
                original=Path(r'D:\ChatGPT\数二手册\带学系统').resolve()
                try:relative=asset.relative_to(original)
                except ValueError:raise ValueError('题面原图路径越界') from None
                asset=(ROOT/relative).resolve()
        if ROOT!=asset and ROOT not in asset.parents:raise ValueError('题面原图路径越界')
        if not asset.is_file():raise ValueError('题面原图不存在')
        return ']('+asset.as_posix()+')'
    return re.sub(r'\]\(([^\n]+?)\)',link,text)

def load():
    ledger=read(ROOT/'方案/覆盖与容量/逐日执行事件.json')
    data=read(OUT/'S2训练任务.json');capacity=read(OUT/'S2容量资源.json')
    assert hashlib.sha256((ROOT/capacity['source']).read_bytes()).hexdigest()==capacity['sourceSHA256'],'事件底账已变化，先复核接续'
    total=sum(e['minutes'] for e in ledger['events']);maxima=read(ROOT/'方案/覆盖与容量/容量计算.json')['daily']
    assert data['baselineMinutes']==capacity['summary']['baselineMinutes']==total,'当前总分钟投影不一致'
    assert data['maximumWindowMinutes']==capacity['summary']['maximumMinutes']==sum(d['maximumWindowMinutes'] for d in maxima),'当前总窗投影不一致'
    for key,kind in [('existingSharedRepairMinutes','repair'),('existingReviewSpareMinutes','review_spare')]:
        assert data[key]==sum(e['minutes'] for e in ledger['events'] if e['kind']==kind),'共享资源投影不一致'
    for source in data['sources']:
        assert hashlib.sha256((ROOT/source['path']).read_bytes()).hexdigest()==source['sha256'],'任务来源已变化，先复核接续'
    for row in capacity['daily']+capacity['baselineDaily']:
        assert row['baselineMinutes']==sum(e['minutes'] for e in ledger['events'] if e['day']==row['day']),'逐日基线投影不一致'
        if 'events' in row:assert row['events']==next(x['events'] for x in ledger['daily'] if x['day']==row['day']),'条件前移事件不得冒充当前基线'
    # 核原题身份和现行路径，任务库只组织已验原题，不生成新答案。
    idx=read(ROOT/'资料/教学备课母本/N1训练与补救/训练执行索引.json')
    members={m['rangeId']:m for t in idx['types'] for m in t['sequence']}
    for t in data['tasks']:
        m=members[t['rangeId']]
        assert t['cleanQuestion']==m['cleanQuestion'] and t['teacherAnswer']==m['answer']
    return ledger,data,capacity

LEDGER,DATA,CAPACITY=load()
EVENTS={e['id']:e for e in LEDGER['events']}
BASE={d:sum(e['minutes'] for e in LEDGER['events'] if e['day']==d) for d in range(1,31)}
PAPER_DAYS={e['day'] for e in LEDGER['events'] if e['kind']=='paper'}
MAX={r['day']:r['maximumWindowMinutes'] for r in read(ROOT/'方案/覆盖与容量/容量计算.json')['daily']}
MOVES={m['eventId']:m for m in CAPACITY['moves']}
FIXED={e['id']:e for e in LEDGER['events'] if e['kind'] in ('repair','review_spare')}
PAPER_POOLS={e['day']:e['id'] for e in FIXED.values() if e.get('sourcePaperEventId')}
PAPER_MAIN={d:[e['id'] for e in LEDGER['events'] if e['day']==d and e['order']<=6] for d in PAPER_DAYS}
COMMON_PREPARATION='D01-exam_setup-01'
T4_PLAN=read(OUT/'T4优先保持路线.json')
T4_TASKS={t['taskId']:t for t in DATA['tasks'] if t.get('t4PriorityPackage')}
ORDINARY_TASKS={t['taskId']:t for t in DATA['tasks'] if not t.get('t4PriorityPackage')}
CURRENT_TRAINING_INDEX=read(OUT/'训练执行索引.json')
CURRENT_RANGE_OUTPUTS={m['rangeId']:m['requiredOutputs'] for t in CURRENT_TRAINING_INDEX['types'] for m in t['sequence']}
RF7_RETESTS={r['eventId']:r['RF7FullPractice'] for r in CURRENT_TRAINING_INDEX['retests'] if isinstance(r.get('RF7FullPractice'),dict)}
# 条件机会只用既有真实资源；没有完成证据和足额净余就仍走原默认日。
EARLY_RETENTION_RESOURCES={
    'S2-A17':{d:f'D{d:02d}-repair-01' for d in range(19,24)},
    'S2-F07':{24:'D24-repair-01'},'S2-D10':{24:'D24-repair-01'},
    'S2-V01':{17:'S2-D17-headroom'}}

def rf7_full_retest(eid):
    return EVENTS.get(eid,{}).get('kind')=='retest' and eid in RF7_RETESTS


def rf7_fixed_legacy_tasks():
    return {cfg['legacyTaskId'] for cfg in RF7_RETESTS.values() if cfg.get('legacyTaskId')}


def baseline_event(eid):
    return EVENTS.get(eid,{}).get('kind') in ('question','concept','bridge') or rf7_full_retest(eid)


def rf7_execution():
    spec=importlib.util.spec_from_file_location('s2_rf7_full_retest',ROOT/'方案/课堂执行/RF7完整复练.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);mod.ROOT=ROOT
    return mod


def fingerprint(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()

def retention_package(task):
    p=ROOT/task['t4PriorityPackage']
    if hashlib.sha256(p.read_bytes()).hexdigest()!=task['t4PackageSHA256']:raise ValueError('完整保持任务包已变，先复核源')
    package=read(p)
    if package['taskId']!=task['taskId'] or package['rangeId']!=task['rangeId'] or package['fullOriginalRange'] is not True:raise ValueError('完整保持包身份或全部原问不符')
    for source in package['sourceBindings']:
        if hashlib.sha256((ROOT/source['path']).read_bytes()).hexdigest()!=source['sha256']:raise ValueError('保持原题或核答已变')
    return package

def retention_records(task,j):
    records=j.get('actualCompletions',[])+list(j.get('baselineUsage',{}).values())+j.get('submissionHistory',[])
    records=[r for r in records if not is_baseline_settlement(r) and (r.get('rangeId')==task['rangeId'] or r.get('eventId')==task['taughtSourceEventId'])
        and positive(r.get('actualMinutes')) and r.get('evidenceRef') and type(r.get('actualDay')) is int]
    return sorted(enumerate(records),key=lambda item:(item[1]['actualDay'],item[0]))

def retention_correct(package,r):
    judgements=r.get('outputJudgements');outputs=package['requiredOutputs']
    return (r.get('wholeRangeCorrect') is True and r.get('allOriginalRequirementsAccountedFor') is True
        and isinstance(judgements,list) and len(judgements)==len(outputs)
        and {x.get('requiredOutput') for x in judgements if isinstance(x,dict)}==set(outputs)
        and all(isinstance(x,dict) and x.get('status')=='correct' and x.get('studentExcerpt') and x.get('reason') for x in judgements))

def retention_reconstructed(task,record):
    """正确重建须全项和反馈均有实际依据；单个complete或部分correct不能消债。"""
    return (record.get('requiredPaperRepair') is not True and record.get('completedWholeRange') is True and record.get('feedbackCompleted') is True
        and bool(record.get('studentOriginalWorkRef')) and bool(record.get('feedbackEvidenceRef'))
        and record.get('allAttemptHelpAccountedFor') is True and isinstance(record.get('helpThisAttempt'),bool)
        and retention_correct(retention_package(task),record))

def parent_range_correct(j,range_id,event_id,day):
    """前问承接只核最新完整正确原答和反馈，不规定必须采用某种解法。"""
    rows=j.get('actualCompletions',[])+list(j.get('baselineUsage',{}).values())+j.get('submissionHistory',[])
    rows=[r for r in rows if not is_baseline_settlement(r) and (r.get('rangeId')==range_id or r.get('eventId')==event_id)
        and positive(r.get('actualMinutes')) and r.get('evidenceRef') and type(r.get('actualDay')) is int]
    if not rows:return False
    r=max(enumerate(rows),key=lambda x:(x[1]['actualDay'],x[0]))[1]
    judgements=r.get('outputJudgements')
    checked=(r.get('allOriginalRequirementsAccountedFor') is True or r.get('allRequiredOutputsChecked') is True)
    if judgements is not None:
        checked=(checked and isinstance(judgements,list) and bool(judgements)
            and all(isinstance(x,dict) and x.get('requiredOutput') and x.get('status')=='correct' and x.get('studentExcerpt') and x.get('reason') for x in judgements)
            and len({x['requiredOutput'] for x in judgements})==len(judgements))
    return (r.get('requiredPaperRepair') is not True and r['actualDay']<=day and r.get('completedWholeRange') is True and r.get('feedbackCompleted') is True
        and r.get('wholeRangeCorrect') is True and checked and bool(r.get('studentOriginalWorkRef')) and bool(r.get('feedbackEvidenceRef')))

def validate_retention_claim(task,day,evidence,j):
    """完整保持只接受最近真实完整正确来源；实际失败/不清/帮助不能被旧通过覆盖。"""
    package=retention_package(task)
    if not complete(j,task['taughtSourceEventId']):raise ValueError('本原问尚未正式完整首教')
    extra=[]
    for rid in package['withinParentPrerequisiteRangeIds']:
        parents=[e['id'] for e in EVENTS.values() if e['kind']=='question' and rid in e.get('rangeIds',[])]
        if len(parents)!=1:raise ValueError('前问范围无唯一当前首教事件')
        if not parent_range_correct(j,rid,parents[0],day):raise ValueError('同父前问最近真实原答尚未完整正确并反馈')
        extra.extend(parents)
    if any(not complete(j,eid) for eid in task['prerequisites']+extra):raise ValueError('本原问前置或同父前问未实际完成')
    records=retention_records(task,j)
    if not records:raise ValueError('缺本原问真实来源')
    source=records[-1][1]
    if any(c.get('taskId')==task['taskId'] and c.get('t4EarlyRetention') for c in j.get('claims',[])):
        touches=retention_touches(task,j,day)
        if touches and fingerprint(touches[-1][1])!=fingerprint(source):raise ValueError('提前保持后有更新的同范围接触，须按最近局部/帮助或原答重核来源')
    if not retention_reconstructed(task,source):
        raise ValueError('最近真实原答尚未全部正确重建，不能回选旧通过')
    help_day=source.get('lastHelpDay',source['actualDay']);help_ref=source.get('helpEvidenceRef',source.get('feedbackEvidenceRef'))
    if type(help_day) is not int or not 1<=help_day<=source['actualDay'] or not help_ref:raise ValueError('最近帮助身份未明')
    if day<=source['actualDay'] or day<=help_day:raise ValueError('完整保持须跨最近真实帮助/反馈自然日')
    if (evidence.get('sourceEvidenceRef')!=source['evidenceRef'] or evidence.get('lastHelpDay')!=help_day
            or evidence.get('helpEvidenceRef')!=help_ref):raise ValueError('保持来源或最近帮助凭据已经变化')
    return dict(sourceEvidenceRef=source['evidenceRef'],sourceFingerprint=fingerprint(source),lastHelpDay=help_day,
        helpEvidenceRef=help_ref,packageSHA256=task['t4PackageSHA256'],evidenceFingerprint=fingerprint(evidence))

def paper_guard_hold(rid,j):
    """保底只保尚未用于必要补救的部分；主块超时扣池但不算补救。"""
    day=resource_day(rid)
    if rid!=PAPER_POOLS.get(day):return 0
    floor=T4_PLAN['protectedRepairMinimums'].get(str(day),0)
    ready=j.get('dayReadiness',{}).get(str(day),{})
    released=(ready.get('t4RepairReserveReleased') is True and bool(ready.get('t4RepairReserveReleaseEvidenceRef'))
        and paper_repair_cleared(day,j) and ready.get('requiredTasksAndFeedbackComplete') is True
        and bool(ready.get('dayEndEvidenceRef')) and not unresolved_started_debt(day,j)
        and not any((c.get('status')=='in_progress' or (c.get('status')=='reserved' and (c.get('continuedAttempt') or c.get('remainingOutputs'))))
            and resource_day(c['resourceId'])<=day for c in active(j)))
    if released:return 0
    actual_repair=sum(spent(c) for c in active(j) if c.get('resourceId')==rid
        and c.get('purpose')=='required-paper-repair')
    return max(0,floor-actual_repair)

def t4_d6_claimed(j):
    return any(c.get('taskId')=='S2-M04' and c.get('t4Retention') and resource_day(c['resourceId'])==6 for c in active(j))

def valid_priority_deferral(route,reason,j):
    """延期保留具体原问债和来源；来源变化后不能继续沿用旧延期。"""
    if (not isinstance(reason,dict) or not isinstance(reason.get('evidenceRef'),str) or not reason['evidenceRef'].strip()
            or not isinstance(reason.get('reason'),str) or not reason['reason'].strip()
            or reason.get('rangeId')!=route['rangeId'] or not isinstance(reason.get('remainingOutputs'),list)
            or not reason['remainingOutputs'] or not all(isinstance(x,str) and x.strip() for x in reason['remainingOutputs'])):return False
    records=retention_records(T4_TASKS[route['taskId']],j)
    if records:
        if reason.get('sourceEvidenceRef')!=records[-1][1]['evidenceRef']:return False
    elif reason.get('sourceNotReady') is not True or reason.get('sourceEvidenceRef')!=reason['evidenceRef']:return False
    if reason.get('returnStatus')=='not-funded':return reason.get('notCompleted') is True
    if reason.get('returnStatus')=='funded':
        return any(c.get('claimId')==reason.get('returnClaimId') and c.get('rangeId')==route['rangeId']
            and c.get('status')=='reserved' and c['minutes']>=route['minutes'] and resource_day(c['resourceId'])>=route['day'] for c in active(j))
    return False

def priority_hold(rid,j,task_id=None):
    """未占的优先保持机会先留完整包；真实无法启用可逐项留证后延期。"""
    day=resource_day(rid);deferred=j.get('dayReadiness',{}).get(str(day),{}).get('t4PriorityDeferrals',{})
    total=0
    for route in T4_PLAN['routes']:
        tid=route['taskId']
        if route['resourceId']!=rid or tid==task_id or tid in rf7_fixed_legacy_tasks():continue
        if early_retention_satisfied(T4_TASKS[tid],day,j):continue
        reason=deferred.get(tid,{})
        if valid_priority_deferral(route,reason,j):continue
        if any(c.get('taskId')==tid and c.get('t4Retention') and c['resourceId']==rid for c in active(j)):continue
        if day==6 and any(c.get('phase')=='forward-whole' and resource_day(c['resourceId'])==6 for c in active(j)):continue
        total+=route['minutes']
    return total


def retention_touches(task,j,day):
    """后续局部检验也算接触；事件自带的原范围不因未抄rangeId而消失。"""
    rows=j.get('actualCompletions',[])+list(j.get('baselineUsage',{}).values())+j.get('submissionHistory',[])
    rows=[r for r in rows if type(r.get('actualDay')) is int and r['actualDay']<=day and r.get('evidenceRef')
        and (r.get('rangeId')==task['rangeId'] or r.get('eventId')==task['taughtSourceEventId']
            or task['rangeId'] in r.get('rangeIds',[]) or task['rangeId'] in EVENTS.get(r.get('eventId'),{}).get('rangeIds',[]))]
    return sorted(enumerate(rows),key=lambda item:(item[1]['actualDay'],item[0]))


def early_retention_ready(task,day,rid,evidence,j):
    """只放白名单，必要讲练和反馈真实结束后才竞争同一账的净余。"""
    r=j.get('dayReadiness',{}).get(str(day),{})
    return (EARLY_RETENTION_RESOURCES.get(task['taskId'],{}).get(day)==rid
        and evidence.get('urgentEarlierCheck') is True and bool(evidence.get('urgentEvidenceRef'))
        and ready_for_extra(day,j) and r.get('requiredTasksAndFeedbackComplete') is True and bool(r.get('dayEndEvidenceRef'))
        and not unresolved_started_debt(day,j) and not any(c.get('status')=='in_progress' for c in active(j))
        and not any(r['actualDay']==day for _,r in retention_touches(task,j,day)))


def early_retention_satisfied(task,day,j):
    """只释放尚未占用的晚日hold；已花早日/晚日资源始终照原账扣。"""
    rows=retention_touches(task,j,day)
    if not rows:return False
    r=rows[-1][1]
    if (r.get('taskId')!=task['taskId'] or r.get('completeRetentionPassed') is not True
            or r.get('t4Retention') is not True or r.get('wholeRangeIndependent') is not True
            or r.get('helpThisAttempt') is not False or not positive(r.get('actualMinutes'))
            or r.get('actualDay',31)>=task['t4PriorityDay'] or not retention_reconstructed(task,r)):
        return False
    return any(c.get('claimId')==r.get('claimId') and c.get('taskId')==task['taskId'] and c.get('rangeId')==task['rangeId']
        and c.get('status')=='committed' and c.get('t4EarlyRetention') is True and c.get('completeRetentionPassed') is True
        and resource_day(c['resourceId'])==r['actualDay'] and practice_attempt(c)==practice_attempt(r)
        and c.get('retentionSource',{}).get('packageSHA256')==task['t4PackageSHA256']
        and EARLY_RETENTION_RESOURCES.get(task['taskId'],{}).get(r['actualDay'])==c['resourceId'] for c in active(j))

def continuation_priority_ready(day,j,claim):
    """自身订正不自阻；其他真实断点和本卷必要补救仍优先于可选保持续做。"""
    ready=j.get('dayReadiness',{}).get(str(day),{})
    if not ready.get('evidenceRef') or ready.get('higherPriorityNeedsChecked') is not True:return False
    other=copy.deepcopy(j);tid=claim['taskId'];aid=practice_attempt(claim)
    for key in ('claims','submissionHistory','partialWork'):
        other[key]=[r for r in other.get(key,[]) if not (r.get('taskId')==tid and practice_attempt(r)==aid)]
    if unresolved_started_debt(day,other):return False
    if day in PAPER_POOLS:
        return (common_preparation_complete(j,day) and paper_submitted(day,j)
            and all(paper_record_complete(j,eid) or complete(j,eid,day) for eid in PAPER_MAIN[day])
            and paper_record_complete(j,f'D{day:02d}-buffer-02')
            and ready.get('requiredPaperRepairComplete') is True and bool(ready.get('requiredPaperRepairEvidenceRef'))
            and paper_repair_cleared(day,j))
    return True

def retention_view(task_id,j):
    """T1/N1最终发送共用：重新核来源、实际容量及保底，不把取卡当通过。"""
    if task_id in ORDINARY_TASKS:return ordinary_view(task_id,j)
    task=T4_TASKS[task_id];retention_package(task)
    claims=[c for c in active(j) if c.get('taskId')==task_id and c.get('t4Retention') and c.get('status') in ('reserved','in_progress')]
    if len(claims)!=1:raise ValueError('完整保持缺唯一实际预留')
    claim=claims[0];day=resource_day(claim['resourceId']);continuing=claim.get('status')=='in_progress' or claim.get('phase')=='resume'
    if check_journal(j):raise ValueError('完整保持真实容量或保底不足')
    if continuing and not continuation_priority_ready(day,j,claim):raise ValueError('完整保持续做前须先处理本卷必要补救或其他真实阻断；自身订正仍保留')
    if not continuing:
        source=validate_retention_claim(task,day,claim['retentionEvidence'],j)
        if source!=claim['retentionSource']:raise ValueError('完整保持来源已变化')
        without=copy.deepcopy(j);without['claims']=[c for c in without['claims'] if c.get('claimId')!=claim['claimId']]
        if day<task['t4PriorityDay'] and not early_retention_ready(task,day,claim['resourceId'],claim['retentionEvidence'],without):raise ValueError('提前完整保持白名单或真实日末解除条件已变化')
        if available_for_training(claim['resourceId'],without,task_id)<claim['minutes'] or not ready_for_extra(day,j):raise ValueError('发送前足额完整槽已变化')
    return dict(teacherOnly=True,continuationOnly=continuing,notNewIndependentAttempt=continuing,
        studentPayload=dict(questionIds=[task['parentId']],phase='resume' if continuing else 'independent',text=student_text(task),
          request=task['studentRequest'],s2TaskId=task_id,s2ClaimId=claim['claimId'],
          s2EvidenceFingerprint=claim['retentionSource']['evidenceFingerprint']),
        requiredOutputs=retention_package(task)['requiredOutputs'],teacherAnswerAfterSubmission=task['teacherAnswer'],teacherPackage=task['t4PriorityPackage'])


def ordinary_outputs(task):
    # 复用现有完整原问范围，不从核答或解法检查点另造学生要求。
    return [task['completeRequiredOutputs']]


def ordinary_request(task):
    return task['studentRequest']+'\n本次原问全部要求：'+task['completeRequiredOutputs']


def ordinary_reconstructed(task,record):
    return (record.get('requiredPaperRepair') is not True and record.get('completedWholeRange') is True and record.get('feedbackCompleted') is True
        and bool(record.get('studentOriginalWorkRef')) and bool(record.get('feedbackEvidenceRef'))
        and record.get('allOriginalRequirementsAccountedFor') is True
        and record.get('allAttemptHelpAccountedFor') is True and isinstance(record.get('helpThisAttempt'),bool)
        and retention_correct(dict(requiredOutputs=ordinary_outputs(task)),record))


def validate_ordinary_claim(task,day,evidence,j):
    """普通原问也核最近真实来源；证据表的口头完成不能替代原答和反馈。"""
    if not complete(j,task['taughtSourceEventId']):raise ValueError('本原问尚未正式完整首教')
    if any(not complete(j,eid) for eid in task['prerequisites']):raise ValueError('本原问真实前置未完成')
    for rid in task.get('withinParentPrerequisiteRangeIds',[]):
        parents=[e['id'] for e in EVENTS.values() if e['kind']=='question' and rid in e.get('rangeIds',[])]
        if len(parents)!=1 or not parent_range_correct(j,rid,parents[0],day):raise ValueError('同父前问尚未真实完整正确并反馈')
    rows=retention_records(task,j)
    if not rows:raise ValueError('缺本原问最近真实来源')
    source=rows[-1][1]
    if source.get('ordinaryRetention') or source.get('taskId')==task['taskId']:
        correct=ordinary_reconstructed(task,source)
    else:
        correct=parent_range_correct(j,task['rangeId'],task['taughtSourceEventId'],day)
    if not correct:raise ValueError('最近真实原答尚未完整正确重建，不能回选旧通过')
    help_day=source.get('lastHelpDay',source['actualDay']);help_ref=source.get('helpEvidenceRef',source.get('feedbackEvidenceRef'))
    # 完整反馈同样算最近接触，不能以更早帮助日期放过当日重做。
    feedback_day=source.get('feedbackDay',source['actualDay'])
    if type(feedback_day) is not int or feedback_day!=source['actualDay']:raise ValueError('来源反馈日不明')
    if type(help_day) is not int or not 1<=help_day<=source['actualDay'] or not help_ref:raise ValueError('最近帮助身份未明')
    if feedback_day>=help_day:help_day,help_ref=feedback_day,source.get('feedbackEvidenceRef')
    if day<=source['actualDay'] or day<=help_day:raise ValueError('普通完整撤提示须跨最近真实帮助/反馈自然日')
    taught=[r for _,r in rows if r.get('eventId')==task['taughtSourceEventId']]
    if (not taught or evidence.get('lastTaughtDay')!=taught[-1]['actualDay']
            or evidence.get('sourceEvidenceRef')!=source['evidenceRef'] or evidence.get('lastHelpDay')!=help_day
            or evidence.get('helpEvidenceRef')!=help_ref):raise ValueError('普通保持来源或最近帮助凭据已经变化')
    return dict(sourceEvidenceRef=source['evidenceRef'],sourceFingerprint=fingerprint(source),lastHelpDay=help_day,
        helpEvidenceRef=help_ref,evidenceFingerprint=fingerprint(evidence),
        cleanSHA256=hashlib.sha256((ROOT/task['cleanQuestion']).read_bytes()).hexdigest(),
        answerSHA256=hashlib.sha256((ROOT/task['teacherAnswer']).read_bytes()).hexdigest())


def ordinary_view(task_id,j):
    task=ORDINARY_TASKS[task_id]
    claims=[c for c in active(j) if c.get('taskId')==task_id and c.get('status') in ('reserved','in_progress')]
    if len(claims)!=1:raise ValueError('普通完整原问缺唯一实际预留')
    c=claims[0]
    if not c.get('ordinaryRetention') or not c.get('claimId') or not c.get('attemptId'):raise ValueError('旧普通预留须先安全接续，不能授新独立保持')
    day=resource_day(c['resourceId']);continuing=bool(c.get('continuedAttempt') or c.get('status')=='in_progress' or c.get('phase')=='resume')
    if check_journal(j):raise ValueError('普通原问真实容量或保底已变化')
    source=c['retentionSource']
    if (hashlib.sha256((ROOT/task['cleanQuestion']).read_bytes()).hexdigest()!=source['cleanSHA256']
            or hashlib.sha256((ROOT/task['teacherAnswer']).read_bytes()).hexdigest()!=source['answerSHA256']):raise ValueError('普通原问题面或核答已变化，先核原源')
    if continuing:
        if not c.get('remainingOutputs') or not continuation_priority_ready(day,j,c):raise ValueError('普通续做缺真实剩余或更高优先欠账未处理')
    else:
        if validate_ordinary_claim(task,day,c['retentionEvidence'],j)!=source:raise ValueError('普通原问最近来源已经变化')
        without=copy.deepcopy(j);without['claims']=[x for x in without['claims'] if x.get('claimId')!=c['claimId']]
        if (available_for_training(c['resourceId'],without,task_id)<c['minutes'] or not ready_for_extra(day,j)
                or unresolved_started_debt(day,j) or any(x.get('status')=='in_progress' for x in active(j))):raise ValueError('普通原问发送前足额完整槽或真实前置已变化')
    return dict(teacherOnly=True,continuationOnly=continuing,notNewIndependentAttempt=continuing,
        remainingOutputs=copy.deepcopy(c.get('remainingOutputs',[])),lastEstablishedStep=c.get('lastEstablishedStep',''),
        studentPayload=dict(questionIds=[task['parentId']],phase='resume' if continuing else 'independent',text=student_text(task),
            request=ordinary_request(task),s2TaskId=task_id,s2ClaimId=c['claimId'],s2EvidenceFingerprint=source['evidenceFingerprint']),
        requiredOutputs=ordinary_outputs(task),teacherAnswerAfterSubmission=task['teacherAnswer'])

def common_preparation_complete(j,day):
    event=EVENTS.get(COMMON_PREPARATION,{})
    if event.get('kind')!='exam_setup' or event.get('operationalTaskId')!='COMMON-EXAM-READINESS':return False
    return any(r.get('eventId')==COMMON_PREPARATION and type(r.get('actualDay')) is int
        and 1<=r['actualDay']<=day and number(r.get('actualMinutes')) and r['actualMinutes']>=event['minutes']
        and r.get('completedWholeRange') is True and r.get('feedbackCompleted') is True
        and r.get('allRequiredOutputsChecked') is True and bool(r.get('evidenceRef')) and bool(r.get('feedbackEvidenceRef'))
        for r in j.get('actualCompletions',[]))

def paper_start_ready(day,j):
    if day not in PAPER_DAYS:return False
    opening=next(e['id'] for e in LEDGER['events'] if e['day']==day and e['kind']=='opening')
    return common_preparation_complete(j,day) and paper_record_complete(j,opening)

def validate_common_preparation(j,event,record):
    """公共20只嵌入本次开场累计一次；不新造20资源、不触碰保护卷。"""
    old=j.get('paperMainUsage',{}).get(event['id'],{})
    trace=record.get('commonPreparation');old_trace=old.get('commonPreparation')
    if old_trace and trace!=old_trace:raise ValueError('已发生的公共准备trace不可删除或改写；开场累计更新须保留同一trace')
    if trace is None:return None
    if not isinstance(trace,dict):raise ValueError('公共准备trace须为完整字段对象')
    if event['kind']!='opening' or event['day'] not in PAPER_POOLS:raise ValueError('公共准备只可嵌入三纸卷日开场')
    if j.get('dayReadiness',{}).get(str(event['day']),{}).get('windowMinutes')!=300:raise ValueError('本新增公共准备接续仅适用三纸卷真实5小时分支；短窗仍保225及具体欠账')
    prep=EVENTS.get(COMMON_PREPARATION,{})
    if (prep.get('kind')!='exam_setup' or trace.get('eventId')!=COMMON_PREPARATION or trace.get('actualDay')!=event['day']
            or not number(trace.get('actualMinutes')) or trace['actualMinutes']<prep['minutes']):
        raise ValueError('公共准备须同一D01-exam_setup-01、同日真实有限分钟且至少原20分钟')
    if record['actualMinutes']<event['minutes']+trace['actualMinutes']:raise ValueError('开场累计须含原5分钟加真实公共准备20分钟')
    if not all(trace.get(k) is True for k in ('completedWholeRange','feedbackCompleted','allRequiredOutputsChecked')) or not trace.get('evidenceRef') or not trace.get('feedbackEvidenceRef') or trace.get('timingBasis') not in ('timer','learner_report'):
        raise ValueError('公共准备须完整完成、全部输出及反馈的真实计时凭据')
    if not trace.get('materialEvidenceRef') or trace.get('materialKind') not in ('blank','already-public'):raise ValueError('公共演练只用空白或已经公开的材料并保留凭据')
    if trace['materialKind']=='already-public':
        idx=read(OUT/'训练执行索引.json')
        public_paths={member['cleanQuestion'] for t in idx['types'] for member in t['sequence'] if not member['protected']}
        if trace.get('materialPath') not in public_paths or not trace.get('materialExposureEvidenceRef') or not (ROOT/trace['materialPath']).is_file():
            raise ValueError('已公开页须现行非保护净题及真实已展示凭据，不取预留卷')
    existing=[r for r in j.get('actualCompletions',[]) if r.get('eventId')==COMMON_PREPARATION]
    if any(r.get('sourceOpeningEventId')!=event['id'] for r in existing) and common_preparation_complete(j,event['day']):raise ValueError('公共准备已经真实完成，不在另一整卷日重复收20分钟')
    return copy.deepcopy(trace)

def paper_overrun(day,j):
    """主块与新增恢复只扣超时；整卷提前停笔绝不释放180分钟节余。"""
    return sum(max(0,r['actualMinutes']-EVENTS[eid]['minutes'])
        for eid,r in j.get('paperMainUsage',{}).items()
        if eid in EVENTS and EVENTS[eid]['day']==day and positive(r.get('actualMinutes')))

def paper_record_complete(j,eid):
    r=j.get('paperMainUsage',{}).get(eid,{})
    return (r.get('completedWholeRange') is True and r.get('feedbackCompleted') is True
        and positive(r.get('actualMinutes')) and bool(r.get('evidenceRef'))
        and (EVENTS.get(eid,{}).get('kind')!='paper' or standard_paper_record(r)))

def standard_paper_record(r):
    """180连续独立只能来自单次实际过程，不能由隔时片段相加。"""
    return (r.get('continuousIndependent') is True and r.get('independentMinutes')==180
        and r.get('interruptions')==[] and bool(r.get('continuousEvidenceRef'))
        and r.get('submitted') is True and bool(r.get('submissionEvidenceRef'))
        and r.get('completionScope')!='nonstandard-after-interruption-continuation-only')

def paper_submitted(day,j):
    eid=next(e['id'] for e in LEDGER['events'] if e['day']==day and e['kind']=='paper')
    records=[j.get('paperMainUsage',{}).get(eid,{})]+[r for r in j.get('submissionHistory',[]) if r.get('eventId')==eid]
    return any(r.get('submitted') is True and r.get('submissionEvidenceRef') for r in records)

def paper_optional_ready(day,j):
    if day not in PAPER_POOLS:return True
    r=j.get('dayReadiness',{}).get(str(day),{})
    recovery=f'D{day:02d}-buffer-02'
    return (ready_for_extra(day,j) and common_preparation_complete(j,day) and not unresolved_started_debt(day,j)
        and all(paper_record_complete(j,eid) or complete(j,eid,day) for eid in PAPER_MAIN[day])
        and paper_submitted(day,j) and paper_record_complete(j,recovery)
        and r.get('requiredPaperRepairComplete') is True and bool(r.get('requiredPaperRepairEvidenceRef'))
        and paper_repair_cleared(day,j)
        and not any(c.get('status') in ('reserved','in_progress') and c['resourceId']==PAPER_POOLS[day]
            and c.get('purpose') in ('baseline-resume','required-paper-repair') for c in active(j)))

def unresolved_started_debt(day,j):
    """查实有断点；无欠账口头标志不能覆盖已开始未完、且没有足额真实返回的任务。"""
    records=list(j.get('baselineUsage',{}).items())+list(j.get('paperMainUsage',{}).items())
    records += [(r.get('eventId',r.get('taskId')),r) for r in j.get('partialWork',[])]
    for eid,r in records:
        if not eid or r.get('actualDay',31)>day or not positive(r.get('actualMinutes')):continue
        if r.get('completedWholeRange') is True and r.get('feedbackCompleted') is True:continue
        if complete(j,eid):continue
        need=r.get('remainingMinutesEstimate')
        funded=positive(need) and any(c.get('originEventId',c.get('taskId'))==eid
            and c.get('status')=='reserved' and resource_day(c['resourceId'])>=day
            and c['minutes']>=need and c.get('resumeEvidenceRef') for c in active(j))
        if not funded:return True
    # 新式自编实际错/漏/不清不能被旧noBlockingDebt口头标志覆盖。
    # 明确缺口须同attempt正确重建才解；legacy缺字段保持未知，不推断为错。
    outstanding={};bank=None
    for r in j.get('submissionHistory',[]):
        if (not r.get('canonicalQuestionId') or r.get('actualDay',31)>day
                or not positive(r.get('actualMinutes')) or not r.get('evidenceRef')):continue
        key=(r['canonicalQuestionId'],practice_attempt(r))
        judgements=r.get('outputJudgements',[])
        explicit_problem=(r.get('wholeRangeCorrect') is False or r.get('allOriginalRequirementsAccountedFor') is False
            or (isinstance(judgements,list) and any(isinstance(x,dict) and isinstance(x.get('status'),str)
                and bool(x['status']) and x['status']!='correct' for x in judgements)))
        if explicit_problem:outstanding[key]=True
        elif outstanding.get(key):
            if bank is None:bank={t['taskId']:t for t in read(OUT/'T1专项训练/任务索引.json')['tasks']}
            task=bank.get(r['canonicalQuestionId'])
            rebuilt=(task and r.get('completedWholeRange') is True and r.get('feedbackCompleted') is True
                and r.get('studentOriginalWorkRef') and r.get('feedbackEvidenceRef')
                and r.get('allOriginalRequirementsAccountedFor') is True and practice_correct(task,r))
            if rebuilt:outstanding[key]=False
    t4_outstanding={}
    for r in j.get('submissionHistory',[]):
        if not r.get('t4Retention') or r.get('actualDay',31)>day:continue
        tid=r.get('taskId');task=T4_TASKS.get(tid)
        if not task:continue
        if not positive(r.get('actualMinutes')) or not r.get('evidenceRef'):continue
        t4_outstanding[tid]=not retention_reconstructed(task,r)
    ordinary_outstanding={}
    for r in j.get('submissionHistory',[]):
        task=ORDINARY_TASKS.get(r.get('taskId'))
        if not task or r.get('actualDay',31)>day or not positive(r.get('actualMinutes')) or not r.get('evidenceRef'):continue
        ordinary_outstanding[(task['taskId'],practice_attempt(r))]=not ordinary_reconstructed(task,r)
    repair_outstanding={}
    for r in j.get('submissionHistory',[]):
        if not r.get('requiredPaperRepair') or r.get('actualDay',31)>day or not positive(r.get('actualMinutes')) or not r.get('evidenceRef'):continue
        c=next((c for c in j.get('claims',[]) if c.get('claimId')==r.get('claimId') and c.get('taskId')==r.get('taskId')),None)
        repair_outstanding[(r.get('taskId'),practice_attempt(r))]=not (c and paper_repair_reconstructed(c,r))
    event_ids={r.get('eventId') for r in j.get('actualCompletions',[])+j.get('submissionHistory',[])+j.get('baselineUsageHistory',[])} | set(j.get('baselineUsage',{}))
    event_debt=any(eid in EVENTS and baseline_event(eid) and event_unresolved(j,eid,day) for eid in event_ids)
    return any(outstanding.values()) or any(t4_outstanding.values()) or any(ordinary_outstanding.values()) or any(repair_outstanding.values()) or event_debt


def paper_repair_reconstructed(claim,record):
    """只证明本次明确修复范围已正确重建；不能替代整个原问的掌握证据。"""
    outputs=claim.get('repairRequiredOutputs',claim.get('remainingOutputs',[]))
    judgements=record.get('outputJudgements')
    return (isinstance(outputs,list) and bool(outputs) and all(isinstance(o,str) and o.strip() for o in outputs)
        and len(set(outputs))==len(outputs) and record.get('completedRequestedRepair',record.get('completedWholeRange')) is True
        and record.get('feedbackCompleted') is True and bool(record.get('studentOriginalWorkRef')) and bool(record.get('feedbackEvidenceRef'))
        and record.get('allRequiredOutputsChecked') is True and record.get('wholeRangeCorrect') is True
        and isinstance(judgements,list) and len(judgements)==len(outputs)
        and {x.get('requiredOutput') for x in judgements if isinstance(x,dict)}==set(outputs)
        and all(isinstance(x,dict) and x.get('status')=='correct' and x.get('studentExcerpt') and x.get('reason') for x in judgements))

def paper_repair_cleared(day,j):
    """逐项补救审阅绑定实际答卷；单一日末/无欠账布尔不放行。"""
    eid=next(e['id'] for e in LEDGER['events'] if e['day']==day and e['kind']=='paper')
    r=j.get('dayReadiness',{}).get(str(day),{}).get('requiredPaperRepairReview',{})
    records=[j.get('paperMainUsage',{}).get(eid,{})]+[x for x in j.get('submissionHistory',[]) if x.get('eventId')==eid]
    if r.get('sourcePaperEventId')!=eid or not r.get('reviewEvidenceRef') or not isinstance(r.get('requiredItems'),list):return False
    if not any(x.get('submitted') is True and x.get('submissionEvidenceRef')==r.get('submissionEvidenceRef') for x in records):return False
    known_unattempted={rid for x in records for rid in x.get('unattemptedRangeIds',[])}
    if not known_unattempted.issubset({x.get('rangeId') for x in r['requiredItems']}):return False
    latest_repairs={}
    for x in j.get('submissionHistory',[]):
        if not x.get('requiredPaperRepair') or not positive(x.get('actualMinutes')) or not x.get('evidenceRef'):continue
        claim=next((c for c in j.get('claims',[]) if c.get('claimId')==x.get('claimId') and c.get('taskId')==x.get('taskId') and c.get('sourceEventId')==eid),None)
        if claim:latest_repairs[(x.get('taskId'),practice_attempt(x))]=(claim,x)
    if any(not paper_repair_reconstructed(c,x) for c,x in latest_repairs.values()):return False
    if not r['requiredItems']:return r.get('noRequiredRepairNeeded') is True
    for item in r['requiredItems']:
        if not item.get('rangeId') or not item.get('evidenceRef'):return False
        rows=[x for x in j.get('submissionHistory',[]) if x.get('taskId')==item.get('claimTaskId') and x.get('rangeId')==item['rangeId']
            and positive(x.get('actualMinutes')) and x.get('evidenceRef') and type(x.get('actualDay')) is int]
        if not rows:return False
        latest=max(enumerate(rows),key=lambda row:(row[1]['actualDay'],row[0]))[1]
        claim=next((c for c in j.get('claims',[]) if c.get('claimId')==latest.get('claimId')
            and c.get('taskId')==item.get('claimTaskId') and c.get('purpose')=='required-paper-repair'),None)
        if latest.get('evidenceRef')!=item['evidenceRef'] or not claim or not paper_repair_reconstructed(claim,latest):return False
    return True

def record_paper_main(j,record):
    """仅记录原主块/隔时恢复的实际发生；后续续做由同一占用账记录，不重复计时。"""
    eid=record.get('eventId');e=EVENTS.get(eid)
    if not e or e['day'] not in PAPER_POOLS or eid not in PAPER_MAIN[e['day']]+[f'D{e["day"]:02d}-buffer-02']:
        raise ValueError('只接受当前整卷日原主块或新增恢复事件')
    if record.get('actualDay')!=e['day'] or not positive(record.get('actualMinutes')) or not record.get('evidenceRef'):
        raise ValueError('缺同日真实用时及定位凭据')
    if record.get('timingBasis') not in ('timer','learner_report'):raise ValueError('须真实计时或学习者自报')
    common_trace=validate_common_preparation(j,e,record)
    if any(c.get('originEventId',c.get('taskId'))==eid for c in active(j)):raise ValueError('已转占槽续做；后续只用record，不重复主块计时')
    whole=record.get('completedWholeRange') is True and record.get('feedbackCompleted') is True
    if whole and (not record.get('allRequiredOutputsChecked') or not record.get('feedbackEvidenceRef')):raise ValueError('结束须核完整输出与反馈')
    if not whole and (not record.get('remainingOutputs') or not positive(record.get('remainingMinutesEstimate'))):raise ValueError('未完须保存具体剩余及完整续做估时')
    if e['kind']=='paper':
        if type(record.get('continuousIndependent')) is not bool or not isinstance(record.get('interruptions'),list) or not number(record.get('independentMinutes')) or record['independentMinutes']>min(180,record['actualMinutes']):
            raise ValueError('整卷须明确连续独立身份、独立分钟和真实中断列表')
        if record['continuousIndependent'] and (record['independentMinutes']!=180 or record['interruptions'] or not record.get('continuousEvidenceRef')):
            raise ValueError('标准整卷须单次180连续独立、无中断及可定位凭据')
        if record['continuousIndependent'] and not paper_start_ready(e['day'],j):raise ValueError('原卷启动前须公共准备真实完成及本日开场结束；不能以计划或累计5分钟替代')
        if not record['continuousIndependent'] and not record.get('nonstandardReason'):raise ValueError('中断或非标准整卷须保存具体非标准原因')
        if whole and (record.get('submitted') is not True or not record.get('submissionEvidenceRef')):raise ValueError('整卷结束须真实交卷；非标准交卷不授180连续完成')
    if e['kind']=='paper' and record['actualMinutes']>180 and (record.get('independentMinutes')!=180
            or record.get('outOfTimeMinutes')!=record['actualMinutes']-180 or not record.get('outOfTimeEvidenceRef')):
        raise ValueError('原卷超过180的真实用时须分列超时分钟及凭据，不得计为独立卷')
    if whole and e['kind']=='buffer' and record['actualMinutes']<e['minutes']:raise ValueError('必要恢复不能缩减')
    old=j.get('paperMainUsage',{}).get(eid,{})
    if record['actualMinutes']<old.get('actualMinutes',0):raise ValueError('累计真实用时不能倒退')
    if e['kind']=='paper' and record.get('continuousIndependent') is True and (old.get('interruptions')
            or (old.get('submitted') is True and old.get('continuousIndependent') is False)):
        raise ValueError('已发生中断或已提交非标准卷，不能重写为单次连续标准卷')
    result=copy.deepcopy(j);saved=copy.deepcopy(record)
    if e['kind']=='paper':
        if not isinstance(record.get('unattemptedRangeIds',[]),list) or not set(record.get('unattemptedRangeIds',[])).issubset(e['rangeIds']):raise ValueError('未答范围须来自本卷完整原范围')
        saved['completionScope']='paper-timing-and-submission-only'
        saved['notRangeMasteryEvidence']=True
        saved['standardPaperCompleted']=whole and standard_paper_record(saved)
    result.setdefault('paperMainUsage',{})[eid]=saved
    if common_trace is not None:
        result['actualCompletions']=[r for r in result.get('actualCompletions',[]) if r.get('eventId')!=COMMON_PREPARATION]
        result['actualCompletions'].append(dict(common_trace,origin='paper-opening-common-preparation',sourceOpeningEventId=eid))
    result['capacityAlerts']=check_journal(result)
    return result

def active(j): return [c for c in j.get('claims',[]) if c.get('status') in ('reserved','in_progress','partial_closed','committed')]
def spent(c):
    if c.get('status') in ('committed','partial_closed'):return c.get('actualMinutes',c['minutes'])
    return max(c['minutes'],c.get('actualMinutes',0))

def is_baseline_settlement(c):
    return (c.get('accountingOnly') or c.get('purpose')=='baseline-overrun-settlement'
            or str(c.get('taskId','')).startswith('SETTLE-') or 'baselineRecordFingerprint' in c)


def baseline_settlements(j):
    """只认原发生日池对原位超额的实际结算；结算不是教学/作答记录。"""
    groups={};errors=[];paid={}
    for c in j.get('claims',[]):
        if not is_baseline_settlement(c):continue
        eid=c.get('originEventId');e=EVENTS.get(eid,{})
        current=j.get('baselineUsage',{}).get(eid,{})
        records=[current]+[r for r in j.get('baselineUsageHistory',[]) if r.get('eventId')==eid]
        snapshots=[r for r in records if fingerprint(r)==c.get('baselineRecordFingerprint')]
        snapshot=snapshots[0] if snapshots else {}
        start,end=c.get('settledFromMinutes'),c.get('settledThroughMinutes')
        day=c.get('actualDay');rid=c.get('resourceId');cost=c.get('actualMinutes')
        valid=(c.get('accountingOnly') is True and c.get('purpose')=='baseline-overrun-settlement'
            and c.get('status')=='committed' and c.get('phase')=='accounting'
            and baseline_event(eid) and (e.get('day') not in PAPER_DAYS or rf7_full_retest(eid))
            and type(day) is int and day==e.get('day')==current.get('actualDay')==snapshot.get('actualDay')
            and rid in FIXED and (FIXED[rid]['kind']=='repair' or (rf7_full_retest(eid) and rid==PAPER_POOLS.get(day))) and FIXED[rid]['day']==day
            and snapshot.get('evidenceRef') and snapshot.get('evidenceRef')==c.get('baselineEvidenceRef')
            and snapshot.get('timingBasis') in ('timer','learner_report')
            and positive(snapshot.get('actualMinutes')) and snapshot['actualMinutes']==c.get('baselineActualMinutes')
            and number(start) and positive(end) and end>start and positive(cost)
            and c.get('minutes')==cost==end-start and end==max(0,snapshot['actualMinutes']-e.get('minutes',0))
            and c.get('evidenceRef') and c.get('claimId') and c.get('settlementEvidenceRef')
            and not any(c.get(k) for k in ('completedWholeRange','feedbackCompleted','wholeRangeCorrect','wholeRangeIndependent',
                'retentionPassed','completeRetentionPassed','transferPassed','stageCompleted','conceptStageEvidence')))
        if not valid:
            errors.append('原位超时结算身份/原记录/分钟不符:'+str(eid));continue
        groups.setdefault(eid,[]).append(c)
    for eid,claims in groups.items():
        upto=0;valid=True
        for c in sorted(claims,key=lambda x:(x['settledFromMinutes'],x['settledThroughMinutes'])):
            if c['settledFromMinutes']!=upto:valid=False
            upto=c['settledThroughMinutes']
        current=j.get('baselineUsage',{}).get(eid,{})
        if not positive(current.get('actualMinutes')) or upto>max(0,current['actualMinutes']-EVENTS[eid]['minutes']):valid=False
        if not valid:errors.append('原位超时结算重复、缺段或超额:'+eid)
        else:paid[eid]=upto
    return paid,errors


def settle_baseline_overrun(j,eid,evidence_ref):
    """在副本上把尚未支付的超额一次绑定原发生日repair；不借未来分钟。"""
    paid,errors=baseline_settlements(j)
    if errors:raise ValueError(errors)
    event=EVENTS.get(eid,{});record=j.get('baselineUsage',{}).get(eid,{})
    if (not baseline_event(eid) or (event.get('day') in PAPER_DAYS and not rf7_full_retest(eid))
            or record.get('actualDay')!=event.get('day') or not positive(record.get('actualMinutes'))
            or not record.get('evidenceRef') or record.get('timingBasis') not in ('timer','learner_report')):
        raise ValueError('原位超时没有原发生日真实累计记录')
    overrun=max(0,record['actualMinutes']-event['minutes']);start=paid.get(eid,0);need=overrun-start
    result=copy.deepcopy(j)
    if need<=0:return result
    day=record['actualDay'];pools=[i for i,e in FIXED.items() if e['day']==day and (e['kind']=='repair' or (rf7_full_retest(eid) and i==PAPER_POOLS.get(day)))]
    ready=j.get('dayReadiness',{}).get(str(day),{})
    if (len(pools)!=1 or not ready.get('evidenceRef') or ready.get('higherPriorityNeedsChecked') is not True
            or remaining(pools[0],j)<need):raise ValueError('原发生日补救池不足以结算真实超时')
    if current_short_window(day,j) is not None and not short_repair_eligible(eid,pools[0],j):
        raise ValueError('短窗超时源不在已选完整前缀或真实前置未完成')
    cid=uuid.uuid4().hex
    result.setdefault('claims',[]).append(dict(taskId='SETTLE-'+eid+'-'+cid,originEventId=eid,
        claimId=cid,phase='accounting',purpose='baseline-overrun-settlement',accountingOnly=True,
        resourceId=pools[0],minutes=need,actualMinutes=need,status='committed',actualDay=day,
        evidenceRef=record['evidenceRef'],baselineEvidenceRef=record['evidenceRef'],
        baselineActualMinutes=record['actualMinutes'],baselineRecordFingerprint=fingerprint(record),
        settledFromMinutes=start,settledThroughMinutes=overrun,settlementEvidenceRef=evidence_ref,
        notLearningFact=True))
    return result

def baseline_time_summary(eid,j):
    """原位封存段加真正续做段；结算额只是原位段内部归属，不再相加。"""
    original=j.get('baselineUsage',{}).get(eid,{})
    baseline_minutes=original.get('actualMinutes',0)
    continuation=sum(c['actualMinutes'] for c in active(j) if not is_baseline_settlement(c)
        and c.get('originEventId',c.get('taskId'))==eid and c.get('purpose')=='baseline-resume'
        and positive(c.get('actualMinutes')))
    paid,_=baseline_settlements(j)
    return dict(baselineSegmentMinutes=baseline_minutes,continuationActualMinutes=continuation,
                totalActualMinutes=baseline_minutes+continuation,settlementAlreadyInsideBaselineMinutes=paid.get(eid,0))

def event_records(j,eid,through_day=None):
    """事件发生与最新资格共用原证据；原位历史、占槽提交都保留。"""
    rows=j.get('baselineUsageHistory',[])+j.get('actualCompletions',[])
    rows += [dict(r,eventId=key) for key,r in j.get('baselineUsage',{}).items()]
    rows += j.get('submissionHistory',[])
    rows=[r for r in rows if r.get('eventId')==eid and not r.get('requiredPaperRepair') and not is_baseline_settlement(r)
        and type(r.get('actualDay')) is int and (through_day is None or r['actualDay']<=through_day)
        and positive(r.get('actualMinutes')) and isinstance(r.get('evidenceRef'),str) and r['evidenceRef'].strip()]
    return [r for _,r in sorted(enumerate(rows),key=lambda item:(item[1]['actualDay'],item[0]))]


def explicit_event_problem(r):
    judgements=r.get('outputJudgements')
    return (any(r.get(k) is False for k in ('wholeRangeCorrect','allOriginalRequirementsAccountedFor','allRequiredOutputsChecked'))
        or (isinstance(judgements,list) and any(isinstance(x,dict) and isinstance(x.get('status'),str)
            and x['status'] and x['status']!='correct' for x in judgements)))


def concept_completion_checked(eid, record, strict=False):
    """分段概念的完成必须包含全部接手、反馈及必教续讲；不以总通过标记替代。

    仅核当前来源及证据结构；原答、反馈和实际讲授真实性仍由教师亲核。
    未纳入T3分段的概念/桥接保持原契约，不能以本门扩大已验范围。
    """
    if rf7_full_retest(eid):return rf7_execution().validate_record(eid,record,strict=strict)
    if EVENTS.get(eid, {}).get('kind') != 'concept':return True
    try:
        mapping=read(ROOT/'资料/教学备课母本/分阶段课堂/T3概念分段映射.json')
        if not any(x['eventId']==eid for x in mapping['events']):return True
        spec=importlib.util.spec_from_file_location('s2_current_concept',ROOT/'方案/课堂执行/T3概念课堂.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        module.ROOT=ROOT
        return module.validate_event_completion(eid,record.get('conceptStageEvidence')) is True
    except (ValueError,KeyError,TypeError,OSError) as exc:
        if strict:raise ValueError('概念完整结束缺当前全阶段或必教续讲证据：'+eid+'；'+str(exc)) from exc
        return False


def event_correctly_rebuilt(r):
    if (r.get('completedWholeRange') is not True or r.get('feedbackCompleted') is not True
            or r.get('wholeRangeCorrect') is not True or explicit_event_problem(r)
            or not all(isinstance(r.get(k),str) and r[k].strip() for k in ('studentOriginalWorkRef','feedbackEvidenceRef'))
            or not (r.get('allOriginalRequirementsAccountedFor') is True or r.get('allRequiredOutputsChecked') is True)):return False
    judgements=r.get('outputJudgements')
    eid=r.get('eventId');event=EVENTS.get(eid,{})
    if judgements is None:return event.get('kind') in ('concept','bridge') and concept_completion_checked(eid,r)
    valid=(isinstance(judgements,list) and bool(judgements)
        and all(isinstance(x,dict) and x.get('requiredOutput') and x.get('status')=='correct' and x.get('studentExcerpt') and x.get('reason') for x in judgements)
        and len({x['requiredOutput'] for x in judgements})==len(judgements))
    if not valid:return False
    if rf7_full_retest(eid):return rf7_execution().validate_record(eid,r)
    if event.get('kind')!='question':return event.get('kind') in ('concept','bridge') and concept_completion_checked(eid,r)
    ranges=event.get('rangeIds',[])
    if len(ranges)!=1 or ranges[0] not in CURRENT_RANGE_OUTPUTS or r.get('rangeId',ranges[0])!=ranges[0]:return False
    # 同一完整原问允许现行源的整句所求，以及真实T1五包卡已审的细项粒度。
    variants=[CURRENT_RANGE_OUTPUTS[ranges[0]]]
    variants.extend(retention_package(t)['requiredOutputs'] for t in T4_TASKS.values()
        if t['taughtSourceEventId']==eid and t['rangeId']==ranges[0])
    actual=[x['requiredOutput'] for x in judgements]
    return any(len(actual)==len(required if isinstance(required,list) else [required])
        and set(actual)==set(required if isinstance(required,list) else [required])
        and ('requiredOutputsFromSource' not in r or r['requiredOutputsFromSource']==required) for required in variants)


def event_unresolved(j,eid,through_day=None):
    debt=False
    for r in event_records(j,eid,through_day):
        if explicit_event_problem(r):debt=True
        elif debt and event_correctly_rebuilt(r):debt=False
    return debt


def occurred_complete(j,eid,day=None):
    """只供原位去重/预算和实际发生显示；后续错答不撤销已发生的整段教学。"""
    if EVENTS.get(eid,{}).get('kind')=='paper':
        r=j.get('paperMainUsage',{}).get(eid,{})
        return paper_record_complete(j,eid) and (day is None or r.get('actualDay')==day)
    return any((day is None or x.get('actualDay')==day)
        and x.get('completedWholeRange') is True and x.get('feedbackCompleted') is True
        and concept_completion_checked(eid,x)
        for x in event_records(j,eid))


def complete(j,eid,day=None):
    """当前前置资格：无明确失败的legacy保原口径；已知错须最新真实正确重建。"""
    if EVENTS.get(eid,{}).get('kind')=='paper':return occurred_complete(j,eid,day)
    rows=event_records(j,eid)
    return bool(rows and not event_unresolved(j,eid) and (day is None or rows[-1]['actualDay']==day)
        and rows[-1].get('completedWholeRange') is True and rows[-1].get('feedbackCompleted') is True
        and concept_completion_checked(eid,rows[-1]))

def early(j,eid): return occurred_complete(j,eid,MOVES[eid]['toDay'])
def first_pair(j): return all(early(j,eid) for eid in ('D08-question-02','D11-question-05'))

def baseline(day,j):
    # 原位只减去已经实际完整做过的原问；预留/开始不算完成。
    removed=sum(m['minutes'] for eid,m in MOVES.items() if m['fromDay']==day and early(j,eid)
                and (eid!='D22-question-09' or first_pair(j)))
    return BASE[day]-removed

def baseline_delta(day,j):
    """只释放当日已完整做完且已核答的真实节余；未做/试课/前移不释放。

    未完成任务超过原预算时仍保留超时；不能因未完成而把超时藏起来。
    此值只进入同一个 headroom 资源，不另造可重复花的节余账。
    """
    delta=0;paid,_=baseline_settlements(j)
    for eid,r in j.get('baselineUsage',{}).items():
        e=EVENTS.get(eid)
        if not e or e['day']!=day or not baseline_event(eid):continue
        if r.get('actualDay')!=day or not r.get('evidenceRef') or not positive(r.get('actualMinutes')):continue
        if any(c.get('originEventId',c.get('taskId'))==eid and not is_baseline_settlement(c) and c.get('purpose')!='baseline-resume' for c in active(j)):continue
        if eid in MOVES and early(j,eid):continue
        if any(x.get('displacedEventId')==eid for x in j.get('displacements',[])):continue
        difference=e['minutes']-r['actualMinutes']
        difference+=min(paid.get(eid,0),max(0,-difference))
        whole=r.get('completedWholeRange') is True and r.get('feedbackCompleted') is True and concept_completion_checked(eid,r)
        delta+=difference if whole else min(0,difference)
    return delta

def record_baseline(j,record):
    """教师据真实计时记一个原事件的累计用时；不把计时等同于掌握。"""
    eid=record.get('eventId');e=EVENTS.get(eid)
    if not e or not baseline_event(eid):raise ValueError('只接受当前原讲练及已配置完整复练事件')
    if type(record.get('actualDay')) is not int or record['actualDay']!=e['day']:raise ValueError('跨日/前移任务走原有占槽入口')
    if not positive(record.get('actualMinutes')) or not record.get('evidenceRef'):raise ValueError('缺真实累计用时及可定位凭据')
    if record.get('timingBasis') not in ('timer','learner_report'):raise ValueError('消息间隔不能充当有效学习计时')
    working=[c for c in active(j) if c.get('originEventId',c.get('taskId'))==eid and not is_baseline_settlement(c)]
    if working and any(c.get('purpose')!='baseline-resume' for c in working):raise ValueError('任务已在占槽账，不能再记原位节余')
    if working and any(positive(c.get('actualMinutes')) for c in working) and not record.get('baselineTimingCorrectionEvidenceRef'):
        raise ValueError('续做已开始，原位计时仅凭明确原位更正凭据调整；续做分钟走record')
    if eid in MOVES and early(j,eid):raise ValueError('已经前移的原位不能再次释放')
    if any(x.get('displacedEventId')==eid for x in j.get('displacements',[])):raise ValueError('已置换任务不能释放原位节余')
    if rf7_full_retest(eid):record=rf7_execution().normalize_record(eid,record,j)
    old=j.get('baselineUsage',{}).get(eid,{})
    if record['actualMinutes']<old.get('actualMinutes',0):raise ValueError('累计真实用时不能倒退')
    whole=record.get('completedWholeRange') is True and record.get('feedbackCompleted') is True
    if whole and (not record.get('allRequiredOutputsChecked') or not record.get('feedbackEvidenceRef')):raise ValueError('完整结束须核全部输出及反馈凭据')
    if whole:concept_completion_checked(eid,record,strict=True)
    if not whole and not record.get('remainingOutputs'):raise ValueError('未完成须保留具体剩余输出')
    result=copy.deepcopy(j)
    if old:result.setdefault('baselineUsageHistory',[]).append(dict(old,eventId=eid))
    result.setdefault('baselineUsage',{})[eid]=copy.deepcopy(record)
    if whole or any(c.get('accountingOnly') and c.get('originEventId')==eid for c in active(result)):
        try:result=settle_baseline_overrun(result,eid,record.get('baselineTimingCorrectionEvidenceRef',record['evidenceRef']))
        except ValueError:pass  # 已发生的原始计时必须保存；未获原日容量仍由check_journal逐项报警。
    result['actualCompletions']=[x for x in result.get('actualCompletions',[]) if not (x.get('origin')=='baselineUsage' and x.get('eventId')==eid)]
    if whole:result['actualCompletions'].append(dict(record,origin='baselineUsage'))
    result['capacityAlerts']=check_journal(result)
    return result

def resource_day(rid):
    if rid in FIXED:return FIXED[rid]['day']
    if rid.startswith('S2-D') and rid.endswith('-headroom'):
        d=int(rid[4:6]);assert 1<=d<=30;return d
    if rid.startswith('S2-borrow-'):
        eid=rid[len('S2-borrow-'):];return EVENTS[eid]['day']
    if rid.startswith('S2-original-'):return EVENTS[rid[len('S2-original-'):]]['day']
    raise ValueError('未知资源:'+rid)

def current_short_window(day,j):
    """复用现行已核完整前缀和必要支持；不从自报ready造一份压缩日程。"""
    ready=j.get('dayReadiness',{}).get(str(day),{});window=ready.get('windowMinutes')
    if day in PAPER_DAYS or not positive(window) or not ready.get('evidenceRef') or window>=baseline(day,j):return None
    row=next(r for r in LEDGER['daily'] if r['day']==day)
    branches=[b for b in row.get('budgets',[]) if b['window']<=window and b.get('scheduledMinutes',float('inf'))<=window
              and 'scopeLimitedReviewPair' not in b]
    return max(branches,key=lambda b:b['window']) if branches else None


def short_repair_eligible(eid,rid,j):
    event=EVENTS.get(eid,{});day=event.get('day')
    if day is None or rid not in FIXED or FIXED[rid]['kind']!='repair' or FIXED[rid]['day']!=day:return False
    branch=current_short_window(day,j)
    if branch is None or rid not in branch.get('heldSupportEventIds',[]) or eid not in branch.get('includedInstructionEventIds',[]):return False
    for dep in set(event.get('knowledgePrerequisiteEventIds',[])+event.get('budgetDependsOnEventIds',[])):
        rows=event_records(j,dep)
        if not complete(j,dep) or (rows and rows[-1]['actualDay']>day):return False
    return True


def paper_post_main_budget(day, j, hold_fixed=False):
    """After the continuous paper block and recovery, keep one ledger for the remaining window."""
    pool = PAPER_POOLS[day]
    main = set(PAPER_MAIN[day]) | {f'D{day:02d}-buffer-02'}
    protected_minutes = sum(EVENTS[eid]['minutes'] for eid in main)
    paid, _ = baseline_settlements(j)
    post_main_minutes = 0
    for eid, event in EVENTS.items():
        if event['day'] != day or eid in main or eid == pool:
            continue
        record = j.get('baselineUsage', {}).get(eid, {})
        actual = record.get('actualMinutes', 0)
        if record.get('actualDay') != day or not positive(actual):
            actual = 0
        # A paid overrun is already counted in the pool claim.
        post_main_minutes += max(event['minutes'] if hold_fixed else 0, actual - paid.get(eid, 0))
    window = j['dayReadiness'][str(day)]['windowMinutes']
    other_claims = sum(spent(c) for c in active(j) if c['resourceId'] != pool
                       and resource_day(c['resourceId']) == day)
    return window - protected_minutes - paper_overrun(day, j) - post_main_minutes - other_claims


def paper_day_question_ready(event_id, j):
    event = EVENTS[event_id]
    day = event['day']
    ready = j.get('dayReadiness', {}).get(str(day), {})
    window = ready.get('windowMinutes')
    pool = PAPER_POOLS[day]
    return (positive(window) and window <= MAX[day] and paper_optional_ready(day, j)
            and not check_journal(j) and paper_post_main_budget(day, j, hold_fixed=True) >= used(pool, j))


def maximum(rid,j):
    d=resource_day(rid);ready=j.get('dayReadiness',{}).get(str(d),{})
    window=ready.get('windowMinutes')
    if not positive(window) or window>MAX[d] or not ready.get('evidenceRef'):return 0
    if rid in FIXED:
        if rid in PAPER_POOLS.values():
            return max(0, min(FIXED[rid]['minutes'] - paper_overrun(d,j), paper_post_main_budget(d,j)))
        if FIXED[rid]['kind']=='review_spare':
            return max(0,min(FIXED[rid]['minutes'],window-(baseline(d,j)-FIXED[rid]['minutes'])))
        # 新增撤提示只在基线讲练已经获得窗口的路线内启用；短窗依旧先处理必要补救。
        branch=current_short_window(d,j)
        return FIXED[rid]['minutes'] if (window>=baseline(d,j) or
            (branch is not None and rid in branch.get('heldSupportEventIds',[]))) else 0
    if rid.startswith('S2-borrow-'):
        eid=rid[len('S2-borrow-'):]
        return EVENTS[eid]['minutes'] if any(x['displacedEventId']==eid for x in j.get('displacements',[])) else 0
    if rid.startswith('S2-original-'):
        eid=rid[len('S2-original-'):]
        return EVENTS[eid]['minutes'] if window>=baseline(d,j) else 0
    return max(0,min(window,MAX[d])-baseline(d,j)+baseline_delta(d,j))

def used(rid,j): return sum(spent(c) for c in active(j) if c['resourceId']==rid)
def remaining(rid,j): return maximum(rid,j)-used(rid,j)

def check_journal(j):
    _,errors=baseline_settlements(j);seen=set();claim_ids=set()
    for c in active(j):
        if not positive(c.get('minutes')) or not number(spent(c)):errors.append('无效用时');continue
        key=(c.get('taskId'),c.get('phase'),c.get('rangeId'),c.get('attemptKey'),c.get('segment',0))
        if key in seen:errors.append('重复整任务预留:'+str(key))
        seen.add(key)
        if c.get('claimId'):
            if c['claimId'] in claim_ids:errors.append('重复claimId:'+c['claimId'])
            claim_ids.add(c['claimId'])
        if c.get('status')=='committed' and not c.get('evidenceRef'):errors.append('实际占用缺凭据')
    for rid in {c['resourceId'] for c in active(j)}:
        if remaining(rid,j)<0:errors.append('资源超占:'+rid)
        optional=any(c['resourceId']==rid and (c.get('canonicalQuestionId') or c.get('t4Retention') or c.get('purpose',c.get('phase'))=='full-withdrawal-check') for c in active(j))
        if optional and rid in PAPER_POOLS.values() and remaining(rid,j)<paper_guard_hold(rid,j):errors.append('可选任务侵占必要补救保底:'+rid)
        day=resource_day(rid);branch=current_short_window(day,j)
        if branch is not None:
            if optional:errors.append('短窗必要补救不能转可选训练:'+rid)
            for c in active(j):
                if c['resourceId']==rid and (c.get('purpose')=='baseline-resume' or is_baseline_settlement(c)):
                    if not short_repair_eligible(c.get('originEventId',c.get('taskId')),rid,j):
                        errors.append('短窗必要补救源未入选或前置未通:'+str(c.get('originEventId',c.get('taskId'))))
    for d in range(1,31):
        ready=j.get('dayReadiness',{}).get(str(d),{})
        window=ready.get('windowMinutes')
        branch=current_short_window(d,j)
        if positive(window) and ready.get('evidenceRef') and d not in PAPER_DAYS and window<baseline(d,j):
            started=[eid for eid,r in j.get('baselineUsage',{}).items() if r.get('actualDay')==d and positive(r.get('actualMinutes'))]
            for eid in started:
                if branch is None or eid not in branch.get('includedInstructionEventIds',[]):
                    errors.append(f'第{d}天短窗原位任务未获完整前缀:'+eid)
        if positive(window) and ready.get('evidenceRef') and baseline_delta(d,j)<0:
            projected=(branch['scheduledMinutes'] if branch is not None else baseline(d,j))-baseline_delta(d,j)+used(f'S2-D{d:02d}-headroom',j)
            if projected>window:errors.append(f'第{d}天基线超时尚未安放:{projected-window:g}分钟')
        if d in PAPER_POOLS and positive(window) and ready.get('evidenceRef'):
            post_main = paper_post_main_budget(d, j)
            if post_main < 0 and (paper_overrun(d, j) or any(
                    EVENTS.get(eid, {}).get('day') == d for eid in j.get('baselineUsage', {}))):
                errors.append(f'第{d}天纸卷与已开始后段超出实际窗口:{-post_main:g}分钟')
    for route in j.get('displacements',[]):
        eid=route['displacedEventId'];spec=next((r for r in CAPACITY['displacementRoutes'] if r['displacedEventId']==eid),None)
        if spec is None or route.get('originalStarted') is not False:errors.append('置换身份不合法');continue
        funded=sum(c['minutes'] for c in active(j) if c['taskId']=='return-'+eid and c['resourceId']==spec['returnResourceId'])
        if funded!=spec['returnMinutes']:errors.append('置换未锁完整返回:'+eid)
    return errors

def ready_for_extra(day,j):
    r=j.get('dayReadiness',{}).get(str(day),{})
    return all(r.get(k) is True for k in ('baselineTasksOnTrack','noBlockingDebt','higherPriorityNeedsChecked')) and bool(r.get('evidenceRef'))

def available_for_training(rid,j,task_id=None):
    """补救未结束时保留普通日10分钟、集中补救日30分钟；实际日末再解锁。

    不更改真实剩余额，不阻拦必要补救，只限制可选加练先把补救池吃光。
    """
    d=resource_day(rid);r=j.get('dayReadiness',{}).get(str(d),{})
    if positive(r.get('windowMinutes')) and r['windowMinutes']<baseline(d,j):return 0
    if not paper_optional_ready(d,j):return 0
    available=remaining(rid,j)-paper_guard_hold(rid,j)-priority_hold(rid,j,task_id)
    if rid in FIXED and FIXED[rid]['kind']=='repair':
        released=r.get('requiredTasksAndFeedbackComplete') is True and bool(r.get('dayEndEvidenceRef'))
        if not released:available-=min(FIXED[rid]['minutes'],30 if FIXED[rid]['minutes']>=60 else 10)
    if rid.endswith('headroom') and d in (6,8):
        hold=25 if d==8 and first_pair(j) and not early(j,'D22-question-09') else 0
        booked=sum(c['minutes'] for c in active(j) if c['resourceId']==rid and c['phase']=='forward-whole')
        available-=max(0,hold-booked)
    return max(0,available)

def current_failure(task,day,j,planned_rid,planned_minutes):
    """原问首教预算仅供追溯；本次失败只列当前日仍存在的资源。"""
    failure=copy.deepcopy(task['failure'])
    failure.pop('sourceBudget',None)
    primary=[]
    for rid in [e['id'] for e in FIXED.values() if e['day']==day]+[f'S2-D{day:02d}-headroom']:
        available=remaining(rid,j)-(planned_minutes if rid==planned_rid else 0)
        if available>0:primary.append(dict(eventId=rid,capacityMinutes=available,use='本次训练预留扣除后余额；补讲与完整返回仍须另锁，候选不是已分配'))
    failure['sourceBudget']={'primary':primary,'reviewPair':None,'currentDay':day,
        'notReserved':True,'recheckAfterActualOverrun':True,
        'exhausted':'只用本日真实余额或另获足额未来槽；不得回指过去日期、挤保持/休息或增加第31天。'}
    return failure

def select(day,evidence,j):
    assert type(day) is int and 1<=day<=30
    if check_journal(j) or not ready_for_extra(day,j) or unresolved_started_debt(day,j) or any(c.get('status')=='in_progress' for c in active(j)):return None
    done={(c.get('rangeId'),c.get('attemptKey')) for c in active(j) if c.get('purpose',c.get('phase'))=='full-withdrawal-check'}
    def priority(t):
        preferred=t.get('preferredResourceId');pd=resource_day(preferred) if preferred else None
        current=(pd==day or day in EARLY_RETENTION_RESOURCES.get(t['taskId'],{}))
        return (0 if current else 1,t.get('t4PriorityOrder',99) if current else 99,t['priority'],t['earliestDelayedDay'],t['typeId'])
    # 先剔除转固定任务，再排序；旧路线资源可保留其固定身份而不被当作共享池重解。
    fixed_legacy=rf7_fixed_legacy_tasks()
    for t in sorted((t for t in DATA['tasks'] if t['taskId'] not in fixed_legacy),key=priority):
        a=evidence.get('tasks',{}).get(t['taskId'],{})
        preferred=t.get('preferredResourceId')
        if preferred and day<resource_day(preferred) and not (a.get('urgentEarlierCheck') is True and a.get('urgentEvidenceRef')):continue
        attempt=str(a.get('lastHelpDay'))
        if (t['rangeId'],attempt) in done or not a.get('evidenceRef'):continue
        if not all(a.get(k) is True for k in ('formalComplete','allPrerequisitesActuallyReady','needsFullWithdrawalCheck','fullEstimateIncludesFeedback')):continue
        if t['protected'] and a.get('protectedSubmissionComplete') is not True:continue
        if rid_requires_submitted_paper(day,t,j):continue
        if any(type(a.get(k)) is not int or not 1<=a[k]<day for k in ('lastTaughtDay','lastHelpDay')):continue
        if day<t['earliestDelayedDay'] or not positive(a.get('actualCompleteMinutesEstimate')):continue
        source=None
        if t.get('t4PriorityPackage'):
            if early_retention_satisfied(t,day,j):continue
            if day<t['t4PriorityDay'] and day not in EARLY_RETENTION_RESOURCES.get(t['taskId'],{}):continue
            if day==6 and any(c.get('phase')=='forward-whole' and resource_day(c['resourceId'])==6 for c in active(j)):continue
            try:source=validate_retention_claim(t,day,a,j)
            except ValueError:continue
        else:
            try:source=validate_ordinary_claim(t,day,a,j)
            except ValueError:continue
        minutes=max([t['plannedMinutes'],a['actualCompleteMinutesEstimate']]+[r.get('totalAttemptMinutes',r['actualMinutes']) for _,r in retention_records(t,j)
            if (r.get('t4Retention') or r.get('ordinaryRetention')) and r.get('completedWholeRange') is True])
        ids=[e['id'] for e in FIXED.values() if e['day']==day]+[f'S2-D{day:02d}-headroom']
        for rid in sorted(ids,key=lambda x:x!=t['preferredResourceId']):
            if t.get('t4PriorityPackage') and day<t['t4PriorityDay'] and not early_retention_ready(t,day,rid,a,j):continue
            available=available_for_training(rid,j,t['taskId'])
            if available<minutes:continue
            card=dict(taskId=t['taskId'],typeId=t['typeId'],rangeId=t['rangeId'],phase='full-withdrawal-check',resourceId=rid,
                minutes=minutes,status='reserved',notLearningFact=True,attemptKey=attempt,
                studentPayload={'questionIds':[t['parentId']],'phase':'independent','text':student_text(t),
                                'request':t['studentRequest'] if t.get('t4PriorityPackage') else ordinary_request(t)},
                requiredOutputs=t.get('t4RequiredOutputs',[t['completeRequiredOutputs']]),
                teacherAnswerAfterSubmission=t['teacherAnswer'],failure=current_failure(t,day,j,rid,minutes),minuteBreakdown=t['minuteBreakdown'])
            if source:
                cid=uuid.uuid4().hex
                card.update(claimId=cid,attemptId=('T4-' if t.get('t4PriorityPackage') else 'S2-')+cid,retentionSource=source,retentionEvidence=copy.deepcopy(a))
                if t.get('t4PriorityPackage'):
                    card.update(t4Retention=True,teacherPackage=t['t4PriorityPackage'])
                    if day<t['t4PriorityDay']:card['t4EarlyRetention']=True
                else:card.update(ordinaryRetention=True)
                card['studentPayload'].update(s2TaskId=t['taskId'],s2ClaimId=cid,s2EvidenceFingerprint=source['evidenceFingerprint'])
            return card
    return None

def reserve_selection(day,evidence,j):
    """预留与最终取用同核真实来源和完整槽；纯函数供CLI及反例测试。"""
    card=select(day,evidence,j)
    if card is None:raise ValueError('没有符合实证和足额槽的完整任务')
    result=copy.deepcopy(j)
    result.setdefault('claims',[]).append({k:v for k,v in card.items() if k not in ('studentPayload','teacherAnswerAfterSubmission','failure','minuteBreakdown')})
    if check_journal(result):raise ValueError(check_journal(result))
    if card.get('t4Retention') or card.get('ordinaryRetention'):retention_view(card['taskId'],result)
    return result

def rid_requires_submitted_paper(day,task,j):
    """新池不能用外部任务标志绕过尚未考卷；按原题父身份查实际交卷。"""
    if day not in PAPER_POOLS:return False
    parent=task.get('parentId')
    return any(any(r==task.get('rangeId') or (parent and r.startswith(parent+'-')) for r in e.get('rangeIds',[]))
        and not paper_submitted(e['day'],j) for e in LEDGER['events'] if e['kind']=='paper')

def reserve_forward(day,j):
    if check_journal(j) or not ready_for_extra(day,j) or unresolved_started_debt(day,j) or any(c.get('status')=='in_progress' for c in active(j)):raise ValueError('先处理真实前置/欠账及已开始任务和用时')
    if day==6:
        if t4_d6_claimed(j):raise ValueError('D6已选择优先完整保持，与旧26分钟前移互斥')
        r=j.get('dayReadiness',{}).get('6',{})
        if r.get('t4PriorityRetentionDeferred') is not True or not r.get('t4PriorityRetentionDeferredEvidenceRef'):raise ValueError('D6默认优先完整保持；选择旧前移须先记真实保持未启用原因')
        ids=['D08-question-02','D11-question-05']
    elif day==8 and first_pair(j):ids=['D22-question-09']
    else:raise ValueError('前移分支条件未成立')
    result=copy.deepcopy(j);rid=f'S2-D{day:02d}-headroom'
    if any(early(j,eid) or any(c['taskId']==eid for c in active(j)) for eid in ids):raise ValueError('已做/已预留，按净剩返回原位，不重复前移')
    if remaining(rid,j)<sum(EVENTS[eid]['minutes'] for eid in ids):raise ValueError('当日不足完整前移包')
    for eid in ids:
        e=EVENTS[eid]
        if positive(j.get('baselineUsage',{}).get(eid,{}).get('actualMinutes')):raise ValueError('原位已开始，不能整项前移并丢弃已用时间')
        for dep in set(e.get('knowledgePrerequisiteEventIds',[])+e.get('budgetDependsOnEventIds',[])):
            if not complete(j,dep):raise ValueError('真实前置未完成:'+dep)
        result.setdefault('claims',[]).append(dict(taskId=eid,rangeId=e['rangeIds'][0],phase='forward-whole',resourceId=rid,
            minutes=e['minutes'],status='reserved',notLearningFact=True))
    assert not check_journal(result);return result

def practice_attempt(c):return c.get('attemptId',c.get('taskId'))

def practice_records(j,task_id,attempt_id=None):
    return [r for r in j.get('submissionHistory',[]) if r.get('taskId')==task_id
        and (attempt_id is None or practice_attempt(r)==attempt_id)]

def practice_help(j,task_id,attempt_id):
    """最近帮助只从同一逐次提交史取；完整反馈也保守算作最近帮助。"""
    facts=[]
    for r in practice_records(j,task_id,attempt_id):
        if r.get('feedbackCompleted') is True and r.get('feedbackEvidenceRef'):
            facts.append((r.get('feedbackDay',r['actualDay']),r['feedbackEvidenceRef']))
        if type(r.get('lastHelpDay')) is int and r.get('helpEvidenceRef'):
            facts.append((r['lastHelpDay'],r['helpEvidenceRef']))
    return max(reversed(facts),key=lambda x:x[0]) if facts else (None,None)

def practice_source(j,task_id,attempt_id):
    records=practice_records(j,task_id,attempt_id)
    return next((r for r in reversed(records) if r.get('completedWholeRange') is True
        and r.get('feedbackCompleted') is True and r.get('feedbackEvidenceRef')),None)

def practice_correct(task,record):
    """已正确重建全部原问；允许受助，独立性另取证。"""
    outputs=task['requiredOutputs'];judgements=record.get('outputJudgements',[])
    return (record.get('wholeRangeCorrect') is True
        and isinstance(judgements,list) and len(judgements)==len(outputs)
        and {x.get('requiredOutput') for x in judgements if isinstance(x,dict)}==set(outputs)
        and all(isinstance(x,dict) and x.get('status')=='correct' and x.get('studentExcerpt')
            and x.get('reason') for x in judgements))

def validate_practice_source(task,day,j,identity):
    mode=identity.get('practiceMode','first')
    expected=task.get('transferFrom',task.get('transferSourceTaskId'))
    if mode=='first':
        if expected:raise ValueError('本银行变式首次只能按transfer及指定来源进入')
        return
    tid=identity.get('sourceTaskId');aid=identity.get('sourceAttemptId')
    if not isinstance(tid,str) or not isinstance(aid,str) or not tid or not aid:raise ValueError('复验来源须精确题与attempt身份')
    actual_sources=[r for r in practice_records(j,tid) if positive(r.get('actualMinutes')) and r.get('evidenceRef')]
    if not actual_sources or practice_attempt(actual_sources[-1])!=aid:
        raise ValueError('来源canonical已有后来真实attempt，不能回选旧通过来源')
    if mode=='retention' and tid!=task['taskId']:raise ValueError('保持必须绑定同一完整题的前次attempt')
    if mode=='transfer' and (tid==task['taskId'] or not expected or tid!=expected):raise ValueError('变式来源与银行指定原题不符；同题重做不是迁移')
    source=practice_source(j,tid,aid)
    if source is None:raise ValueError('来源attempt尚未完整提交并反馈')
    if source.get('allOriginalRequirementsAccountedFor') is not True or not source.get('studentOriginalWorkRef'):raise ValueError('来源缺全部原问与学生原答凭据')
    source_task=next((t for t in read(OUT/'T1专项训练/任务索引.json')['tasks'] if t['taskId']==tid),None)
    if source_task is None or not practice_correct(source_task,source):raise ValueError('来源全部原问尚未正确重建，须先保留错答并完成同attempt补救')
    if any(c.get('taskId')==tid and practice_attempt(c)==aid and c.get('status') in ('reserved','in_progress') for c in active(j)):
        raise ValueError('来源attempt尚有未完成部分')
    if mode=='transfer' and source.get('retentionPassed') is not True:raise ValueError('本混合迁移须先有来源完整保持实证')
    help_day,help_ref=practice_help(j,tid,aid)
    if (help_day is None or identity.get('lastHelpDay')!=help_day or identity.get('helpEvidenceRef')!=help_ref
            or day<=help_day or day<=source['actualDay']):raise ValueError('来源最近真实帮助/反馈已变化，或尚未跨自然日')

def reserve_practice(task_id,day,j,request):
    """少量公共完整变式只花已确认可用的同一headroom；不占补救保底。"""
    bank=read(OUT/'T1专项训练/任务索引.json')
    task=next((x for x in bank['tasks'] if x['taskId']==task_id),None)
    if task is None or type(day) is not int or not 1<=day<=30:raise ValueError('任务或自然日不合法')
    if any(type(r.get('actualDay')) is int and r['actualDay']>day for r in j.get('submissionHistory',[])):raise ValueError('不能在后来的真实提交后倒排过去自然日训练')
    if check_journal(j) or not ready_for_extra(day,j) or unresolved_started_debt(day,j) or any(c.get('status')=='in_progress' for c in active(j)):raise ValueError('先解决实际前置、欠账、已开始任务和容量警报')
    if not request.get('evidenceRef') or not request.get('trainingNeed') or request.get('fullEstimateIncludesFeedback') is not True:raise ValueError('须说明本次实际训练需要与完整估时')
    estimate=request.get('actualCompleteMinutesEstimate')
    if not positive(estimate):raise ValueError('完整任务所需时间不明')
    for dep in task['prerequisites']:
        if not complete(j,dep):raise ValueError('正式前置未完成:'+dep)
    if any(c['taskId']==task_id and c['status'] in ('reserved','in_progress') for c in active(j)):raise ValueError('已有本题未完成任务，先接回原位')
    previous=practice_records(j,task_id)
    prior_claims=[c for c in j.get('claims',[]) if c.get('taskId')==task_id]
    mode=request.get('practiceMode','first');attempt_id=request.get('attemptId',task_id)
    if mode not in ('first','retention','transfer') or not isinstance(attempt_id,str) or not attempt_id.strip():raise ValueError('训练模式或attemptId无效')
    if mode=='transfer' and (request.get('exposureHistoryChecked') is not True or request.get('seenCanonicalBefore') is not False):raise ValueError('迁移须先核本变式未实际曝光，不以教师备课当学生接触')
    if request.get('canonicalQuestionId',task_id)!=task_id:raise ValueError('不能改写canonical题身份')
    if any(practice_attempt(c)==attempt_id for c in j.get('claims',[])):raise ValueError('attemptId已用，不得覆盖或换题套用')
    if previous or prior_claims:
        if 'attemptId' not in request or mode!='retention':raise ValueError('同题再次完整训练须显式新attemptId及retention来源')
        if not previous:raise ValueError('原题未完整结束，不能创建新保持')
        latest=max(previous,key=lambda r:r['actualDay'])
        if request.get('sourceAttemptId')!=practice_attempt(latest):raise ValueError('保持必须接最近一次真实attempt，不能绕过后来的帮助/失败')
    elif mode=='retention':raise ValueError('从未做过本题，不能冒作保持')
    identity={k:request.get(k) for k in ('sourceTaskId','sourceAttemptId','lastHelpDay','helpEvidenceRef')}
    identity.update(practiceMode=mode)
    validate_practice_source(task,day,j,identity)
    minutes=max([task['plannedMinutes'],estimate]+[r.get('totalAttemptMinutes',r['actualMinutes']) for r in previous
        if r.get('completedWholeRange') is True and positive(r.get('actualMinutes'))])
    ids=([PAPER_POOLS[day]] if day in PAPER_POOLS else [])+[f'S2-D{day:02d}-headroom']
    rid=next((rid for rid in ids if available_for_training(rid,j)>=minutes),None)
    if rid is None:raise ValueError('没有足额连续完整包；不能拆成碎片冒充整题训练')
    attempt=len(prior_claims)
    result=copy.deepcopy(j);result.setdefault('claims',[]).append(dict(taskId=task_id,rangeId=task_id+'-WHOLE',
        phase='self-composed-full-practice',resourceId=rid,minutes=minutes,status='reserved',
        attemptKey=str(attempt),canonicalQuestionId=task_id,attemptId=attempt_id,claimId=uuid.uuid4().hex,
        **identity,exposureHistoryChecked=request.get('exposureHistoryChecked') is True,
        seenCanonicalBefore=request.get('seenCanonicalBefore'),
        notLearningFact=True,trainingNeed=request['trainingNeed'],activationEvidence=request['evidenceRef']))
    if check_journal(result):raise ValueError(check_journal(result))
    return result

def practice_view(task_id,j,attempt_id=None):
    task=next(x for x in read(OUT/'T1专项训练/任务索引.json')['tasks'] if x['taskId']==task_id)
    if attempt_id is None and len({practice_attempt(c) for c in j.get('claims',[]) if c.get('taskId')==task_id})>1:
        raise ValueError('同题多次训练，发题须显式attemptId')
    claims=[c for c in active(j) if c['taskId']==task_id and c['status'] in ('reserved','in_progress')
        and (attempt_id is None or practice_attempt(c)==attempt_id)]
    if len(claims)!=1:raise ValueError('未获得唯一实际完整槽，不发训练')
    claim=claims[0];day=resource_day(claim['resourceId']);alerts=check_journal(j)
    if alerts:raise ValueError('当前容量/必要补救保底已变化，先安放真实欠账再继续取题')
    continuing=bool(claim.get('remainingOutputs')) and (claim.get('continuedAttempt') is True
        or (claim['status']=='in_progress' and positive(claim.get('actualMinutes')) and bool(claim.get('evidenceRef'))))
    if continuing and not continuation_priority_ready(day,j,claim):
        raise ValueError('自编续做前须先处理其他真实阻断及本卷必要补救；自身未完不自阻')
    if claim.get('correctionOnly') and claim['status']=='reserved':
        if alerts or remaining(claim['resourceId'],j)<0:raise ValueError('未开始订正的真实补救容量已变化，须重新安放')
        if day in PAPER_POOLS and (not paper_submitted(day,j) or not paper_record_complete(j,f'D{day:02d}-buffer-02')):
            raise ValueError('订正发送前先完成本日真实交卷与必要恢复')
    if not continuing:
        validate_practice_source(task,day,j,claim)
        if alerts or not ready_for_extra(day,j) or not paper_optional_ready(day,j) or unresolved_started_debt(day,j):raise ValueError('实际容量、纸卷或高优先欠账已变化，先处理后再发未开始训练')
        without=copy.deepcopy(j);without['claims']=[c for c in without['claims'] if c is not claim and c!=claim]
        if available_for_training(claim['resourceId'],without)<claim['minutes']:raise ValueError('发题前必要保底或优先完整保持资源已变化')
        if any(c.get('status')=='in_progress' for c in active(j)):raise ValueError('先接续已开始任务，不另发未开始训练')
        if any(not complete(j,eid) for eid in task['prerequisites']):raise ValueError('发题前真实前置不再成立')
    return {'teacherOnly':True,'continuationOnly':continuing,'capacityAlerts':alerts,
        'remainingOutputs':copy.deepcopy(claim.get('remainingOutputs',[])),
        'lastEstablishedStep':claim.get('lastEstablishedStep',''),
        'notNewIndependentAttempt':continuing,
        'studentPayload':{'questionIds':[],'phase':'resume' if continuing else 'independent','selfComposedTaskId':task_id,
        'selfComposedAttemptId':practice_attempt(claim),'selfComposedClaimId':claim.get('claimId'),
        'selfComposedMode':claim.get('practiceMode','first'),
        'selfComposedCleanSHA256':hashlib.sha256((ROOT/task['cleanQuestion']).read_bytes()).hexdigest(),'text':student_text(task)},
        'teacherAnswerAfterSubmission':task['teacherAnswer'],'requiredOutputs':task['requiredOutputs']}

def reserve_displacement(route_id,j,repair_minutes):
    spec=next(r for r in CAPACITY['displacementRoutes'] if r['routeId']==route_id);eid=spec['displacedEventId']
    if not positive(repair_minutes) or repair_minutes>spec['replacementMaximumMinutes']:raise ValueError('补救整包预算不符')
    if check_journal(j) or any(c['taskId']==eid for c in active(j)) or occurred_complete(j,eid):raise ValueError('已开始/已完成或占槽不合法')
    if any(p.get('eventId')==eid for p in j.get('partialWork',[])):raise ValueError('已开始原问不能整项置换')
    if positive(j.get('baselineUsage',{}).get(eid,{}).get('actualMinutes')):raise ValueError('真实原位计时表明已开始，旧未开始凭据不能置换整项')
    if not j.get('notStartedEvidence',{}).get(eid):raise ValueError('原问未开始身份缺证据')
    day=EVENTS[eid]['day'];window=j.get('dayReadiness',{}).get(str(day),{}).get('windowMinutes',0)
    if not number(window) or window<baseline(day,j) or window>MAX[day]:raise ValueError('当日完整路线未获足额窗口')
    for dep in set(EVENTS[eid].get('knowledgePrerequisiteEventIds',[])+EVENTS[eid].get('budgetDependsOnEventIds',[])):
        if not complete(j,dep):raise ValueError('置换原问实际前置未完成:'+dep)
    if remaining(spec['returnResourceId'],j)<spec['returnMinutes']:raise ValueError('完整返回未获容量')
    result=copy.deepcopy(j);result.setdefault('displacements',[]).append(dict(displacedEventId=eid,originalStarted=False,routeId=route_id))
    result.setdefault('claims',[]).extend([
        dict(taskId='return-'+eid,originEventId=eid,rangeId=spec['rangeId'],phase='return-whole',resourceId=spec['returnResourceId'],minutes=spec['returnMinutes'],status='reserved'),
        dict(taskId='repair-for-'+eid,rangeId=spec['rangeId'],phase='repair-package',resourceId=spec['replacementResourceId'],minutes=repair_minutes,status='reserved')])
    if check_journal(result):raise ValueError(check_journal(result))
    return result

def reserve_resume(task_id,day,rid,minutes,j,evidence_ref):
    """跨日续做先封存已用分钟，再为明确净剩取得新资源，不把原预留跨天挪用。"""
    assert type(day) is int and 1<=day<=30 and positive(minutes) and evidence_ref
    if EVENTS.get(task_id,{}).get('kind')=='paper' or any(c['taskId']==task_id
            and EVENTS.get(c.get('originEventId',c['taskId']),{}).get('kind')=='paper' for c in active(j)):
        raise ValueError('原卷中断不能隔时续成标准180连续卷；保存实际交卷与非标准身份，未答逐原问取得必要补救槽')
    matches=[c for c in active(j) if c['taskId']==task_id and c['status']=='in_progress']
    if not matches:
        repair_history=[r for r in j.get('submissionHistory',[]) if r.get('taskId')==task_id and r.get('requiredPaperRepair')]
        if repair_history:
            prior=repair_history[-1]
            old=next((c for c in reversed(active(j)) if c.get('taskId')==task_id and c.get('claimId')==prior.get('claimId') and c.get('purpose')=='required-paper-repair'),None)
            if not old or old.get('status')!='committed' or paper_repair_reconstructed(old,prior):raise ValueError('没有待正确重建的最近必要补救原答')
            if resource_day(rid)!=day or day<prior['actualDay'] or rid.startswith(('S2-original-','S2-borrow-')):raise ValueError('必要补救订正须当前或之后真实资源，不倒排或借另一原问')
            ready=j.get('dayReadiness',{}).get(str(day),{})
            if not ready.get('evidenceRef') or ready.get('higherPriorityNeedsChecked') is not True or check_journal(j) or remaining(rid,j)<minutes:raise ValueError('必要补救订正没有足额真实槽')
            if day in PAPER_POOLS and (not paper_submitted(day,j) or not paper_record_complete(j,f'D{day:02d}-buffer-02')):raise ValueError('本纸卷日必要补救先保真实交卷及恢复')
            result=copy.deepcopy(j);new={k:v for k,v in old.items() if k not in ('actualMinutes','evidenceRef')}
            judged={x.get('requiredOutput'):x.get('status') for x in prior.get('outputJudgements',[]) if isinstance(x,dict)}
            outputs=old['repairRequiredOutputs']
            new.update(resourceId=rid,minutes=minutes,status='reserved',phase='resume',segment=old.get('segment',0)+1,
                claimId=uuid.uuid4().hex,continuedAttempt=True,correctionOnly=True,resumeEvidenceRef=evidence_ref,
                remainingOutputs=[o for o in outputs if judged.get(o)!='correct'] or list(outputs),
                lastEstablishedStep='保留原错误补救答卷和已成立部分，仅订正本次修复范围后合核')
            result['claims'].append(new)
            if check_journal(result):raise ValueError(check_journal(result))
            return result
        ordinary=ORDINARY_TASKS.get(task_id)
        history=[r for r in j.get('submissionHistory',[]) if r.get('taskId')==task_id]
        if ordinary and history:
            prior=history[-1];old=next((c for c in reversed(active(j)) if c.get('claimId')==prior.get('claimId') and c.get('ordinaryRetention')),None)
            if not old or old.get('status')!='committed' or ordinary_reconstructed(ordinary,prior):raise ValueError('没有待正确重建的最近普通原答')
            if resource_day(rid)!=day or day<prior['actualDay'] or rid.startswith(('S2-original-','S2-borrow-')):raise ValueError('普通订正须真实补救槽，不倒排或借另一原问')
            ready=j.get('dayReadiness',{}).get(str(day),{})
            if not ready.get('evidenceRef') or ready.get('higherPriorityNeedsChecked') is not True or check_journal(j) or remaining(rid,j)-paper_guard_hold(rid,j)-priority_hold(rid,j,task_id)<minutes:raise ValueError('普通订正没有足额真实补救槽')
            if day in PAPER_POOLS and (not paper_submitted(day,j) or not paper_record_complete(j,f'D{day:02d}-buffer-02')):raise ValueError('普通订正先保真实交卷及恢复')
            result=copy.deepcopy(j);new={k:v for k,v in old.items() if k not in ('actualMinutes','evidenceRef')}
            new.update(resourceId=rid,minutes=minutes,status='reserved',phase='resume',purpose='full-withdrawal-check',segment=old.get('segment',0)+1,
                claimId=uuid.uuid4().hex,continuedAttempt=True,correctionOnly=True,resumeEvidenceRef=evidence_ref,
                remainingOutputs=ordinary_outputs(ordinary),lastEstablishedStep='保留错误原答和正确部分，订正后合核全部原问')
            result['claims'].append(new)
            if check_journal(result):raise ValueError(check_journal(result))
            return result
        t4_task=T4_TASKS.get(task_id)
        t4_history=[r for r in j.get('submissionHistory',[]) if r.get('taskId')==task_id and r.get('t4Retention')]
        if t4_task and t4_history:
            prior=t4_history[-1];old=next((c for c in reversed(active(j)) if c.get('claimId')==prior.get('claimId')),None)
            if not old or old.get('status')!='committed' or retention_correct(retention_package(t4_task),prior):raise ValueError('没有待正确重建的最近完整保持原答')
            if resource_day(rid)!=day or day<prior['actualDay'] or rid.startswith(('S2-original-','S2-borrow-')):raise ValueError('保持订正须真实补救资源，不倒排或挪另一原问')
            ready=j.get('dayReadiness',{}).get(str(day),{})
            if not ready.get('evidenceRef') or ready.get('higherPriorityNeedsChecked') is not True or check_journal(j) or remaining(rid,j)-paper_guard_hold(rid,j)-priority_hold(rid,j,task_id)<minutes:raise ValueError('保持订正无足额真实槽，不侵占卷日必要补救保底')
            if day in PAPER_POOLS and (not paper_submitted(day,j) or not paper_record_complete(j,f'D{day:02d}-buffer-02')):raise ValueError('保持订正先保真实交卷及恢复')
            result=copy.deepcopy(j);new={k:v for k,v in old.items() if k not in ('actualMinutes','evidenceRef')}
            new.update(resourceId=rid,minutes=minutes,status='reserved',phase='resume',purpose='full-withdrawal-check',segment=old.get('segment',0)+1,
                claimId=uuid.uuid4().hex,continuedAttempt=True,correctionOnly=True,resumeEvidenceRef=evidence_ref,
                remainingOutputs=list(retention_package(t4_task)['requiredOutputs']),lastEstablishedStep='保留原错答与正确部分，仅补最早缺口后合核全部所求')
            result['claims'].append(new)
            if check_journal(result):raise ValueError(check_journal(result))
            return result
        histories=practice_records(j,task_id)
        task=next((t for t in read(OUT/'T1专项训练/任务索引.json')['tasks'] if t['taskId']==task_id),None)
        if task and histories:
            prior=histories[-1];aid=practice_attempt(prior)
            prior_claims=[c for c in active(j) if c.get('taskId')==task_id and practice_attempt(c)==aid]
            if (not prior_claims or any(c['status'] in ('reserved','in_progress') for c in prior_claims)
                    or prior.get('completedWholeRange') is not True or prior.get('feedbackCompleted') is not True
                    or practice_correct(task,prior)):raise ValueError('没有唯一已提交但尚未正确重建的自编原attempt')
            if (resource_day(rid)!=day or day<prior['actualDay'] or rid.startswith(('S2-original-','S2-borrow-'))
                    or any(r.get('actualDay',0)>day for r in j.get('submissionHistory',[]))):raise ValueError('订正须本日或之后真实补救槽，不倒排或借另一原问')
            readiness=j.get('dayReadiness',{}).get(str(day),{})
            ready=bool(readiness.get('evidenceRef')) and readiness.get('higherPriorityNeedsChecked') is True
            if day in PAPER_POOLS:
                ready=(bool(j.get('dayReadiness',{}).get(str(day),{}).get('evidenceRef'))
                    and paper_submitted(day,j) and paper_record_complete(j,f'D{day:02d}-buffer-02'))
            if not ready or remaining(rid,j)-paper_guard_hold(rid,j)-priority_hold(rid,j,task_id)<minutes or check_journal(j):raise ValueError('同attempt正确重建没有足额真实补救槽；可选题订正不侵占卷日必要补救保底')
            old=max(prior_claims,key=lambda c:c.get('segment',0))
            judged={x.get('requiredOutput'):x.get('status') for x in prior.get('outputJudgements',[]) if isinstance(x,dict)}
            outputs=[o for o in task['requiredOutputs'] if judged.get(o)!='correct'] or list(task['requiredOutputs'])
            result=copy.deepcopy(j)
            new={k:v for k,v in old.items() if k not in ('actualMinutes','evidenceRef','remainingOutputs','lastEstablishedStep')}
            new.update(resourceId=rid,minutes=minutes,status='reserved',phase='resume',purpose=old.get('purpose',old['phase']),
                segment=old.get('segment',0)+1,claimId=uuid.uuid4().hex,continuedAttempt=True,correctionOnly=True,
                resumeEvidenceRef=evidence_ref,remainingOutputs=outputs,lastEstablishedStep='保留原错答，纠正后合核全部原问')
            result['claims'].append(new)
            if check_journal(result):raise ValueError(check_journal(result))
            return result
        rows=event_records(j,task_id)
        prior=rows[-1] if rows else j.get('paperMainUsage',{}).get(task_id)
        event=EVENTS.get(task_id)
        if not prior or not event or not positive(prior.get('actualMinutes')):raise ValueError('没有真实已开始的原位任务')
        correcting=event_unresolved(j,task_id,day)
        if prior.get('completedWholeRange') is True and prior.get('feedbackCompleted') is True and not correcting:raise ValueError('原任务已完整完成，不重复续做')
        same_paper_day=day==prior['actualDay'] and rid==PAPER_POOLS.get(day) and task_id in PAPER_MAIN.get(day,[])
        same_ordinary_day=(day==prior['actualDay'] and (day not in PAPER_DAYS or rf7_full_retest(task_id)) and event['day']==day
            and baseline_event(task_id) and task_id in j.get('baselineUsage',{})
            and rid in FIXED and FIXED[rid]['day']==day and (FIXED[rid]['kind']=='repair' or (rf7_full_retest(task_id) and rid==PAPER_POOLS.get(day)))
            and not (prior.get('completedWholeRange') is True and prior.get('feedbackCompleted') is True))
        if (day<=prior['actualDay'] and not same_paper_day and not same_ordinary_day and not (correcting and day==prior['actualDay'])) or resource_day(rid)!=day:raise ValueError('净剩须取得之后自然日或本日实际订正资源')
        previous=[c for c in active(j) if c.get('originEventId',c.get('taskId'))==task_id and not is_baseline_settlement(c)]
        if any(c['status'] in ('reserved','in_progress') for c in previous) or (previous and not correcting):raise ValueError('已有本任务返回，不重复预留')
        state=j.get('dayReadiness',{}).get(str(day),{})
        ready=bool(state.get('evidenceRef')) and state.get('higherPriorityNeedsChecked') is True
        if same_paper_day:
            r=j.get('dayReadiness',{}).get(str(day),{})
            ready=bool(r.get('evidenceRef')) and paper_record_complete(j,f'D{day:02d}-buffer-02')
            if minutes<prior.get('remainingMinutesEstimate',float('inf')):raise ValueError('续做须覆盖实际剩余完整任务及反馈，不能截断')
        ordinary_baseline=(baseline_event(task_id) and task_id in j.get('baselineUsage',{}))
        if ordinary_baseline and (not prior.get('remainingOutputs') or not positive(prior.get('remainingMinutesEstimate'))
                or minutes<prior['remainingMinutesEstimate']):raise ValueError('原位同/跨日续做须有具体未完输出并覆盖完整净剩及反馈')
        if ordinary_baseline and day in PAPER_DAYS and (not paper_submitted(day,j) or not paper_record_complete(j,f'D{day:02d}-buffer-02')):
            raise ValueError('普通原位净剩不得绕过本日真实整卷提交及恢复')
        target_ready=j.get('dayReadiness',{}).get(str(day),{})
        if ordinary_baseline and positive(target_ready.get('windowMinutes')) and target_ready['windowMinutes']<baseline(day,j):
            if day!=event['day'] or not short_repair_eligible(task_id,rid,j):
                raise ValueError('短窗必要补救只接已选完整原位任务且真实前置已通')
        if rid.startswith('S2-original-'):raise ValueError('跨日原位续做不能冒用另一原问槽')
        # 先在同一副本安放原发生日超额，再核本次完整净剩；任何拒绝均不写真账或返回半条。
        origin=j.get('baselineUsage',{}).get(task_id)
        ordinary_origin=(origin and baseline_event(task_id)
            and origin.get('actualDay')==event['day'] and ((event['day'] not in PAPER_DAYS and day not in PAPER_DAYS) or rf7_full_retest(task_id)))
        result=settle_baseline_overrun(j,task_id,evidence_ref) if ordinary_origin else copy.deepcopy(j)
        if not ready or remaining(rid,result)<minutes or check_journal(result):raise ValueError('原位未完的净剩没有真实完整返回槽')
        old=max(previous,key=lambda c:c.get('segment',0)) if previous else {}
        cid=uuid.uuid4().hex
        result.setdefault('claims',[]).append(dict(taskId=task_id,originEventId=task_id,claimId=cid,attemptId=old.get('attemptId','BASE-'+cid),
            rangeId=event.get('rangeIds',[task_id+'-WHOLE'])[0],phase='resume',purpose='baseline-resume',
            resourceId=rid,minutes=minutes,status='reserved',segment=old.get('segment',0)+1,notLearningFact=True,
            resumeEvidenceRef=evidence_ref,priorActualDay=old.get('priorActualDay',prior['actualDay']),priorActualMinutes=old.get('priorActualMinutes',prior['actualMinutes']),
            baselineCorrection=correcting,remainingOutputs=copy.deepcopy(prior.get('remainingOutputs',[])),
            remainingMinutesEstimate=prior.get('remainingMinutesEstimate'),lastEstablishedStep=prior.get('lastEstablishedStep','')))
        if check_journal(result):raise ValueError(check_journal(result))
        return result
    if len(matches)!=1:raise ValueError('没有唯一未完成任务')
    old=matches[0]
    if old.get('purpose')=='baseline-resume' and (not old.get('remainingOutputs')
            or not positive(old.get('remainingMinutesEstimate')) or minutes<old['remainingMinutesEstimate']):
        raise ValueError('原位后续资源段须按最近实际原答锁足完整净剩及反馈')
    same_day_relock = (rf7_full_retest(task_id) and old.get('purpose') == 'baseline-resume'
        and old.get('status') == 'in_progress' and positive(old.get('actualMinutes'))
        and day == resource_day(old['resourceId']) and rid == old['resourceId']
        and old['minutes'] - old['actualMinutes'] < old['remainingMinutesEstimate'])
    if (day<=resource_day(old['resourceId']) and not same_day_relock) or resource_day(rid)!=day:
        raise ValueError('返回日期错误；同日仅可补锁不足的完整复练净剩')
    if rid.startswith('S2-original-'):
        eid=rid[len('S2-original-'):]
        if old.get('originEventId',old['taskId'])!=eid:raise ValueError('不是本原问的基线返回槽')
    optional=old.get('canonicalQuestionId') or old.get('t4Retention') or old.get('purpose',old.get('phase'))=='full-withdrawal-check'
    free=remaining(rid,j)-(paper_guard_hold(rid,j)+priority_hold(rid,j,task_id) if optional else 0)
    if same_day_relock:
        free += max(0, old['minutes'] - old['actualMinutes'])
    ready=ready_for_extra(day,j)
    if old.get('purpose')=='baseline-resume':
        state=j.get('dayReadiness',{}).get(str(day),{})
        ready=bool(state.get('evidenceRef')) and state.get('higherPriorityNeedsChecked') is True
        if day in PAPER_DAYS:ready=ready and paper_submitted(day,j) and paper_record_complete(j,f'D{day:02d}-buffer-02')
    if old.get('purpose')=='required-paper-repair':
        state=j.get('dayReadiness',{}).get(str(day),{})
        ready=bool(state.get('evidenceRef')) and state.get('higherPriorityNeedsChecked') is True
        if day in PAPER_POOLS:ready=ready and paper_submitted(day,j) and paper_record_complete(j,f'D{day:02d}-buffer-02')
    if not ready or free<minutes:raise ValueError('续做净剩未获真实完整槽；可选题续做不侵占必要补救保底')
    result=copy.deepcopy(j);previous=next(c for c in result['claims'] if c==old);previous['status']='partial_closed'
    new={k:v for k,v in old.items() if k not in ('actualMinutes','evidenceRef','remainingOutputs','lastEstablishedStep')}
    new.update(resourceId=rid,minutes=minutes,status='reserved',phase='resume',purpose=old.get('purpose',old['phase']),
               originEventId=old.get('originEventId',old['taskId']),segment=old.get('segment',0)+1,resumeEvidenceRef=evidence_ref)
    if old.get('canonicalQuestionId'):
        new['claimId']=uuid.uuid4().hex
        new['continuedAttempt']=True
        new['remainingOutputs']=copy.deepcopy(old.get('remainingOutputs',[]))
        new['lastEstablishedStep']=old.get('lastEstablishedStep','')
    if old.get('t4Retention') or old.get('ordinaryRetention') or old.get('purpose')=='required-paper-repair':
        new['claimId']=uuid.uuid4().hex;new['continuedAttempt']=True
        new['remainingOutputs']=copy.deepcopy(old.get('remainingOutputs',[]));new['lastEstablishedStep']=old.get('lastEstablishedStep','')
    if old.get('purpose')=='baseline-resume':
        new['claimId']=uuid.uuid4().hex;new['continuedAttempt']=True
        new['remainingOutputs']=copy.deepcopy(old['remainingOutputs'])
        new['remainingMinutesEstimate']=old['remainingMinutesEstimate']
        new['lastEstablishedStep']=old.get('lastEstablishedStep','')
    result['claims'].append(new)
    if check_journal(result):raise ValueError(check_journal(result))
    return result

def reserve_required_paper_repair(day,j,request):
    """已提交卷的具体必要补救先占当日唯一补救余池。"""
    if day not in PAPER_POOLS:raise ValueError('本日没有新增纸卷补救池')
    rid=PAPER_POOLS[day];eid=request.get('sourceEventId');source=EVENTS.get(eid)
    if not source or source['kind']!='paper' or source['day']>day or not paper_submitted(source['day'],j):raise ValueError('须真实已提交的本卷或此前答卷；不释放尚未考卷')
    if request.get('rangeId') not in source.get('rangeIds',[]):raise ValueError('补救原问不属于已提交来源卷')
    if not request.get('taskId') or not isinstance(request.get('remainingOutputs'),list) or not request['remainingOutputs'] or not all(isinstance(o,str) and o.strip() for o in request['remainingOutputs']) or len(set(request['remainingOutputs']))!=len(request['remainingOutputs']) or not request.get('evidenceRef'):raise ValueError('须具体补救身份、不重复的本次修复输出与实际需要凭据')
    material=(ROOT/str(request.get('teacherMaterial',''))).resolve()
    if ROOT not in material.parents or not material.is_file():raise ValueError('缺系统内可实际读取的补救材料')
    idx=read(OUT/'训练执行索引.json')
    member=next((member for t in idx['types'] for member in t['sequence'] if member['rangeId']==request['rangeId']),None)
    if member is None or material!=(ROOT/member['answer']).resolve():raise ValueError('教师材料须绑定当前原问的现行规范核答，不借通用入口或尚未考卷材料替代')
    for dep in source.get('knowledgePrerequisiteEventIds',[]):
        if not complete(j,dep):raise ValueError('真实前置未完成:'+dep)
    if not positive(request.get('explanationMinutes')) or not positive(request.get('independentAndFeedbackMinutes')):raise ValueError('补救须成对保足解释和独做反馈')
    minutes=request['explanationMinutes']+request['independentAndFeedbackMinutes']
    if not paper_record_complete(j,f'D{day:02d}-buffer-02'):raise ValueError('先完成新增10分钟真实恢复')
    if check_journal(j) or remaining(rid,j)<minutes:raise ValueError('必要补救没有完整可用槽')
    if any(c.get('taskId')==request['taskId'] and c.get('status') in ('reserved','in_progress') for c in active(j)):raise ValueError('已有同一补救未完，先续做')
    if any(c.get('purpose')=='required-paper-repair' and c.get('rangeId')==request['rangeId']
            and c.get('activationEvidence')==request['evidenceRef'] for c in active(j)):raise ValueError('同一实际缺口已经占槽，不因更换任务ID重复收费')
    cid=uuid.uuid4().hex
    result=copy.deepcopy(j);result.setdefault('claims',[]).append(dict(taskId=request['taskId'],claimId=cid,attemptId='REPAIR-'+cid,
        sourceEventId=eid,rangeId=request['rangeId'],phase='required-paper-repair',purpose='required-paper-repair',
        resourceId=rid,minutes=minutes,status='reserved',notLearningFact=True,
        attemptKey=request['evidenceRef'],
        explanationMinutes=request['explanationMinutes'],independentAndFeedbackMinutes=request['independentAndFeedbackMinutes'],
        remainingOutputs=copy.deepcopy(request['remainingOutputs']),repairRequiredOutputs=copy.deepcopy(request['remainingOutputs']),teacherMaterial=request['teacherMaterial'],
        activationEvidence=request['evidenceRef']))
    if check_journal(result):raise ValueError(check_journal(result))
    return result

def practice_outcome(j,c,record,whole):
    """只核证据边界；数学对错仍由教师逐项亲核，不由程序认证。"""
    task=next(t for t in read(OUT/'T1专项训练/任务索引.json')['tasks'] if t['taskId']==c['taskId'])
    previous=practice_records(j,c['taskId'],practice_attempt(c))
    if record.get('helpThisAttempt') is False and ('lastHelpDay' in record or record.get('helpEvidenceRef')):
        raise ValueError('本次提交含实际帮助凭据，不能同时声明本attempt无帮助；来源旧帮助另记来源身份')
    helped=any(r.get('helpThisAttempt') is True for r in previous) or record.get('helpThisAttempt') is True
    if helped and record.get('helpThisAttempt') is False:raise ValueError('本attempt已有帮助，不能在后续累计记录清除')
    if 'lastHelpDay' in record or record.get('helpEvidenceRef'):
        hd=record.get('lastHelpDay')
        if type(hd) is not int or not 1<=hd<=record['actualDay'] or not record.get('helpEvidenceRef'):raise ValueError('最近帮助须真实日次及凭据，不能填未来或缺一项')
        known,_=practice_help(j,c['taskId'],practice_attempt(c))
        if known is not None and hd<known:raise ValueError('最近真实帮助日不能倒退')
    elif helped:raise ValueError('受助事实须保存最近帮助日与凭据')
    if record.get('feedbackDay',record['actualDay'])!=record['actualDay']:raise ValueError('本次反馈必须与本资源实际日一致')
    if record.get('wholeRangeIndependent') is True and (helped or c.get('continuedAttempt')):
        raise ValueError('受助或中断续做不能改成全题新的独立完成')
    valid_judgements=practice_correct(task,record)
    independent=(whole and record.get('studentOriginalWorkRef') and record.get('allOriginalRequirementsAccountedFor') is True
        and valid_judgements and record.get('allAttemptHelpAccountedFor') is True
        and record.get('helpThisAttempt') is False and not helped and not c.get('continuedAttempt')
        and record.get('wholeRangeIndependent') is True and record.get('wholeRangeCorrect') is True
        and bool(record.get('feedbackEvidenceRef')))
    mode=c.get('practiceMode','first')
    source_valid=True
    if mode!='first':
        try:validate_practice_source(task,record['actualDay'],j,c)
        except ValueError:source_valid=False
    unseen=c.get('exposureHistoryChecked') is True and c.get('seenCanonicalBefore') is False
    return dict(canonicalQuestionId=c['taskId'],attemptId=practice_attempt(c),claimId=c.get('claimId'),
        practiceMode=mode,sourceTaskId=c.get('sourceTaskId'),sourceAttemptId=c.get('sourceAttemptId'),
        helpThisAttempt=helped,firstIndependentPassed=bool(independent and mode=='first' and unseen),
        retentionPassed=bool(independent and mode=='retention' and source_valid),
        transferPassed=bool(independent and mode=='transfer' and source_valid and unseen),
        notNewTrueQuestion=True,notFineTypeMasteryCertification=True)

def retention_outcome(j,c,record,whole):
    task=T4_TASKS[c['taskId']];package=retention_package(task)
    if not isinstance(record.get('helpThisAttempt'),bool) or record.get('allAttemptHelpAccountedFor') is not True:raise ValueError('保持提交须明确本次全部帮助身份')
    if record['helpThisAttempt'] is False and ('lastHelpDay' in record or record.get('helpEvidenceRef')):
        raise ValueError('本次保持含实际帮助凭据，不能同时声明无帮助；来源旧帮助另记retentionSource')
    helped=c.get('t4HelpReceived') is True or record['helpThisAttempt'] is True
    if c.get('t4HelpReceived') is True and record['helpThisAttempt'] is False:raise ValueError('已发生帮助不能在后续记录清除')
    if helped and (type(record.get('lastHelpDay')) is not int or not 1<=record['lastHelpDay']<=record['actualDay'] or not record.get('helpEvidenceRef')):raise ValueError('受助保持须保存最近真实帮助日及凭据')
    known=[r['lastHelpDay'] for r in practice_records(j,c['taskId'],practice_attempt(c)) if type(r.get('lastHelpDay')) is int and r.get('helpEvidenceRef')]
    if helped and known and record['lastHelpDay']<max(known):raise ValueError('同attempt最近真实帮助日不能倒退')
    if whole and (not record.get('studentOriginalWorkRef') or not record.get('feedbackEvidenceRef') or not isinstance(record.get('outputJudgements'),list)
            or {x.get('requiredOutput') for x in record['outputJudgements'] if isinstance(x,dict)}!=set(package['requiredOutputs'])):raise ValueError('完整提交须逐项保存原答、全部所求判断及反馈，字迹不清照实unknown')
    if record.get('wholeRangeIndependent') is True and (helped or c.get('continuedAttempt') or c.get('status')=='in_progress'):raise ValueError('受助、中断或续做不能授本次新的完整独立')
    source_valid=True
    if not c.get('continuedAttempt') and c.get('status')!='in_progress':
        try:source_valid=validate_retention_claim(task,record['actualDay'],c['retentionEvidence'],j)==c['retentionSource']
        except ValueError:source_valid=False
    passed=bool(whole and retention_correct(package,record) and not helped and not c.get('continuedAttempt')
        and c.get('status')!='in_progress' and record.get('wholeRangeIndependent') is True and source_valid)
    return dict(t4Retention=True,attemptId=practice_attempt(c),t4HelpReceived=helped,completeRetentionPassed=passed,
        retentionSource=copy.deepcopy(c['retentionSource']),notNewTrueQuestion=True,notFineTypeMasteryCertification=True,claimId=c['claimId'])

def ordinary_outcome(j,c,record,whole):
    """按真实原答保存错误和帮助；通过标志由全部输出及本attempt身份派生。"""
    task=ORDINARY_TASKS[c['taskId']]
    if not isinstance(record.get('helpThisAttempt'),bool) or record.get('allAttemptHelpAccountedFor') is not True:raise ValueError('普通提交须明确本attempt全部帮助身份')
    previous=practice_records(j,c['taskId'],practice_attempt(c))
    prior_help=any(r.get('helpThisAttempt') is True for r in previous)
    if prior_help and not record['helpThisAttempt']:raise ValueError('本普通attempt已受助，不能在累计记录清除')
    stated_help=('lastHelpDay' in record or 'helpEvidenceRef' in record)
    if stated_help and (type(record.get('lastHelpDay')) is not int or not 1<=record['lastHelpDay']<=record['actualDay'] or not record.get('helpEvidenceRef')):raise ValueError('普通最近帮助须成对保存真实日和凭据')
    start=min([resource_day(x['resourceId']) for x in j.get('claims',[]) if x.get('taskId')==c['taskId'] and practice_attempt(x)==practice_attempt(c)] or [record['actualDay']])
    helped=prior_help or record['helpThisAttempt'] or (stated_help and record['lastHelpDay']>=start)
    if helped and (type(record.get('lastHelpDay')) is not int or not 1<=record['lastHelpDay']<=record['actualDay'] or not record.get('helpEvidenceRef')):raise ValueError('普通受助须保存真实帮助日及凭据')
    known=[r['lastHelpDay'] for r in previous if type(r.get('lastHelpDay')) is int and r.get('helpEvidenceRef')]
    if known and helped and record['lastHelpDay']<max(known):raise ValueError('普通attempt最近帮助日不能倒退')
    if record.get('feedbackDay',record['actualDay'])!=record['actualDay']:raise ValueError('普通反馈须属于本段真实日')
    outputs=ordinary_outputs(task);judgements=record.get('outputJudgements')
    if (not record.get('studentOriginalWorkRef') or not isinstance(judgements,list) or len(judgements)!=len(outputs)
            or {x.get('requiredOutput') for x in judgements if isinstance(x,dict)}!=set(outputs)
            or any(not isinstance(x,dict) or x.get('status') not in ('correct','incorrect','unknown','missing','not_submitted')
                or not x.get('reason') or (x.get('status')=='correct' and not x.get('studentExcerpt')) for x in judgements)):
        raise ValueError('普通原答须按完整原问逐项保存判断，未交/错误/不清照实记录')
    if whole and (not record.get('feedbackEvidenceRef') or not isinstance(record.get('wholeRangeCorrect'),bool)
            or not isinstance(record.get('allOriginalRequirementsAccountedFor'),bool)):
        raise ValueError('普通完整提交须保存全部原问核对、对错和反馈凭据')
    correct=bool(whole and retention_correct(dict(requiredOutputs=outputs),record))
    independent=bool(correct and record.get('wholeRangeIndependent') is True and not helped
        and not c.get('continuedAttempt') and c.get('status')!='in_progress')
    source_valid=False
    if c.get('ordinaryRetention') and c.get('retentionEvidence') and c.get('retentionSource') and independent:
        try:source_valid=validate_ordinary_claim(task,record['actualDay'],c['retentionEvidence'],j)==c['retentionSource']
        except ValueError:pass
    passed=bool(independent and source_valid)
    return dict(ordinaryRetention=True,attemptId=practice_attempt(c),claimId=c.get('claimId'),helpThisAttempt=helped,
        wholeRangeCorrect=correct,wholeRangeIndependent=bool(independent and c.get('ordinaryRetention')),
        completeRetentionPassed=passed,retentionPassed=passed,transferPassed=False,firstIndependentPassed=False,
        notNewTrueQuestion=True,notFineTypeMasteryCertification=True)


def required_paper_repair_outcome(c,record,whole):
    correct=bool(paper_repair_reconstructed(c,dict(record,completedRequestedRepair=whole)))
    return dict(requiredPaperRepair=True,purpose='required-paper-repair',claimId=c.get('claimId'),attemptId=practice_attempt(c),
        sourcePaperEventId=c.get('sourceEventId'),
        repairRequiredOutputs=copy.deepcopy(c.get('repairRequiredOutputs',c.get('remainingOutputs',[]))),
        completedRequestedRepair=whole,completedWholeRange=whole,wholeRangeCorrect=correct,repairRangeCorrect=correct,
        completionScope='required-paper-repair-only',notRangeMasteryEvidence=True,wholeRangeIndependent=False)


def record_result(j,record):
    """actualMinutes为本段累计实际用时；身份只能来自已预留任务，不能由提交者替换。"""
    assert positive(record.get('actualMinutes')) and record.get('evidenceRef')
    result=copy.deepcopy(j)
    all_claims=[c for c in result['claims'] if c['taskId']==record['taskId']]
    if len({practice_attempt(c) for c in all_claims})>1 and not (record.get('attemptId') or record.get('claimId')):
        raise ValueError('同题已有多个attempt，提交须显式attemptId或claimId')
    matches=[c for c in all_claims if c['status'] in ('reserved','in_progress')
        and (not record.get('attemptId') or practice_attempt(c)==record['attemptId'])
        and (not record.get('claimId') or c.get('claimId')==record['claimId'])]
    if len(matches)!=1:raise ValueError('没有唯一可记录的本任务预留')
    c=matches[0];day=resource_day(c['resourceId']);eid=c.get('originEventId',c['taskId'])
    if is_baseline_settlement(c):raise ValueError('超时结算只属会计占用，不能提交作答或完成教学')
    if type(record.get('actualDay')) is not int or record['actualDay']!=day:raise ValueError('记录实际日与本段资源日不符')
    if record.get('eventId',eid)!=eid or record.get('rangeId',c['rangeId'])!=c['rangeId']:raise ValueError('提交不能替换预留事件或原问身份')
    if c.get('canonicalQuestionId') and record.get('canonicalQuestionId',c['canonicalQuestionId'])!=c['canonicalQuestionId']:raise ValueError('提交不能替换canonical题身份')
    for key in ('sourceTaskId','sourceAttemptId','practiceMode'):
        if key in record and record[key]!=c.get(key):raise ValueError('提交不能替换预留来源或模式:'+key)
    if record['actualMinutes']<c.get('actualMinutes',0):raise ValueError('累计真实用时不能倒退')
    if rf7_full_retest(eid):record=rf7_execution().normalize_record(eid,record,j,continuation=True)
    whole=record.get('completedWholeRange') is True and record.get('feedbackCompleted') is True
    legacy_paper_resume=c.get('purpose')=='baseline-resume' and EVENTS.get(eid,{}).get('kind')=='paper'
    if whole:concept_completion_checked(eid,record,strict=True)
    if not whole and not record.get('remainingOutputs'):raise ValueError('部分提交须保留具体未交输出')
    ordinary=(c['taskId'] in ORDINARY_TASKS and c.get('purpose',c.get('phase'))=='full-withdrawal-check')
    if c['taskId'] in T4_TASKS and c.get('purpose',c.get('phase'))=='full-withdrawal-check' and not c.get('t4Retention'):raise ValueError('完整保持预留身份缺失，不能降为普通记录')
    outcome=(practice_outcome(j,c,record,whole) if c.get('canonicalQuestionId') else retention_outcome(j,c,record,whole) if c.get('t4Retention')
        else ordinary_outcome(j,c,record,whole) if ordinary else required_paper_repair_outcome(c,record,whole) if c.get('purpose')=='required-paper-repair'
        else dict(notRangeMasteryEvidence=True,wholeRangeIndependent=False))
    if rf7_full_retest(eid):outcome.update({k:record[k] for k in ('rf7FullPractice','wholeRangeCorrect','wholeRangeIndependent','retentionPassed','completeRetentionPassed','firstIndependentPassed','transferPassed','continuedAttempt') if k in record})
    c.update(status='committed' if whole else 'in_progress',actualMinutes=record['actualMinutes'],evidenceRef=record['evidenceRef'])
    if (c.get('canonicalQuestionId') or c.get('t4Retention') or ordinary) and record.get('completedWholeRange') is False and record.get('remainingOutputs'):
        c['continuedAttempt']=True
    if not whole:
        c.update(remainingOutputs=record['remainingOutputs'],lastEstablishedStep=record.get('lastEstablishedStep',''))
        if c.get('purpose')=='baseline-resume':
            if positive(record.get('remainingMinutesEstimate')):c['remainingMinutesEstimate']=record['remainingMinutesEstimate']
            else:c.pop('remainingMinutesEstimate',None)
    canonical=dict(record,eventId=eid,rangeId=c['rangeId'],taskId=c['taskId'],segment=c.get('segment',0))
    # 外部自报不能为其他任务注入独立/保持/迁移资格；原自报保留供追溯。
    flags=('wholeRangeIndependent','retentionPassed','completeRetentionPassed','firstIndependentPassed','transferPassed')
    canonical['submittedOutcomeClaims']={k:record[k] for k in flags if k in record}
    for key in flags:
        if key!='wholeRangeIndependent' or key in outcome:canonical[key]=False
    canonical.update(outcome)
    c.update({k:canonical[k] for k in flags if k in canonical})
    if outcome:
        canonical['totalAttemptMinutes']=record['actualMinutes']+sum(x.get('actualMinutes',0) for x in result['claims']
            if x.get('taskId')==c['taskId'] and practice_attempt(x)==practice_attempt(c)
            and not is_baseline_settlement(x)
            and x is not c and x.get('status') in ('partial_closed','committed')
            and x.get('segment',0)<c.get('segment',0))
    if c.get('purpose')=='baseline-resume' and baseline_event(eid):
        # 结算只是原位段超额的归属，不是第二次学习；净剩段才追加真实总时间。
        original=result.get('baselineUsage',{}).get(eid,{})
        baseline_minutes=original.get('actualMinutes',c.get('priorActualMinutes',0))
        canonical['baselineSegmentMinutes']=baseline_minutes
        canonical['continuationActualMinutes']=canonical.get('totalAttemptMinutes',record['actualMinutes'])
        canonical['totalAttemptMinutes']=baseline_minutes+canonical['continuationActualMinutes']
    if outcome:c.update({k:v for k,v in outcome.items() if k in ('helpThisAttempt','firstIndependentPassed','retentionPassed','transferPassed','t4HelpReceived','completeRetentionPassed')})
    if legacy_paper_resume:
        c['rangeId']=eid+'-NONSTANDARD-CONTINUATION'
        c['standardPaperCompleted']=False
        canonical.update(rangeId=c['rangeId'],completedRequestedContinuation=whole,
            completedWholeRange=False,standardPaperCompleted=False,continuousIndependent=False,
            independentMinutes=0,completionScope='nonstandard-after-interruption-continuation-only',
            sourcePaperEventId=eid,notRangeMasteryEvidence=True)
    result.setdefault('submissionHistory',[]).append(canonical)
    result['partialWork']=[p for p in result.get('partialWork',[]) if not (p.get('taskId')==c['taskId']
        and practice_attempt(p)==practice_attempt(c))]
    if whole and not legacy_paper_resume:result.setdefault('actualCompletions',[]).append(canonical)
    elif not whole:result['partialWork'].append(canonical)
    result['capacityAlerts']=check_journal(result) # 超时保存真实量，阻止新预留，不能抹掉真实超时。
    return result

def day_view(day,j):
    es=[copy.deepcopy(e) for e in LEDGER['events'] if e['day']==day]
    for eid,m in MOVES.items():
        if m['fromDay']==day and early(j,eid) and (eid!='D22-question-09' or first_pair(j)):es=[e for e in es if e['id']!=eid]
        if m['toDay']==day and any(c['taskId']==eid for c in active(j)):
            pos=next(i for i,e in enumerate(es) if e['id']==m['beforeEventId']);es.insert(pos,copy.deepcopy(EVENTS[eid]))
    displaced={x['displacedEventId'] for x in j.get('displacements',[])}
    es=[e for e in es if e['id'] not in displaced]
    for e in es:
        e['resumeFrom']=[p for p in j.get('partialWork',[]) if p.get('eventId')==e['id']]
        measured=j.get('baselineUsage',{}).get(e['id']) or j.get('paperMainUsage',{}).get(e['id'])
        if measured and not (measured.get('completedWholeRange') is True and measured.get('feedbackCompleted') is True):e['resumeFrom'].append(copy.deepcopy(measured))
        e['alreadyActuallyCompleted']=occurred_complete(j,e['id']) or paper_record_complete(j,e['id'])
    window=j.get('dayReadiness',{}).get(str(day),{}).get('windowMinutes')
    short=positive(window) and window<baseline(day,j)
    spec=next(x for x in LEDGER['daily'] if x['day']==day)
    branches=[x for x in spec.get('budgets',[]) if x['window']<=window] if short else []
    branch=copy.deepcopy(max(branches,key=lambda x:x['window'])) if branches else None
    return {'day':day,'events':es,'partialWork':j.get('partialWork',[]),
            'actualWindowMinutes':window,'baselineWindowDeficitMinutes':max(0,baseline(day,j)-window) if positive(window) else None,
            'shortWindowBranch':branch,
            'shortWindowBoundary':'当前真实短窗放不下全日基线；events保留原完整任务，须按shortWindowBranch完整截止并保留具体后移；未完成前置不准推进依赖后继，不授额外训练容量。' if short else None,
            'confirmedBaselineSavingMinutes':max(0,baseline_delta(day,j)),
            'unabsorbedBaselineOverrunMinutes':max(0,-baseline_delta(day,j)),
            'paperMainOverrunMinutes':paper_overrun(day,j),
            'baselineTimingSummaries':{eid:baseline_time_summary(eid,j) for eid,r in j.get('baselineUsage',{}).items()
                if r.get('actualDay')==day or any(c.get('originEventId')==eid and c.get('purpose')=='baseline-resume'
                    and resource_day(c['resourceId'])==day for c in active(j))},
            'capacityAlerts':check_journal(j),
            'resumeTasks':[c for c in active(j) if c.get('status')=='in_progress' or (c.get('phase')=='resume' and c.get('status')=='reserved' and resource_day(c['resourceId'])==day)],
            'additionalClaims':[c for c in active(j) if resource_day(c['resourceId'])==day and c['phase']!='forward-whole'],
            'priorityRetentionOpportunities':[copy.deepcopy(r) for r in T4_PLAN['routes'] if r['day']==day and r['taskId'] not in rf7_fixed_legacy_tasks()],
            'protectedPaperRepairRemainingMinutes':paper_guard_hold(PAPER_POOLS[day],j) if day in PAPER_POOLS else 0,
            'note':'原问已做片段从partialWork继续，不能重置或授整题完成；补救/训练不与原槽重复计时。'}

def transact(transform):
    state=read(ROOT/'学习记录/系统状态.json')
    if state.get('formalTeachingStarted') is not True:raise ValueError('正式未开课，不写真实预留/学习账')
    if state.get('activeMaintenance',{}).get('overallAccepted') is not True:raise ValueError('当前准备修订未验收，不运行新分支')
    lock=JOURNAL.with_suffix('.lock');fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    try:
        j=read(JOURNAL);new=transform(j);tmp=JOURNAL.with_name(JOURNAL.name+'.'+uuid.uuid4().hex+'.pending')
        tmp.write_text(json.dumps(new,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');os.replace(tmp,JOURNAL)
        return new
    finally:os.close(fd);lock.unlink()

if __name__=='__main__':
    # 只配置CLI数学正文的UTF-8管道；导入不改变宿主输出流。
    import sys
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['view','select','reserve','forward','displace','resume','record','record-baseline','record-paper-main','required-paper-repair','practice','practice-view','retention-view']);ap.add_argument('--day',type=int);ap.add_argument('--route');ap.add_argument('--task');ap.add_argument('--attempt');ap.add_argument('--record');args=ap.parse_args()
    if args.mode=='view':result=day_view(args.day,read(JOURNAL))
    elif args.mode=='select':result=select(args.day,read(EVIDENCE),read(JOURNAL))
    elif args.mode=='forward':result=transact(lambda j:reserve_forward(args.day,j))
    elif args.mode=='displace':
        request=read(args.record);result=transact(lambda j:reserve_displacement(args.route,j,request['repairMinutes']))
    elif args.mode=='resume':
        request=read(args.record);result=transact(lambda j:reserve_resume(request['taskId'],args.day,request['resourceId'],request['remainingMinutes'],j,request['evidenceRef']))
    elif args.mode=='record-baseline':result=transact(lambda j:record_baseline(j,read(args.record)))
    elif args.mode=='record-paper-main':result=transact(lambda j:record_paper_main(j,read(args.record)))
    elif args.mode=='required-paper-repair':result=transact(lambda j:reserve_required_paper_repair(args.day,j,read(args.record)))
    elif args.mode=='practice':
        request=read(args.record);result=transact(lambda j:reserve_practice(request['taskId'],args.day,j,request))
    elif args.mode=='practice-view':result=practice_view(args.task,read(JOURNAL),args.attempt)
    elif args.mode=='retention-view':result=retention_view(args.task,read(JOURNAL))
    elif args.mode=='reserve':
        result=transact(lambda j:reserve_selection(args.day,read(EVIDENCE),j))
    else:
        record=read(args.record);result=transact(lambda j:record_result(j,record))
    print(json.dumps(result,ensure_ascii=False,indent=2))
