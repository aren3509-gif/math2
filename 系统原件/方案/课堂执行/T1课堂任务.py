"""把当前整题、完整讲解、规范核答和适用框架装成一个教师任务。

不生成数学答案，不发送，不记录学习事实。学生负载只取 studentPayload。
prepare --event ID --range ID [--context 真实依据.json]
review --record 批改证据.json：检查交付范围/帮助/模糊手写等可机械核查的边界。
语义是否正确、讲法是否清楚仍由教师读原答逐式核验，程序不替代数学判断。
"""
from pathlib import Path
import argparse, hashlib, json, math, re

ROOT=Path(__file__).resolve().parents[2]
def read(rel):return json.loads((ROOT/rel).read_text(encoding='utf-8-sig'))
def source(rel):
    p=(ROOT/rel).resolve()
    if ROOT.resolve() not in p.parents or not p.is_file():raise ValueError('当前来源缺失或越界:'+rel)
    return {'path':p.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'text':p.read_text(encoding='utf-8-sig')}
def digest(value):return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def section(text,heading):
    """精确取已人工写成的一个课堂段落；不推断或生成讲解。"""
    pattern=r'^## '+re.escape(heading)+r'\s*\n(.*?)(?=^## |\Z)'
    matches=re.findall(pattern,text,re.M|re.S)
    if len(matches)!=1:raise ValueError('课堂段落标题缺失或重复:'+heading)
    return re.sub(r'<!--.*?-->','',matches[0],flags=re.S).strip()
def student_question_text(question):
    """恢复后原安装图链映射当前副本；来源原文与哈希不改。"""
    original=Path(r'D:\ChatGPT\数二手册\带学系统').resolve()
    def replace(match):
        target=match[1].strip('<> ')
        if target.startswith(('https:','http:','data:','#')):return match[0]
        p=Path(target)
        if not p.is_absolute():p=(ROOT/question['path']).parent/p
        p=p.resolve()
        if ROOT.resolve() not in p.parents:
            try:p=(ROOT/p.relative_to(original)).resolve()
            except ValueError:raise ValueError('题面资源越界') from None
        if ROOT.resolve() not in p.parents or not p.is_file():raise ValueError('当前题面资源缺失或越界')
        return ']('+p.as_posix()+')'
    return re.sub(r'\]\(([^\n]+?)\)',replace,question['text'])
def done(context,eid,runtime):
    # 首教后问与训练资格共用同一实际账判定；已知错不能被证据不足的新完成标志抹掉。
    return runtime.paper_record_complete(context,eid) or runtime.complete(context,eid)

