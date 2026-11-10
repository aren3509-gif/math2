"""只读现行资料，纯函数反例；恢复验证仅写自动清理的临时副本，不写学习账。"""
from pathlib import Path
import copy, hashlib, json, re, shutil, tempfile

BATCH=Path(__file__).resolve().parent
ROOT=BATCH.parents[3]
checks=[]

def module(path,as_file=None):
    env={'__file__':str(as_file or path),'__name__':'route_targeted_test'}
    exec(compile(path.read_text(encoding='utf-8-sig'),str(path),'exec'),env)
    return env

def check(name,condition):
    if not condition:raise AssertionError(name)
    checks.append(name)

def rejected(name,call):
    try:call()
    except ValueError:checks.append(name);return
    raise AssertionError('应拒绝:'+name)

def run():
    rel='资料/教学备课母本/N1训练与补救/T3原题动作路线.json'
    data=json.loads((ROOT/rel).read_text(encoding='utf-8-sig'))
    spec=json.loads((BATCH/'astra-实施规格.json').read_text(encoding='utf-8-sig'))
    helper=module(ROOT/'方案/课堂执行/T3原题路线.py')
    current=module(ROOT/'方案/课堂执行/T1课堂任务.py')
    baseline_path=BATCH/'修改前/方案/课堂执行/T1课堂任务.py'
    baseline=module(baseline_path,ROOT/'方案/课堂执行/T1课堂任务.py')
    expected={(a['routeId'],d,e,r) for a in spec['existingRouteAnchors'] for d,e,r in a['anchors']}
    actual={(a['routeId'],s['day'],s['eventId'],s['rangeId']) for a in data['routes'] for s in a['stations']}
    check('8条31站精确匹配规格',len(data['routes'])==8 and len(actual)==31 and expected==actual)
    dependencies={rel,'方案/课堂执行/T1课堂任务.py','方案/课堂执行/T3原题路线.py',
        '方案/覆盖与容量/逐日执行事件.json','学习记录/系统状态.json',
        '资料/教学备课母本/N1训练与补救/训练执行索引.json',
        '资料/教学备课母本/有效备课修订.json',
        '资料/教学备课母本/N1训练与补救/S2实际占用账.json'}
    representative=[]
    for route in data['routes']:
        dependencies.add(route['earlierConcreteTeaching']['source'])
        for s in route['stations']:
            label=s['stationId'];helper['station'](ROOT,s['eventId'],s['rangeId'])
            check(label+'身份来源/日序/分钟核验',True)
            dependencies.update(x['path'] for x in s['sourceBindings'])
            if s['kind']=='retest':
                card=helper['prepare_station'](ROOT,s['eventId'],s['rangeId'])
                check(label+'复验完整/局部保持原身份',card['fullOriginalRange']==s['fullOriginalRange'])
                check(label+'复验不另开无门净题口',card['studentPayload'] is None)
                if not s['fullOriginalRange']:
                    check(label+'当前所求只取指定片段',card['requiredOutputs']==s['actualRequiredOutputs']==s['currentTask']==s['remediation']['returnProduct'])
                    check(label+'原完整所求仅作追溯',card['originalQuestionRequiredOutputs']!=card['requiredOutputs'])
                    check(label+'当前核答明确不求完整结果','本次只检：' in card['answerAfterSubmission']['text'] and '不要求完整行列式结果' in card['answerAfterSubmission']['text'])
                continue
            old=baseline['prepare'](s['eventId'],s['rangeId'])
            new=current['prepare'](s['eventId'],s['rangeId'])
            check(label+'原学生负载严格相同',old['studentPayload']==new['studentPayload'])
            check(label+'原分钟/所求/来源指纹不变',all(old[k]==new[k] for k in ('minutes','requiredOutputs','sourceFingerprint')))
            guide=new['originalActionRouteTeacherGuide']
            check(label+'教师站卡含具体差异/核答/返回',bool(guide['differentConditions'] and guide['afterSubmissionChecks'] and guide['remediation']['returnProduct']))
            check(label+'全部来源正文实际取出',all(bool(guide['completeMaterials'][k]['text']) for k in ('question','lesson','normativeAnswerAfterSubmission')) and bool(guide['completeMaterials']['frameworkAfterSubmission']))
            check(label+'程序不授独立',guide['independenceCertified'] is False)
            if s['assistedAsWritten'] and not s['protected']:
                check(label+'现行已提示不授自主',guide['executionMode']=='assistedAsWritten')
            if s['protected']:
                check(label+'保护题不提前有学生负载',new['studentPayload'] is None)
                check(label+'口头保护标志不替代原整卷门',current['prepare'](s['eventId'],s['rangeId'],{'protectedSubmissionComplete':True})['studentPayload'] is None)
            if s['eventId']==route['representativeEventId']:
                representative.append((s['eventId'],s['rangeId']))
            for key in ('question','lesson','answerAfterSubmission'):
                dependencies.add(new[key]['path'])
            qpath=ROOT/new['question']['path']
            for target in re.findall(r'\]\(([^\n]+?)\)',new['question']['text']):
                target=target.strip('<> ')
                if target.startswith(('http:','https:','data:','#')):continue
                p=Path(target);p=p if p.is_absolute() else qpath.parent/p
                dependencies.add(p.resolve().relative_to(ROOT).as_posix())
    check('8条均有T1当前全文代表站',len(representative)==8)
    check('无固定完整保持的五条保留缺口',all(r['fixedCompleteRetentionMissing'] for r in data['routes'] if r['routeId'] in ('T3-R03','T3-R04','T3-R05','T3-R07','T3-R08')))
    read_original=helper['read']
    altered=copy.deepcopy(data)
    next(s for r in altered['routes'] for s in r['stations'] if s['eventId']=='D03-retest-01')['fullOriginalRange']=True
    helper['read']=lambda root,path:altered if path==rel else read_original(root,path)
    rejected('局部复验不能改为完整原问',lambda:helper['station'](ROOT,'D03-retest-01','M2-2020-Q14-WHOLE'))
    helper['read']=read_original
    altered=copy.deepcopy(data)
    next(s for r in altered['routes'] for s in r['stations'] if s['eventId']=='D03-retest-01')['remediation']['returnProduct']='给出完整含参行列式结果'
    helper['read']=lambda root,path:altered if path==rel else read_original(root,path)
    rejected('局部站仍不能以全题返回产物升级',lambda:helper['station'](ROOT,'D03-retest-01','M2-2020-Q14-WHOLE'))
    helper['read']=read_original
    rejected('错误原问不在路线',lambda:helper['prepare_station'](ROOT,'D02-question-01','M2-2020-Q14-WHOLE'))
    rejected('T1复验仍拒绝整题接口',lambda:current['prepare']('D03-retest-01','M2-2020-Q14-WHOLE'))
    with tempfile.TemporaryDirectory(prefix='m2-t3-route-',dir=BATCH) as temp:
        restored=Path(temp)
        for path in dependencies:
            dest=restored/path;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/path,dest)
        restored_helper=module(restored/'方案/课堂执行/T3原题路线.py')
        for eid,rid in representative:
            card=restored_helper['prepare_station'](restored,eid,rid)
            guide=card['originalActionRouteTeacherGuide']
            check('恢复根全文取用:'+eid,bool(guide['completeMaterials']['lesson']['text']))
            payload=card['studentPayload']
            check('恢复净题不读原安装图链:'+eid,payload is None or str(ROOT).replace('\\','/') not in payload['text'])
        eid,rid=representative[0]
        card=restored_helper['prepare_station'](restored,eid,rid)
        source=restored/card['question']['path'];source.write_text(source.read_text(encoding='utf-8-sig')+'\n',encoding='utf-8')
        rejected('来源字节变化拒绝旧站卡',lambda:restored_helper['prepare_station'](restored,eid,rid))
    learning=json.loads((ROOT/'资料/教学备课母本/N1训练与补救/S2实际占用账.json').read_text(encoding='utf-8-sig'))
    check('真实占用账仍无合成完成/预留',not learning['actualCompletions'] and not learning['claims'])
    return {'passed':True,'checks':len(checks),'routes':8,'anchors':31,'representativeFullTextStations':8,
        'studentPayloadChanged':False,'addedFixedMinutes':0,'learningRecordsWritten':False,
        'restoredFromDifferentRoot':True,'mathematicsReaudited247':False,'details':checks}

if __name__=='__main__':print(json.dumps(run(),ensure_ascii=False,indent=2))
