"""对全部当前原问及发现的23条同父前问执行真实取卡接口；仅内存模拟，不写学习事实。"""
from pathlib import Path
import copy,hashlib,importlib.util,json
from unittest.mock import patch
O=Path(__file__).resolve().parent
ROOT=O.parents[3]

def run(root=None):
    root=Path(root or ROOT)
    path=root/'方案/课堂执行/T1课堂任务.py'
    spec=importlib.util.spec_from_file_location('ev5_all_prereqs',path)
    t=importlib.util.module_from_spec(spec);spec.loader.exec_module(t)
    read=t.read
    ledger=read('方案/覆盖与容量/逐日执行事件.json')
    events={e['id']:e for e in ledger['events']}
    index=read('资料/教学备课母本/N1训练与补救/训练执行索引.json')
    audit=read((O/'全原问验据审计.json').relative_to(ROOT).as_posix())
    state=read('学习记录/系统状态.json')
    journal={}
    def memory_read(rel):
        if rel=='学习记录/系统状态.json':return dict(state,formalTeachingStarted=True)
        if rel=='资料/教学备课母本/N1训练与补救/S2实际占用账.json':return copy.deepcopy(journal)
        return read(rel)
    observed=[];failures=[]
    watched=['学习记录/系统状态.json','资料/教学备课母本/N1训练与补救/S2实际占用账.json','学习记录/学习事件记录.md']
    sha=lambda p:hashlib.sha256((root/p).read_bytes()).hexdigest()
    before={p:sha(p) for p in watched}
    sourcePaths=['方案/课堂执行/T1课堂任务.py','资料/教学备课母本/N1训练与补救/S2训练执行.py']
    sourceBefore={p:sha(p) for p in sourcePaths}
    complete=[dict(eventId=e['id'],actualDay=e['day'],actualMinutes=e['minutes'],completedWholeRange=True,feedbackCompleted=True,
        evidenceRef='TEST_ONLY-真实完成-'+e['id'],wholeRangeCorrect=True) for e in events.values()]
    with patch.object(t,'read',memory_read):
        for row in audit['ranges']:
            journal={'actualCompletions':copy.deepcopy(complete)}
            card=t.prepare(row['eventId'],row['rangeId'])
            good=(not card['missingFormalPrerequisites'] and
                (card['studentPayload'] is None if row['protected'] else card['studentPayload']['phase']=='independent'))
            observed.append(dict(rangeId=row['rangeId'],kind='all_real_prerequisites_complete',passed=good,
                dependencies=card['formalPrerequisiteEventIds']))
        for row in audit['training']['T1SameParentPrerequisiteDiff']:
            prior=row['ledgerSameParentPrerequisite']['eventId']
            journal={'actualCompletions':[r for r in copy.deepcopy(complete) if r['eventId']!=prior]}
            missing=t.prepare(row['eventId'],row['rangeId'])
            good=prior in missing['missingFormalPrerequisites'] and missing['studentPayload']['phase']=='teaching'
            observed.append(dict(rangeId=row['rangeId'],kind='missing_same_parent',prior=prior,passed=good))
            journal={'actualCompletions':copy.deepcopy(complete),'submissionHistory':[
                dict(eventId=prior,actualDay=30,actualMinutes=1,evidenceRef='TEST_ONLY-最新错答',completedWholeRange=True,
                    feedbackCompleted=True,wholeRangeCorrect=False)]}
            wrong=t.prepare(row['eventId'],row['rangeId'])
            good=prior in wrong['missingFormalPrerequisites'] and wrong['studentPayload']['phase']=='teaching'
            observed.append(dict(rangeId=row['rangeId'],kind='new_wrong_over_old_correct',prior=prior,passed=good))
            journal['submissionHistory'].append(dict(eventId=prior,actualDay=30,actualMinutes=1,evidenceRef='TEST_ONLY-证据不足后记',
                completedWholeRange=True,feedbackCompleted=True))
            insufficient=t.prepare(row['eventId'],row['rangeId'])
            observed.append(dict(rangeId=row['rangeId'],kind='unknown_completion_does_not_clear_known_wrong',prior=prior,
                passed=prior in insufficient['missingFormalPrerequisites']))
            journal['submissionHistory'].append(dict(eventId=prior,actualDay=30,actualMinutes=1,evidenceRef='TEST_ONLY-实际订正',
                completedWholeRange=True,feedbackCompleted=True,wholeRangeCorrect=True,
                studentOriginalWorkRef='TEST_ONLY-全原问正确原答',feedbackEvidenceRef='TEST_ONLY-逐项核反馈',
                allOriginalRequirementsAccountedFor=True,allRequiredOutputsChecked=True,
                outputJudgements=[dict(requiredOutput=m['requiredOutputs'],status='correct',studentExcerpt='TEST_ONLY-已完整重建',reason='TEST_ONLY-全部所求逐项核对')
                    for typ in index['types'] for m in typ['sequence'] if m['rangeId'] in events[prior].get('rangeIds',[])]))
            corrected=t.prepare(row['eventId'],row['rangeId'])
            observed.append(dict(rangeId=row['rangeId'],kind='latest_correct_reconstruction',prior=prior,
                passed=not corrected['missingFormalPrerequisites'] and corrected['studentPayload']['phase']=='independent'))
    failures=[r for r in observed if not r['passed']]
    unchanged=before=={p:sha(p) for p in watched}
    sourceUnchanged=sourceBefore=={p:sha(p) for p in sourcePaths}
    return dict(passed=not failures and unchanged and sourceUnchanged,checks=observed,count=len(observed),failed=failures,
        originalRanges=274,sameParentCases=23,onlyMemoryFixtures=True,realLearningFilesUnchanged=unchanged,
        sourceStableThroughTest=sourceUnchanged,sourceSHA256={p:sha(p) for p in sourcePaths})

if __name__=='__main__':
    result=run();(O/'全部原问前置回归结果.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='checks'},ensure_ascii=False))
    raise SystemExit(0 if result['passed'] else 1)