def teaching_sequence(route_mode,protection_kind=None):
    """教师操作顺序与实际取题路线一致；净题先做阶段不先讲专属选法。"""
    ending='有帮助就据实记帮助；新讲/当场正确不授保持、迁移或考试稳定。'
    sequences={
        'paper_day_wait':[
            '教师先核当天整卷主块、实际休整和必要补救，再核公开原问的足额位置。',
            '未取得位置时保留未完成，重新核到真实窗口后再取题。'],
        'independent_clean':[
            '开场只说明当前原问所求、需提交的全部内容与必要过程，不给类型标签、专属方法或第一笔。',
            '仅发送studentPayload中的完整净题，让学生先独立动笔；教师正文、核答、框架和路线指引均留在教师侧。',
            '等待当前原问完整提交或学生真实求助；未提交也未求助时不提前讲选法、第一笔或专属提示。',
            '完整提交后先读原答逐项核全部所求；正确异解沿原路线，模糊手写只核不清处。若真实求助，先查题面、术语或表达的最早断点，必要解释后接回同一原问，受助部分照实保留。',
            '本问全部内容提交后给同一顺序的完整规范答案；分别给本题复盘、小节总结、类型适用条件；已完整独立做对不重复示范每一笔。',ending],
        'first_teaching':[
            '开场就当前所求说明学完能做什么；就近显示本题完整对象。',
            '真实必要前置未通，先按当前正文补最早断点，再从已给条件接到本题选法和第一笔；当前要用的术语与限制当场说明。',
            '每轮讲一个连贯小目标，停在能实际接手的位置；不提前附规范答案，不把首教后接手标为无提示独立。',
            '先读原答逐项核全部所求；正确异解沿原路线，模糊手写只核不清处。',
            '本问完整提交后给同一顺序的完整规范答案；分别给本题复盘、小节总结、类型适用条件。',ending],
        'protected_wait':[
            '尚无本卷完整提交依据；本教师任务卡、正文、核答、框架及关联路线均不得向学生显示。',
            '按现行整卷入口和保护条件取完整无解答试卷，先完成整卷独立作答及提交；本卡studentPayload为空，不用本卡先教一问或给提示。',
            '收到本卷真实完整提交后重新取当前任务，再按真实答卷讲评；保护期间遇阻仍保留原答与真实帮助边界。',ending],
        'protected_review':[
            '先核本卷真实完整提交依据，再就本问完整所求逐项读原答；本教师卡仍不整卡发送。',
            '按真实错误、缺项或不清处选择最早断点；完整正确且依据齐的部分不制造错误、不重复长讲。',
            '需要补讲时才按当前正文把条件接到选法和第一笔，再给一个连贯接手；缺必要前置先补，不把讲后接手授独立。',
            '核完本问全部输出后给同序完整规范答案，分别给本题复盘、小节总结和类型适用条件；后续撤提示重做须重新取完整净题并据实核帮助。',ending]}
    if protection_kind=='specified_independent_question':
        sequences['protected_wait']=[
            '尚无本题完整提交依据；本教师任务卡、正文、核答、框架及关联路线均不得向学生显示。',
            '按现行指定独立题入口释放本题完整净题及原图，只要求该题完整独立作答和提交；本卡studentPayload为空，不用教师卡先讲方法。',
            '收到本题真实完整提交后重新取当前任务，按该题原答核全部所求；本题独立身份不要求先完成其所在年份整卷。',ending]
        sequences['protected_review']=[
            '先核本题真实完整提交依据，再按本题完整所求逐项读原答；本教师卡仍不整卡发送。',
            '按真实错误、缺项或不清处选择最早断点；完整正确且依据齐的部分不制造错误、不重复长讲。',
            '需要补讲时才按当前正文把条件接到选法和第一笔，再给一个连贯接手；缺必要前置先补，不把讲后接手授独立。',
            '核完本题全部输出后给同序完整规范答案，分别给本题复盘、小节总结和类型适用条件；后续撤提示重做另核最近帮助。',ending]
    if route_mode not in sequences:raise ValueError('未知课堂路线:'+route_mode)
    return sequences[route_mode]

