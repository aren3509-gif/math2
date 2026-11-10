"""EV5-02/03定向运行；全部学习场景仅为内存夹具，绝不写真账。"""
from pathlib import Path
import copy, hashlib, importlib.util, json, sys
from unittest.mock import patch
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[4]
B='资料/教学备课母本/N1训练与补救/'
HERE=Path(__file__).resolve().parent


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def run():
    watched=[B+'S2实际占用账.json',B+'S2训练实证.json','学习记录/系统状态.json','学习记录/学习事件记录.md']
    digest=lambda p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
    before={p:digest(p) for p in watched}
    s=module('ev5_s2',ROOT/(B+'S2训练执行.py'))
    n=module('ev5_n1',ROOT/'方案/课堂执行/N1发送负载核验.py')
    checks=[]
    def check(name,value):
        if not value:raise AssertionError(name)
        checks.append(name)
    def refuses(name,call):
        try:call()
        except (ValueError,AssertionError,KeyError):checks.append(name);return
        raise AssertionError('未拒绝：'+name)
    def inspect(payload,j):
        original=Path.read_text
        def read(path,*args,**kwargs):
            if path.resolve()==s.JOURNAL.resolve():return json.dumps(j,ensure_ascii=False)
            return original(path,*args,**kwargs)
        with patch.object(Path,'read_text',read):return n.inspect(payload)
    task=s.ORDINARY_TASKS['S2-V03'];outputs=s.ordinary_outputs(task)
    def fixture(day=24):
        j=dict(claims=[],actualCompletions=[],submissionHistory=[],partialWork=[],displacements=[],baselineUsage={},paperMainUsage={},dayReadiness={})
        for d in range(1,31):
            j['dayReadiness'][str(d)]=dict(windowMinutes=300,baselineTasksOnTrack=True,noBlockingDebt=True,
                higherPriorityNeedsChecked=True,evidenceRef='TEST_ONLY-ready-'+str(d))
        for eid in task['prerequisites']+[task['taughtSourceEventId']]:
            e=s.EVENTS[eid]
            j['actualCompletions'].append(dict(eventId=eid,actualDay=e['day'],actualMinutes=e['minutes'],evidenceRef='TEST_ONLY-source-'+eid,
                rangeId=task['rangeId'] if eid==task['taughtSourceEventId'] else eid,
                completedWholeRange=True,feedbackCompleted=True,studentOriginalWorkRef='TEST_ONLY-original-'+eid,
                feedbackEvidenceRef='TEST_ONLY-feedback-'+eid,wholeRangeCorrect=True,allRequiredOutputsChecked=True))
        source=j['actualCompletions'][-1]
        evidence=dict(tasks={'S2-V03':dict(evidenceRef='TEST_ONLY-need',formalComplete=True,allPrerequisitesActuallyReady=True,
            needsFullWithdrawalCheck=True,fullEstimateIncludesFeedback=True,lastTaughtDay=16,lastHelpDay=16,
            sourceEvidenceRef=source['evidenceRef'],helpEvidenceRef=source['feedbackEvidenceRef'],actualCompleteMinutesEstimate=18)})
        return j,evidence
    def record(c,**changes):
        d=s.resource_day(c['resourceId'])
        r=dict(taskId=c['taskId'],claimId=c['claimId'],attemptId=c['attemptId'],actualDay=d,actualMinutes=c['minutes'],evidenceRef='TEST_ONLY-answer-'+c['claimId'],
            studentOriginalWorkRef='TEST_ONLY-original-answer',completedWholeRange=True,feedbackCompleted=True,
            feedbackEvidenceRef='TEST_ONLY-feedback-'+str(d),allAttemptHelpAccountedFor=True,helpThisAttempt=False,
            allOriginalRequirementsAccountedFor=True,wholeRangeCorrect=True,wholeRangeIndependent=True,
            outputJudgements=[dict(requiredOutput=o,status='correct',studentExcerpt='TEST_ONLY对应原答',reason='TEST_ONLY逐项核对') for o in outputs])
        r.update(changes);return r

    # 原发现脚本中的两条红例，直接执行修改前程序正文，运行根仍为当前根。
    old={}
    for key,rel in [('s',B+'S2训练执行.py'),('n','方案/课堂执行/N1发送负载核验.py')]:
        ns={'__file__':str(ROOT/rel),'__name__':'ev5_before_'+key}
        exec(compile((HERE/'修改前'/rel).read_text(encoding='utf-8-sig'),str(HERE/'修改前'/rel),'exec'),ns)
        old[key]=ns
    redj=old['s']['read'](s.JOURNAL);redj['dayReadiness']['24']=fixture()[0]['dayReadiness']['24']
    rede=dict(tasks={'S2-V03':dict(evidenceRef='TEST_ONLY',formalComplete=True,allPrerequisitesActuallyReady=True,
        needsFullWithdrawalCheck=True,fullEstimateIncludesFeedback=True,lastTaughtDay=16,lastHelpDay=16,actualCompleteMinutesEstimate=18)})
    redcard=old['s']['select'](24,rede,redj)
    check('修改前红例实际复现：无真实预留的普通负载通过',old['n']['inspect'](redcard['studentPayload'])['pass'])
    redj=old['s']['reserve_selection'](24,rede,redj)
    redrec=dict(taskId='S2-V03',actualDay=24,actualMinutes=18,evidenceRef='TEST_ONLY-错误原答',completedWholeRange=True,
        feedbackCompleted=True,studentOriginalWorkRef='TEST_ONLY-错误原答',helpThisAttempt=True,wholeRangeCorrect=False,
        wholeRangeIndependent=True,retentionPassed=True)
    oldsaved=old['s']['record_result'](redj,redrec)['submissionHistory'][-1]
    check('修改前红例实际复现：受助错误与独立保持矛盾原样保存',oldsaved['helpThisAttempt'] and not oldsaved['wholeRangeCorrect'] and oldsaved['wholeRangeIndependent'] and oldsaved['retentionPassed'])
    check('修后同一口头来源不能选普通任务',s.select(24,rede,fixture()[0] | {'actualCompletions':[]}) is None)

    j,e=fixture();candidate=s.select(24,e,j)
    check('普通V03有真实来源与完整18分钟候选',candidate and candidate['taskId']=='S2-V03' and candidate['minutes']==18)
    check('普通V03候选已带三字段及全部原问要求',all(candidate['studentPayload'].get(k) for k in ('s2TaskId','s2ClaimId','s2EvidenceFingerprint')) and task['completeRequiredOutputs'] in candidate['studentPayload']['request'])
    check('修后候选未预留N1拒绝',not inspect(candidate['studentPayload'],j)['pass'])
    reserved=s.reserve_selection(24,e,j);claim=reserved['claims'][-1];payload=s.retention_view('S2-V03',reserved)['studentPayload']
    check('真实普通预留与通用retention_view和N1接通',inspect(payload,reserved)['pass'])
    check('普通净题只包含本题题面/原问要求及三身份字段',set(payload)=={'questionIds','phase','text','request','s2TaskId','s2ClaimId','s2EvidenceFingerprint'})
    for key in ('s2TaskId','s2ClaimId','s2EvidenceFingerprint','request','text'):
        p=copy.deepcopy(payload);p.pop(key)
        check('普通负载缺'+key+'拒绝',not inspect(p,reserved)['pass'])
    p={k:v for k,v in payload.items() if k not in ('s2TaskId','s2ClaimId','s2EvidenceFingerprint')}
    check('普通负载同时删三绑定仍拒绝',not inspect(p,reserved)['pass'])
    for name,request in [('末尾换行',p['request']+'\n'),('前后半角空白',' \t'+p['request']+' \n'),
            ('全角空白','\u3000'+p['request'].replace('\n','\u3000')+'\u3000'),('半角冒号变体',p['request'].replace('：',':'))]:
        check('普通去掉三绑定再改'+name+'仍拒绝',not inspect(dict(p,request=request),j)['pass'])
    a01=s.ORDINARY_TASKS['S2-A01'];aj,_=fixture();aj['actualCompletions']=[]
    for eid in a01['prerequisites']+[a01['taughtSourceEventId']]:
        event=s.EVENTS[eid];aj['actualCompletions'].append(dict(eventId=eid,actualDay=event['day'],actualMinutes=event['minutes'],evidenceRef='TEST_ONLY-A01-source-'+eid,
            completedWholeRange=True,feedbackCompleted=True,studentOriginalWorkRef='TEST_ONLY-A01-original',feedbackEvidenceRef='TEST_ONLY-A01-feedback',wholeRangeCorrect=True,allRequiredOutputsChecked=True))
    ae=copy.deepcopy(e);ae['tasks']={'S2-A01':dict(ae['tasks']['S2-V03'],lastTaughtDay=17,lastHelpDay=17,
        sourceEvidenceRef=aj['actualCompletions'][-1]['evidenceRef'],helpEvidenceRef='TEST_ONLY-A01-feedback')}
    ac=s.select(24,ae,aj);ap={k:v for k,v in ac['studentPayload'].items() if k not in ('s2TaskId','s2ClaimId','s2EvidenceFingerprint')}
    check('独审A01去三身份再加请求末尾换行反例拒绝',not inspect(dict(ap,request=ap['request']+'\n'),aj)['pass'])
    for key in ('s2TaskId','s2ClaimId','s2EvidenceFingerprint','request','text','phase'):
        p=copy.deepcopy(payload);p[key]='TEST_ONLY-tampered'
        check('普通负载篡改'+key+'拒绝',not inspect(p,reserved)['pass'])
    canceled=copy.deepcopy(reserved);canceled['claims'][-1]['status']='canceled'
    check('已取消旧槽普通负载拒绝',not inspect(payload,canceled)['pass'])
    overtime=copy.deepcopy(reserved);eid=task['taughtSourceEventId'];overtime['baselineUsage']['D24-question-04']=dict(
        actualDay=24,actualMinutes=s.EVENTS['D24-question-04']['minutes']+80,evidenceRef='TEST_ONLY-overtime',completedWholeRange=False,feedbackCompleted=False)
    check('真实原位超时后旧普通负载拒绝',not inspect(payload,overtime)['pass'])
    source_changed=copy.deepcopy(reserved);new=copy.deepcopy(j['actualCompletions'][-1]);new.update(actualDay=23,evidenceRef='TEST_ONLY-later-wrong',wholeRangeCorrect=False)
    source_changed['submissionHistory'].append(new)
    check('新错答覆盖旧正确来源后普通负载拒绝',not inspect(payload,source_changed)['pass'])
    short=copy.deepcopy(j);short['dayReadiness']['24']['windowMinutes']=180
    check('无足额槽不产生普通候选',s.select(24,e,short) is None)
    no_prior=copy.deepcopy(j);no_prior['actualCompletions']=no_prior['actualCompletions'][1:]
    check('缺真实前置不由实证表口头放行',s.select(24,e,no_prior) is None)
    wrong_e=copy.deepcopy(e);wrong_e['tasks']['S2-V03']['sourceEvidenceRef']='old'
    check('普通最近来源凭据错配拒绝',s.select(24,wrong_e,j) is None)

    good=s.record_result(reserved,record(claim))
    check('普通独立完整正确跨首教自然日可取得保持',good['submissionHistory'][-1]['retentionPassed'] and good['submissionHistory'][-1]['completeRetentionPassed'] and not s.unresolved_started_debt(24,good))
    assisted=s.record_result(reserved,record(claim,helpThisAttempt=True,lastHelpDay=24,helpEvidenceRef='TEST_ONLY-help',retentionPassed=True))
    ar=assisted['submissionHistory'][-1]
    check('普通完整正确受助保存原答但不授独立保持',ar['helpThisAttempt'] and not ar['wholeRangeIndependent'] and not ar['retentionPassed'] and not s.unresolved_started_debt(24,assisted))
    hidden_help=s.record_result(reserved,record(claim,lastHelpDay=24,helpEvidenceRef='TEST_ONLY-actual-help'))['submissionHistory'][-1]
    check('普通本attempt明确帮助凭据不能被helpFalse覆盖',hidden_help['helpThisAttempt'] and not hidden_help['wholeRangeIndependent'] and not hidden_help['retentionPassed'])
    refuses('普通帮助字段缺真实日不授独立',lambda:s.record_result(reserved,record(claim,helpEvidenceRef='TEST_ONLY-unknown-help')))
    refuses('普通未来帮助日不授独立',lambda:s.record_result(reserved,record(claim,lastHelpDay=25,helpEvidenceRef='TEST_ONLY-future-help')))
    bad_record=record(claim,helpThisAttempt=True,lastHelpDay=24,helpEvidenceRef='TEST_ONLY-help',wholeRangeCorrect=False,
        retentionPassed=True,completeRetentionPassed=True,transferPassed=True,
        outputJudgements=[dict(requiredOutput=o,status='incorrect',studentExcerpt='TEST_ONLY错误原答',reason='TEST_ONLY明确错误') for o in outputs])
    wrong=s.record_result(reserved,bad_record);wr=wrong['submissionHistory'][-1]
    check('普通矛盾自报保留错误原答和原自报但清除所有通过',wr['studentOriginalWorkRef']==bad_record['studentOriginalWorkRef'] and wr['submittedOutcomeClaims']['retentionPassed'] and not any(wr[k] for k in ('wholeRangeIndependent','retentionPassed','completeRetentionPassed','transferPassed')))
    check('普通全部交完但错误形成真实债并阻止可选select',s.unresolved_started_debt(24,wrong) and s.select(24,e,wrong) is None)
    for key in ('helpThisAttempt','allAttemptHelpAccountedFor','studentOriginalWorkRef','feedbackEvidenceRef','outputJudgements','wholeRangeCorrect','allOriginalRequirementsAccountedFor'):
        r=record(claim);r.pop(key)
        refuses('普通完整提交缺'+key+'拒绝',lambda r=r:s.record_result(reserved,r))
    for field,value in [('allOriginalRequirementsAccountedFor',False),('wholeRangeCorrect',False),('outputJudgements',[dict(requiredOutput=o,status='unknown',reason='字迹不清') for o in outputs])]:
        r=record(claim);r[field]=value;out=s.record_result(reserved,r)
        check('普通'+field+'不完整正确不能清债',s.unresolved_started_debt(24,out) and not out['submissionHistory'][-1]['retentionPassed'])
    duplicate=record(claim);duplicate['outputJudgements']*=2
    refuses('普通重复输出判断不能冒充全范围',lambda:s.record_result(reserved,duplicate))

    partial_record=record(claim,actualMinutes=5,completedWholeRange=False,feedbackCompleted=False,wholeRangeIndependent=False,
        wholeRangeCorrect=False,remainingOutputs=outputs,lastEstablishedStep='TEST_ONLY已成立步骤',remainingMinutesEstimate=7,
        outputJudgements=[dict(requiredOutput=o,status='missing',reason='尚未交齐') for o in outputs])
    partial=s.record_result(reserved,partial_record);pc=partial['claims'][-1]
    pv=s.retention_view('S2-V03',partial)
    check('普通部分原答同日续做仍保断点且N1可用',pv['continuationOnly'] and pv['studentPayload']['phase']=='resume' and inspect(pv['studentPayload'],partial)['pass'])
    spoof=dict(pv['studentPayload'],phase='independent')
    check('普通已开始续做不能伪装新独立',not inspect(spoof,partial)['pass'])
    finished=s.record_result(partial,record(pc,actualMinutes=12))
    check('同日普通部分后完整正确保累计实耗不授新的独立保持',finished['submissionHistory'][-1]['totalAttemptMinutes']==12 and not finished['submissionHistory'][-1]['retentionPassed'] and not s.unresolved_started_debt(24,finished))
    resumed=s.reserve_resume('S2-V03',30,'D30-review_spare-01',7,partial,'TEST_ONLY-crossday')
    rc=resumed['claims'][-1];rv=s.retention_view('S2-V03',resumed)
    check('普通跨日续做保attempt换claim封存前日5分钟',rc['attemptId']==pc['attemptId'] and rc['claimId']!=pc['claimId'] and resumed['claims'][0]['status']=='partial_closed' and rv['continuationOnly'] and inspect(rv['studentPayload'],resumed)['pass'])
    rf=s.record_result(resumed,record(rc,actualMinutes=7))
    check('跨日普通完成只计5加7且不授新保持',rf['submissionHistory'][-1]['totalAttemptMinutes']==12 and not rf['submissionHistory'][-1]['retentionPassed'] and not s.unresolved_started_debt(30,rf))
    corrected=s.reserve_resume('S2-V03',24,'D24-repair-01',6,wrong,'TEST_ONLY-correction')
    cc=corrected['claims'][-1]
    check('普通错误原答取得真实同日订正槽可发送',inspect(s.retention_view('S2-V03',corrected)['studentPayload'],corrected)['pass'])
    corrected=s.record_result(corrected,record(cc,actualMinutes=6,helpThisAttempt=True,lastHelpDay=24,helpEvidenceRef='TEST_ONLY-help'))
    check('普通同attempt订正保原错答计18加6并实际清债',corrected['submissionHistory'][0]==wr and corrected['submissionHistory'][-1]['totalAttemptMinutes']==24 and not corrected['submissionHistory'][-1]['retentionPassed'] and not s.unresolved_started_debt(24,corrected))

    latest=corrected['submissionHistory'][-1]
    e2=copy.deepcopy(e);e2['tasks']['S2-V03'].update(lastHelpDay=24,helpEvidenceRef=latest['feedbackEvidenceRef'],sourceEvidenceRef=latest['evidenceRef'])
    check('普通刚反馈当日不能另授新保持',s.select(24,e2,corrected) is None)
    second=s.reserve_selection(30,e2,corrected);sc=second['claims'][-1]
    check('普通真实次日保持另有attempt且继承慢速完整估时24',sc['taskId']=='S2-V03' and sc['attemptId']!=claim['attemptId'] and sc['minutes']==24)
    refuses('普通多attempt记录不得含糊匹配',lambda:s.record_result(second,dict(taskId='S2-V03',actualDay=30,actualMinutes=24,evidenceRef='TEST_ONLY-ambiguous')))
    second_partial=s.record_result(second,record(sc,actualMinutes=4,completedWholeRange=False,feedbackCompleted=False,
        wholeRangeIndependent=False,wholeRangeCorrect=False,remainingOutputs=outputs))
    second_end=s.record_result(second_partial,record(second_partial['claims'][-1],actualMinutes=24))
    check('第二普通attempt累计24不混前次24',second_end['submissionHistory'][-1]['totalAttemptMinutes']==24 and not second_end['submissionHistory'][-1]['retentionPassed'])

    legacy=copy.deepcopy(reserved);legacy['claims'][0].pop('ordinaryRetention')
    safe=s.record_result(legacy,record(legacy['claims'][0],retentionPassed=True))
    check('删ordinary标记仍不能把旧claim降级授保持',not safe['submissionHistory'][-1]['retentionPassed'] and not safe['submissionHistory'][-1]['wholeRangeIndependent'])
    for purpose in ('baseline-resume','required-paper-repair','forward-whole'):
        generic=copy.deepcopy(j);generic['claims']=[dict(taskId='TEST_ONLY-'+purpose,rangeId='TEST_ONLY-range',phase=purpose,purpose=purpose,
            resourceId='D24-repair-01',minutes=5,status='reserved')]
        gr=dict(taskId='TEST_ONLY-'+purpose,actualDay=24,actualMinutes=5,evidenceRef='TEST_ONLY-real',completedWholeRange=True,feedbackCompleted=True,
            studentOriginalWorkRef='TEST_ONLY-generic-wrong',wholeRangeCorrect=False,wholeRangeIndependent=True,retentionPassed=True,transferPassed=True)
        out=s.record_result(generic,gr)['submissionHistory'][-1]
        check(purpose+'保持原完成计时兼容且不授外填独立保持迁移',out['completedWholeRange'] and out['actualMinutes']==5 and out['studentOriginalWorkRef']==gr['studentOriginalWorkRef'] and not any(out[k] for k in ('wholeRangeIndependent','retentionPassed','transferPassed')))
    raw_clean_fail=[]
    for t in s.DATA['tasks']:
        p=dict(questionIds=[t['parentId']],phase='independent',text=s.student_text(t),attachments=[t['cleanQuestion']])
        result=n.inspect(p)
        if not result['pass']:raw_clean_fail.append(dict(taskId=t['taskId'],errors=result['errors']))
    check('N1原190类净题白名单保持通过',not raw_clean_fail and len(s.DATA['tasks'])==190)
    private_fail=[]
    for phase in ('independent','teaching','feedback'):
        for filename in ('S2训练任务.json','S2容量资源.json','S2实际占用账.json','S2训练实证.json','S2训练执行.py'):
            for attachment in (True,False):
                rel=B+filename;p=dict(questionIds=['M2-2017-Q01'],phase=phase,text='' if attachment else '[教师库]('+rel+')',attachments=[rel] if attachment else [])
                if n.inspect(p)['pass']:private_fail.append(p)
    check('N1原30种教师训练库泄漏关口保持拒绝',not private_fail)
    check('N1无实际提交不能提前发保护题核答',not n.inspect(dict(questionIds=['M2-2026-Q20'],phase='feedback',text='本题反馈。'))['pass'])
    check('N1复验缺启用与原卷缺启动证据保持拒绝',not n.inspect(dict(questionIds=[],phase='independent',text='',retestEventId='D08-retest-01'))['pass']
        and not n.inspect(dict(questionIds=[],phase='independent',text='',paperEventId='D25-paper-01'))['pass'])
    def early_cases(rt,fixture_t4,record_t4):
        def released(j,day):
            j['dayReadiness'][str(day)].update(requiredTasksAndFeedbackComplete=True,dayEndEvidenceRef='TEST_ONLY-actual-day-end')
        def early_fixture(day,tids):
            j,e=fixture_t4(day,tids);released(j,day)
            for tid in tids:e['tasks'][tid].update(urgentEarlierCheck=True,urgentEvidenceRef='TEST_ONLY-earlier-need')
            return j,e
        def use(j,rid,minutes):
            j['claims'].append(dict(taskId='TEST_ONLY-necessary-used-'+rid,rangeId='TEST_ONLY-necessary',phase='required-repair',purpose='required-repair',
                resourceId=rid,minutes=minutes,actualMinutes=minutes,status='committed',evidenceRef='TEST_ONLY-actual-necessary-used'))
        for day in range(19,24):
            ej,ee=early_fixture(day,['S2-A17']);ec=rt.select(day,ee,ej)
            check('A17提前D'+str(day)+'只用当日真实repair15的完整14',ec and ec['taskId']=='S2-A17' and ec['resourceId']==f'D{day:02d}-repair-01' and ec['minutes']==14 and ec.get('t4EarlyRetention'))
        ej,ee=early_fixture(19,['S2-A17'])
        unreleased=copy.deepcopy(ej);unreleased['dayReadiness']['19'].pop('dayEndEvidenceRef')
        check('A17必要反馈未真实结束不得提前',rt.select(19,ee,unreleased) is None)
        missing_urgent=copy.deepcopy(ee);missing_urgent['tasks']['S2-A17'].pop('urgentEvidenceRef')
        check('A17没有提前真实需要凭据不得提前',rt.select(19,missing_urgent,ej) is None)
        used=copy.deepcopy(ej);use(used,'D19-repair-01',2)
        check('A17同槽仅余13不能截成片段',rt.select(19,ee,used) is None)
        local=copy.deepcopy(ej);r=copy.deepcopy(ej['actualCompletions'][-1]);r.update(rangeId=rt.T4_TASKS['S2-A17']['rangeId'],actualDay=19,evidenceRef='TEST_ONLY-current-local',completedWholeRange=False)
        local.setdefault('submissionHistory',[]).append(r)
        check('A17同日局部接触后不能提前保持',rt.select(19,ee,local) is None)
        candidate=rt.select(19,ee,ej);check('提前仅候选不释放晚日A17保持14',rt.priority_hold('D28-review_spare-02',ej)==31)
        ej=rt.reserve_selection(19,ee,ej);ec=ej['claims'][-1];ep=rt.retention_view('S2-A17',ej)['studentPayload']
        check('提前真实预留经通用view与N1可发',inspect(ep,ej)['pass'])
        check('提前仅reserved不释放晚日A17保持14',rt.priority_hold('D28-review_spare-02',ej)==31)
        stale=copy.deepcopy(ej);stale['dayReadiness']['19'].pop('dayEndEvidenceRef')
        check('提前预留后真实日末解除证据变化N1拒旧卡',not inspect(ep,stale)['pass'])
        stale=copy.deepcopy(ej);use(stale,'D19-repair-01',2)
        check('提前预留后同槽真实用时超出N1拒旧卡',not inspect(ep,stale)['pass'])
        assisted=rt.record_result(ej,record_t4(ec,True,True))
        check('提前受助正确不释放晚日hold',rt.priority_hold('D28-review_spare-02',assisted)==31)
        wrong=rt.record_result(ej,record_t4(ec,False))
        check('提前错误不释放晚日hold',rt.priority_hold('D28-review_spare-02',wrong)==31)
        incomplete=record_t4(ec);incomplete.update(completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['尚未完成原问'],wholeRangeIndependent=False,actualMinutes=3)
        partial=rt.record_result(ej,incomplete)
        check('提前部分/续做不释放晚日hold',rt.priority_hold('D28-review_spare-02',partial)==31)
        passed=rt.record_result(ej,record_t4(ec))
        check('提前完整独立成功才释放A17晚日未占14且早日实耗保留',rt.priority_hold('D28-review_spare-02',passed)==17 and rt.used('D19-repair-01',passed)==14)
        late_e=copy.deepcopy(ee);r=passed['submissionHistory'][-1]
        late_e['tasks']['S2-A17'].update(lastHelpDay=19,helpEvidenceRef=r['feedbackEvidenceRef'],sourceEvidenceRef=r['evidenceRef'])
        check('提前成功晚日selector同站去重',rt.select(28,late_e,passed) is None)
        latest=copy.deepcopy(passed);r=copy.deepcopy(r);r.update(actualDay=23,evidenceRef='TEST_ONLY-new-wrong',wholeRangeCorrect=False,completeRetentionPassed=False)
        latest['submissionHistory'].append(r)
        check('提前成功后同范围新错恢复晚日hold',rt.priority_hold('D28-review_spare-02',latest)==31)
        rj=copy.deepcopy(passed);help_record=dict(eventId='TEST_ONLY-new-help',rangeId=rt.T4_TASKS['S2-A17']['rangeId'],actualDay=23,actualMinutes=1,evidenceRef='TEST_ONLY-new-help',helpThisAttempt=True)
        rj['submissionHistory'].append(help_record)
        check('提前成功后同范围新帮助恢复晚日hold',rt.priority_hold('D28-review_spare-02',rj)==31)
        late_j,_=fixture_t4(28,['S2-A17']);late_j['claims']=copy.deepcopy(passed['claims']);late_j['submissionHistory']=copy.deepcopy(passed['submissionHistory'])
        reconstructed=copy.deepcopy(passed['submissionHistory'][-1]);reconstructed.update(t4Retention=False,actualDay=23,evidenceRef='TEST_ONLY-later-assisted-full-reconstruction',
            helpThisAttempt=True,lastHelpDay=23,helpEvidenceRef='TEST_ONLY-later-help',feedbackEvidenceRef='TEST_ONLY-later-feedback',wholeRangeIndependent=False,completeRetentionPassed=False)
        late_j['submissionHistory'].append(reconstructed);new_e=copy.deepcopy(late_e);new_e['tasks']['S2-A17'].update(lastHelpDay=23,sourceEvidenceRef=reconstructed['evidenceRef'],helpEvidenceRef=reconstructed['helpEvidenceRef'])
        late_candidate=rt.select(28,new_e,late_j)
        check('后帮助已真实完整正确重建后可按新来源重新占晚日默认槽',late_candidate and late_candidate['taskId']=='S2-A17' and late_candidate['resourceId']=='D28-review_spare-02' and not late_candidate.get('t4EarlyRetention'))
        changed=copy.deepcopy(passed);changed['submissionHistory'][-1]['retentionSource']['packageSHA256']='TEST_ONLY-old-package'
        changed['claims'][-1]['retentionSource']['packageSHA256']='TEST_ONLY-old-package'
        check('提前成功来源包不匹配不能释hold',rt.priority_hold('D28-review_spare-02',changed)==31)
        reserved_late=copy.deepcopy(passed);late_claim=copy.deepcopy(ec);late_claim.update(claimId='TEST_ONLY-late-reserved',attemptId='TEST_ONLY-late-attempt',resourceId='D28-review_spare-02',status='reserved',attemptKey='TEST_ONLY-late')
        reserved_late['claims'].append(late_claim)
        check('提前成功不退已占晚日claim分钟',rt.used('D28-review_spare-02',reserved_late)==14 and rt.remaining('D28-review_spare-02',reserved_late)==36)

        dj,de=early_fixture(24,['S2-F07','S2-D10']);first=rt.select(24,de,dj)
        check('D24实际日末可提前F07完整23',first and first['taskId']=='S2-F07' and first['resourceId']=='D24-repair-01' and first['minutes']==23)
        dj=rt.reserve_selection(24,de,dj);dj=rt.reserve_selection(24,de,dj)
        check('D24零必要占用时F07加D10同账只占40',[(c['taskId'],c['minutes']) for c in dj['claims']]==[('S2-F07',23),('S2-D10',17)] and rt.used('D24-repair-01',dj)==40)
        for c in dj['claims']:
            check(c['taskId']+'提前D24当前真实payload经N1通过',inspect(rt.retention_view(c['taskId'],dj)['studentPayload'],dj)['pass'])
        tight,te=early_fixture(24,['S2-F07','S2-D10']);use(tight,'D24-repair-01',21);tight=rt.reserve_selection(24,te,tight)
        check('D24必要21加F0723后余16不发D1017',rt.used('D24-repair-01',tight)==44 and rt.select(24,te,tight) is None)
        no_dayend,ne=early_fixture(24,['S2-F07']);no_dayend['dayReadiness']['24']['requiredTasksAndFeedbackComplete']=False
        check('D24必要反馈未结束不提前F07',rt.select(24,ne,no_dayend) is None)
        for day,tid in [(18,'S2-A17'),(24,'S2-A17'),(23,'S2-F07'),(23,'S2-D10'),(24,'S2-V01'),(5,'S2-M04')]:
            wj,we=early_fixture(day,[tid]);check(tid+'非白名单D'+str(day)+'不提前',rt.select(day,we,wj) is None)
        vj,ve=early_fixture(17,['S2-V01'])
        check('V01 D17原6分钟不能冒充完整17',rt.maximum('S2-D17-headroom',vj)==6 and rt.select(17,ve,vj) is None)
        event=next(e for e in rt.LEDGER['events'] if e['day']==17 and e['kind']=='question' and e['minutes']>=12)
        vj['baselineUsage']={event['id']:dict(eventId=event['id'],actualDay=17,actualMinutes=event['minutes']-11,
            evidenceRef='TEST_ONLY-real-saving11',completedWholeRange=True,feedbackCompleted=True,allRequiredOutputsChecked=True,feedbackEvidenceRef='TEST_ONLY-real-saving-feedback')}
        vc=rt.select(17,ve,vj)
        check('V01 D17只有真实完成净省11后6加11才放完整17',rt.baseline_delta(17,vj)==11 and vc and vc['taskId']=='S2-V01' and vc['resourceId']=='S2-D17-headroom' and vc['minutes']==17)
        vj=rt.reserve_selection(17,ve,vj);vc=vj['claims'][-1];vj=rt.record_result(vj,record_t4(vc))
        check('V01真实提前成功暂释D27未占hold且不退款早日17',rt.priority_hold('D27-review_spare-02',vj)==0 and rt.used('S2-D17-headroom',vj)==17)
        vj['submissionHistory'].append(dict(eventId='D24-retest-01',actualDay=24,actualMinutes=12,evidenceRef='TEST_ONLY-actual-local-retest',completedWholeRange=True,feedbackCompleted=True))
        check('V01后来真实固定局部检验即恢复D27完整hold',rt.priority_hold('D27-review_spare-02',vj)==17)
        wrong_source=copy.deepcopy(ve);vr=vj['submissionHistory'][-2];wrong_source['tasks']['S2-V01'].update(lastHelpDay=17,helpEvidenceRef=vr['feedbackEvidenceRef'],sourceEvidenceRef=vr['evidenceRef'])
        check('V01后局部记录不能被缺rangeId及旧源绕过晚日取题',rt.select(27,wrong_source,vj) is None)

    adapter=module('ev5_legacy_fixture_contract',HERE/'旧夹具契约适配.py')
    t4=adapter.training_module(ROOT).run(ROOT,fixture_consumer=early_cases)
    independent=module('ev5_t4_independent',ROOT/'方案/系统维护/整理记录/20261109-T4-适配与可靠交付/独立反例.py').run(ROOT)
    check('T4既有训练123项按当前所求契约回放通过；仅两旧占位正例数据适配，历史源码未改',t4['passed'] and t4['checks']==123)
    check('T4既有独立56项原样通过',independent['passed'] and independent['count']==56)
    check('真实账/实证/状态/事件字节未写入',before=={p:digest(p) for p in watched})
    return dict(passed=True,checks=len(checks),details=checks,onlyMemoryFixtures=True,learningRecordWritten=False,
        watchedSHA256=before,sourceSHA256={p:digest(p) for p in (B+'S2训练执行.py','方案/课堂执行/N1发送负载核验.py')},
        legacyTraining=t4,legacyIndependent=independent)


if __name__=='__main__':
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8',errors='backslashreplace')
    result=run();(HERE/'运行回归结果.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(passed=result['passed'],checks=result['checks'],sourceSHA256=result['sourceSHA256']),ensure_ascii=False,indent=2))