def prepare(event_id,range_id,context=None):
    context=context or {};ledger=read('方案/覆盖与容量/逐日执行事件.json')
    state=read('学习记录/系统状态.json')
    formal=state.get('formalTeachingStarted') is True
    formal_facts=read('资料/教学备课母本/N1训练与补救/S2实际占用账.json') if formal else {}
    e=next((x for x in ledger['events'] if x['id']==event_id),None)
    if not e or range_id not in e.get('rangeIds',[]):raise ValueError('原问不属于当前事件')
    if e['kind']=='retest':raise ValueError('复验必须按训练执行索引retests的cleanDelivery、teacherAnswer和完整/局部范围取用；本入口不把局部复验改成完整原问')
    idx=read('资料/教学备课母本/N1训练与补救/训练执行索引.json')
    matches=[m for t in idx['types'] for m in t['sequence'] if m['rangeId']==range_id]
    if len(matches)!=1:raise ValueError('当前原问没有唯一讲练来源')
    m=matches[0];effective=read('资料/教学备课母本/有效备课修订.json')['ranges']
    override=effective.get(range_id,effective.get(m['parentId'],{}))
    question=source(m['cleanQuestion']);answer=source(m['answer'])
    approved={'M2-2017-Q01-WHOLE':'资料/教学备课母本/首课与前五天/2017Q01-完整认可讲解与答卷框架.md',
              'M2-2023-Q22-P01':'资料/教学备课母本/首课与前五天/2023Q22P01-矩阵入门完整试课讲解.md'}
    lesson=source(approved.get(range_id,override.get('classroomDraft',m['answer'])))
    staged=None
    if override.get('classroomStages'):
        mapping=source(override['classroomStages']);spec=json.loads(mapping['text'])
        if spec['rangeId']!=range_id or spec['eventId']!=event_id or spec['classroomDraft']!=lesson['path']:
            raise ValueError('分阶段正文与当前任务身份不一致')
        if spec['draftSHA256']!=lesson['sha256']:raise ValueError('分阶段正文已变化，须复核映射')
        staged={'mapping':mapping,'stages':[],'teacherOnly':True,'releasePolicy':spec['releasePolicy']}
        for stage in spec['stages']:
            staged['stages'].append(dict(stage,teachingText=section(lesson['text'],stage['teachingHeading']),
                handoffText=section(lesson['text'],stage['handoffHeading'])))
        answer=dict(lesson,text=section(lesson['text'],spec['normativeAnswerHeading']),sectionHeading=spec['normativeAnswerHeading'])
        staged['afterWholeSubmission']={k:section(lesson['text'],spec[k]) for k in ('reviewHeading','summaryHeading','frameworkHeading')}
        staged['remediationText']=section(lesson['text'],spec['remediationHeading'])
    import importlib.util
    runtime_path=ROOT/'资料/教学备课母本/N1训练与补救/S2训练执行.py'
    spec=importlib.util.spec_from_file_location('t4_first_teaching_evidence',runtime_path)
    runtime=importlib.util.module_from_spec(spec);spec.loader.exec_module(runtime)
    deps=list(dict.fromkeys(m.get('prerequisites',[])+e.get('knowledgePrerequisiteEventIds',[])+e.get('budgetDependsOnEventIds',[])))
    missing=[x for x in deps if not done(formal_facts,x,runtime)]
    paper_day_question = e['kind'] == 'question' and e['day'] in runtime.PAPER_DAYS
    delivery_blocked = paper_day_question and (not formal or missing
        or state['activeMaintenance'].get('overallAccepted') is not True
        or not runtime.paper_day_question_ready(event_id,formal_facts))
    submitted=context.get('submittedEvidence',{}).get(m['parentId'])
    protection_identity=None
    if m['protected']:
        parent=next((q for q in read('资料/课堂题面/题面索引.json')['parents'] if q['parentId']==m['parentId']),None)
        paper_events=[x for x in ledger['events'] if x['kind']=='paper' and range_id in x.get('rangeIds',[])]
        specified=m['parentId'] in state['protection']['specificIndependentParents']
        if not parent or not parent['protected'] or parent['path']!=question['path'] or bool(paper_events)==bool(specified):
            raise ValueError('当前保护来源未唯一对应整卷或指定独立题')
        protection_identity={'kind':'specified_independent_question' if specified else 'reserved_whole_paper',
            'parentId':m['parentId'],'cleanQuestion':question['path'],
            'source':'学习记录/系统状态.json#protection与资料/课堂题面/题面索引.json及当前整卷事件范围'}
        if paper_events:protection_identity['paperEventId']=paper_events[0]['id']
        route_mode='protected_review' if submitted else 'protected_wait'
        route=('先按现行指定独立题入口取本题完整净题并独立提交；教师卡不向学生显示' if specified else
               '先完整整卷独立提交；教师备课卡不向学生显示') if not submitted else '按本题真实答卷讲评与返回'
    elif delivery_blocked:
        route_mode='paper_day_wait'
        route='先完成当日整卷主块和真实休整，核足额后段窗口及必要前置，再发本公开原问。'
    elif missing:
        route_mode='first_teaching'
        route='先按当前正文教必要前置及本题，再给一个连贯接手；不把缺前置试做当独立迁移'
    else:
        route_mode='independent_clean'
        route='完整净题先接手；这一次作答就是原计划动笔，遇阻补最早断点，不再重复做一次诊断'
    frame=override.get('effectiveAnswerFramework',m.get('rangeSpecificFramework'))
    if staged:frame=staged['afterWholeSubmission']['frameworkHeading']
    if not frame:raise ValueError('缺本原问适用框架')
    payload=None if delivery_blocked or (m['protected'] and not submitted) else {
        'questionIds':[m['parentId']],'phase':'teaching' if missing else 'independent','text':student_question_text(question),
        'currentScope':range_id,'request':'请完成当前原问要求的全部内容，并给出必要过程。'}
    if payload and submitted:payload['submittedEvidence']={m['parentId']:submitted}
    # 教师资料仅供本轮实际核读；不把源路径/框架/方法标签夹进净题负载。
    result={'teacherOnly':True,'eventId':event_id,'rangeId':range_id,'day':e['day'],'minutes':e['minutes'],
        'formalTeachingStarted':formal,'mayDeliverFormalLesson':formal and not delivery_blocked and state['activeMaintenance'].get('overallAccepted') is True,
        'requiredOutputs':m['requiredOutputs'],'formalPrerequisiteEventIds':deps,'missingFormalPrerequisites':missing,'route':route,
        'effectiveRevision':override,'effectiveRevisionAuthority':'与正文共同使用；冲突时使用已核现行补正，不能只读旧正文。',
        'question':question,'lesson':lesson,'answerAfterSubmission':answer,'frameworkAfterSubmission':frame,
        'failureReturn':m['failureReturn'],'studentPayload':payload,
        'teachingRoute':route_mode,'teachingSequence':teaching_sequence(route_mode,(protection_identity or {}).get('kind')),
        'notLearningFacts':True}
    if protection_identity:result['protectionIdentityTeacherOnly']=protection_identity
    if staged:result['stagedDelivery']=staged
    # 同一原问首次讲练就保留后来完整保持所需的实际原答粒度；核对清单只属教师。
    candidates=[t for t in runtime.T4_TASKS.values() if t['rangeId']==range_id and t['taughtSourceEventId']==event_id]
    if candidates:
        if len(candidates)!=1:raise ValueError('同一原问的完整保持包不唯一')
        task=candidates[0];package=runtime.retention_package(task)
        result['requiredOutputs']=package['requiredOutputs']
        result['fullRetentionPreparationTeacherOnly']={
            'taskId':task['taskId'],'package':source(task['t4PriorityPackage']),
            'recordFields':['studentOriginalWorkRef','outputJudgements','allOriginalRequirementsAccountedFor',
                'allAttemptHelpAccountedFor','helpThisAttempt','wholeRangeCorrect','feedbackEvidenceRef','lastHelpDay','helpEvidenceRef'],
            'instruction':'首次实际批改逐项核原答并据实记帮助；当前正确可为将来保持提供来源，不能预授独立、保持或迁移。缺问/错问/不清照实保存，不用全勾选代替数学核对。'}
    result['baselineRecordContractTeacherOnly']={
        'tool':'T1课堂任务.py baseline-record --record 实际逐项批改.json（只转接不写账）',
        'mapping':{'studentOriginalWorkRef':'submissionEvidenceRef，必须可回读实际原答',
            'allRequiredOutputsChecked':'allOriginalRequirementsAccountedFor加全部输出逐项判断，和全对分开',
            'wholeRangeCorrect':'由全部实际输出判断是否correct派生；review通过本身不表示全对'},
        'actualFieldsRequired':['actualDay','actualMinutes','timingBasis','completedWholeRange','feedbackCompleted',
            'allAttemptHelpAccountedFor','helpThisAttempt','feedbackEvidenceRef'],
        'helpFields':'受助时须lastHelpDay和helpEvidenceRef；实际首教/接手帮助照实记录。',
        'resumeFields':'未完若已有完整净剩及反馈的正分钟估计，以remainingMinutesEstimate转接；缺估计仍保存真实原答，但不取得同/跨日续做资格。原位计时更正凭据baselineTimingCorrectionEvidenceRef原样转接。',
        'next':'读回转接结果后用S2 record-baseline存入唯一账；错误原答仍保存，不自动授保持/迁移。'}
    result['sourceFingerprint']=digest(dict(sources={k:result[k]['sha256'] for k in ('question','lesson','answerAfterSubmission')},
        effectiveRevision=override,requiredOutputs=result['requiredOutputs'],framework=frame,day=e['day'],eventId=event_id,
        fullRetentionPackage=result.get('fullRetentionPreparationTeacherOnly',{}).get('package',{}).get('sha256'),
        stagedMapping=staged['mapping']['sha256'] if staged else None))
    if lesson['path']==answer['path'] and lesson['text']==answer['text']:
        result['lesson']={k:v for k,v in lesson.items() if k!='text'}
        result['lesson']['fullTextAt']='answerAfterSubmission.text（同一个已核文件，只显示一份）'
    # 路线只附教师私有指引；学生净题、原问范围和预算沿用上面的现行结果。
    import runpy
    result['originalActionRouteTeacherGuide']=runpy.run_path(str(ROOT/'方案/课堂执行/T3原题路线.py'))['attach'](ROOT,dict(result,requiredOutputs=m['requiredOutputs']))
    if result.get('originalActionRouteTeacherGuide') and result.get('fullRetentionPreparationTeacherOnly'):
        result['originalActionRouteTeacherGuide']['completeOutputJudgementsForThisAttempt']=result['requiredOutputs']
    return result

def review(record):
    """核教师是否真的逐项评过；不以全勾选代替正确性复核。"""
    errors=[]
    try:card=prepare(record['eventId'],record['rangeId'],record.get('context'))
    except (KeyError,ValueError) as exc:return {'passed':False,'errors':[str(exc)]}
    if record.get('sourceFingerprint')!=card['sourceFingerprint']:errors.append('来源已变或未绑定当前来源')
    if not record.get('submissionEvidenceRef') or not record.get('studentOriginalWork'):errors.append('缺实际原答，不可只凭末尾答案批改')
    if record.get('requiredOutputsFromSource')!=card['requiredOutputs']:errors.append('所求范围与当前原问不一致')
    judgements=record.get('outputJudgements',[])
    if not judgements:errors.append('没有逐项核所求')
    required=card['requiredOutputs'] if isinstance(card['requiredOutputs'],list) else [card['requiredOutputs']]
    if (len(judgements)!=len(required) or {x.get('requiredOutput') for x in judgements if isinstance(x,dict)}!=set(required)):
        errors.append('逐项判断须覆盖本原问全部所求且不重复；不能用一项正确替代整问')
    for a in judgements:
        if a.get('status') not in ('correct','incorrect','missing','unclear'):errors.append('判断状态不合法')
        if not a.get('requiredOutput') or not a.get('reason'):errors.append('缺当前输出或数学核对理由')
        if a.get('status') in ('correct','incorrect') and not a.get('studentExcerpt'):errors.append('对错判断没有对应原答')
    if record.get('allOriginalRequirementsAccountedFor') is not True:errors.append('未核全原问输出')
    if not record.get('mathematicalReviewEvidence'):errors.append('缺教师逐式核算/合法条件检查记录')
    all_correct=bool(judgements) and all(x.get('status')=='correct' for x in judgements)
    if record.get('wholeRangeCorrect') is True and not all_correct:errors.append('存在漏答/不清/错误，不能授整问全对')
    if record.get('equivalentAlternativeRejected') is True:errors.append('合法等价异解不能仅因不同于参考路线判错')
    if any(x.get('status')=='unclear' for x in judgements) and not record.get('clarificationAt'):errors.append('只核关键歧义，不把字迹不清当数学错误')
    if any(x.get('status') in ('incorrect','missing') for x in judgements) and not record.get('nextCompleteHandoff'):errors.append('纠错后没有接回明确任务')
    if record.get('wholeRangeIndependent') and (record.get('helpThisAttempt') or not record.get('allAttemptHelpAccountedFor')):errors.append('受助或帮助史不明，不能授整问独立')
    if record.get('retentionPassed'):
        if not record.get('wholeRangeIndependent') or not all_correct:errors.append('保持证据须是完整独立正确')
        last=record.get('lastHelpDay');now=record.get('actualDay')
        if type(last) is not int or type(now) is not int or now<=last:errors.append('同日重建不是异日保持')
    if record.get('transferPassed'):
        if record.get('sameParentAsEarlierTask') is not False:errors.append('同父题不算不同题迁移')
        if not record.get('wholeRangeIndependent') or not all_correct or record.get('wholeRangeCorrect') is not True:errors.append('完整迁移须整问独立正确，不能用局部、漏项或受助授予')
    if record.get('officialStepPoints') is not None and not record.get('officialScoringSource'):errors.append('无官方细分依据不得编步骤分')
    return {'passed':not errors,'errors':errors,'onlyScopeAndEvidenceChecked':True,
            'mathematicalCorrectnessCertified':False,'learningRecordWritten':False}

def baseline_record(record):
    """把真实T1批改转为同一原问的首教来源；纯函数，不写任何学习账。"""
    verdict=review(record)
    if not verdict['passed']:raise ValueError('批改未核全当前原问：'+str(verdict['errors']))
    day=record.get('actualDay');minutes=record.get('actualMinutes')
    if type(day) is not int or not 1<=day<=30 or type(minutes) not in (int,float) or minutes<=0:
        raise ValueError('必须给真实自然日和实际用时')
    if record.get('timingBasis') not in ('timer','learner_report'):
        raise ValueError('实际用时须有计时或学生报告依据，不能用消息间隔代替')
    for key in ('completedWholeRange','feedbackCompleted','helpThisAttempt'):
        if not isinstance(record.get(key),bool):raise ValueError('须明确实际完成/反馈/帮助：'+key)
    if record.get('allAttemptHelpAccountedFor') is not True:raise ValueError('本次帮助尚未核清')
    if not record['helpThisAttempt'] and (record.get('helpEvidenceRef') or record.get('lastHelpDay') is not None):
        raise ValueError('本次帮助凭据与无帮助标记矛盾；既往接触史另记，不能混作本次无提示')
    if record['feedbackCompleted'] and not record.get('feedbackEvidenceRef'):raise ValueError('缺真实反馈凭据')
    if record['helpThisAttempt']:
        hd=record.get('lastHelpDay')
        if type(hd) is not int or not 1<=hd<=day or not record.get('helpEvidenceRef'):
            raise ValueError('受助须最近真实帮助日和凭据')
    judgements=record['outputJudgements'];correct=all(x['status']=='correct' for x in judgements)
    if 'wholeRangeCorrect' in record and record['wholeRangeCorrect']!=correct:
        raise ValueError('整问全对标记与逐项原答判断矛盾，先核实际缺项')
    result=dict(eventId=record['eventId'],rangeId=record['rangeId'],actualDay=day,actualMinutes=minutes,timingBasis=record['timingBasis'],
        evidenceRef=record['submissionEvidenceRef'],studentOriginalWorkRef=record['submissionEvidenceRef'],
        completedWholeRange=record['completedWholeRange'],feedbackCompleted=record['feedbackCompleted'],
        feedbackEvidenceRef=record.get('feedbackEvidenceRef'),feedbackDay=day,
        allRequiredOutputsChecked=True,allOriginalRequirementsAccountedFor=True,
        wholeRangeCorrect=correct,allAttemptHelpAccountedFor=True,helpThisAttempt=record['helpThisAttempt'],
        wholeRangeIndependent=record.get('wholeRangeIndependent') is True and not record['helpThisAttempt'],
        outputJudgements=judgements,mathematicalReviewEvidence=record['mathematicalReviewEvidence'],
        sourceFingerprint=record['sourceFingerprint'])
    if 'remainingMinutesEstimate' in record:
        value=record['remainingMinutesEstimate']
        if type(value) not in (int,float) or not math.isfinite(value) or value<=0:
            raise ValueError('完整净剩估时须为有限正分钟，未知时不填且不授续做资格')
    if 'baselineTimingCorrectionEvidenceRef' in record and (not isinstance(record['baselineTimingCorrectionEvidenceRef'],str)
            or not record['baselineTimingCorrectionEvidenceRef'].strip()):
        raise ValueError('原位计时更正须可定位的真实凭据')
    for key in ('lastHelpDay','helpEvidenceRef','remainingOutputs','lastEstablishedStep',
                'remainingMinutesEstimate','baselineTimingCorrectionEvidenceRef'):
        if key in record:result[key]=record[key]
    return result

if __name__=='__main__':
    # 只配置CLI数学正文的UTF-8管道；导入不改变宿主输出流。
    import sys
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['prepare','review','baseline-record']);ap.add_argument('--event');ap.add_argument('--range');ap.add_argument('--context');ap.add_argument('--record');a=ap.parse_args()
    external=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
    result=prepare(a.event,a.range,external(a.context) if a.context else None) if a.mode=='prepare' else (baseline_record(external(a.record)) if a.mode=='baseline-record' else review(external(a.record)))
    print(json.dumps(result,ensure_ascii=False,indent=2))
