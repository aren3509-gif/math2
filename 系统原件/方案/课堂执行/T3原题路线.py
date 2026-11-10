"""原有原问的教师站卡；只读、不发题、不写学习账、不生成数学答案。

prepare --event ID --range ID：沿T1取得当前完整原问；复验沿其自己的净题及范围。
T1只调用attach，attach不调用T1，避免循环取用。studentPayload原样保留。
"""
from pathlib import Path
import argparse, copy, hashlib, json, runpy

ROOT=Path(__file__).resolve().parents[2]
ROUTES='资料/教学备课母本/N1训练与补救/T3原题动作路线.json'

def read(root,rel):
    return json.loads((root/rel).read_text(encoding='utf-8-sig'))

def source(root,rel):
    p=(root/rel).resolve()
    if root.resolve() not in p.parents or not p.is_file():raise ValueError('路线来源缺失或越界:'+rel)
    return {'path':rel,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'text':p.read_text(encoding='utf-8-sig')}

def station(root,event_id,range_id):
    data=read(root,ROUTES)
    found=[(r,s) for r in data['routes'] for s in r['stations'] if s['eventId']==event_id and s['rangeId']==range_id]
    if len(found)>1:raise ValueError('同一原问站卡重复')
    if not found:return None
    r,s=found[0]
    bindings=s['sourceBindings']+[r['earlierConcreteTeaching']]
    for binding in bindings:
        rel=binding.get('path',binding.get('source'))
        p=(root/rel).resolve()
        if root.resolve() not in p.parents or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=binding['sha256']:
            raise ValueError('路线已核来源缺失、越界或字节已变，先定向复核:'+rel)
    e=next((x for x in read(root,'方案/覆盖与容量/逐日执行事件.json')['events'] if x['id']==event_id),None)
    if not e or range_id not in e.get('rangeIds',[]) or any(e[k]!=s[k] for k in ('day','order','minutes')):
        raise ValueError('路线锚点已变，先核当前日次/顺序/范围/分钟')
    idx=read(root,'资料/教学备课母本/N1训练与补救/训练执行索引.json')
    members=[m for t in idx['types'] for m in t['sequence'] if m['rangeId']==range_id]
    if len(members)!=1:raise ValueError('路线原问没有唯一现行来源')
    m=members[0]
    if any(s[k]!=m[k] for k in ('protected','cleanQuestion','answer')):raise ValueError('路线来源或保护身份已变')
    if e['kind']=='retest':
        rt=next(x for x in idx['retests'] if x['eventId']==event_id)
        part=next(x for x in rt['parts'] if x['rangeId']==range_id)
        trace=s.get('originalQuestionRequiredOutputs',s['requiredOutputs'])
        if s['fullOriginalRange']!=part['fullOriginalRange'] or trace!=part['requiredOutputs']:
            raise ValueError('局部/完整复验范围已变，不能升级')
        if not s['fullOriginalRange']:
            local=s.get('actualRequiredOutputs')
            if (not local or not s.get('localScopeExactQuote') or s['requiredOutputs']!=local or s['currentTask']!=local
                    or s['remediation']['returnProduct']!=local
                    or s.get('localScopeExactQuote','') not in source(root,rt['cleanDelivery'])['text']):
                raise ValueError('当前局部所求、核答及返回必须限定同一指定片段，不得用全题追溯覆盖')
    elif s['requiredOutputs']!=m['requiredOutputs'] or s['roleAsScheduled']!=e.get('role'):
        raise ValueError('原问所求或原角色已变')
    return r,s,m,e

def attach(root,card):
    """以T1已取得的完整当前材料装站卡，不更改输入card或学生负载。"""
    root=Path(root);hit=station(root,card['eventId'],card['rangeId'])
    if hit is None:return None
    route,s,m,e=hit
    if e['kind']=='retest':raise ValueError('复验用prepare_station的既有复验来源，不走T1整问入口')
    if card['requiredOutputs']!=s['requiredOutputs'] or card['minutes']!=s['minutes']:
        raise ValueError('当前T1任务与路线站卡不符')
    missing=card.get('missingFormalPrerequisites',[])
    facts=read(root,'资料/教学备课母本/N1训练与补救/S2实际占用账.json') if card.get('formalTeachingStarted') else {}
    earlier_missing=[eid for eid in s.get('additionalEarlierEventIds',[]) if not any(
        x.get('eventId')==eid and x.get('completedWholeRange') is True and x.get('feedbackCompleted') is True
        and x.get('evidenceRef') for x in facts.get('actualCompletions',[]))]
    mode=('protectedOriginalGate' if s['protected'] else 'assistedAsWritten' if s['assistedAsWritten']
          else 'teachMissingPrerequisites' if missing or earlier_missing else 'unpromptedWholeAttemptCandidate')
    lesson=card['lesson']
    lesson_text=lesson.get('text',card['answerAfterSubmission']['text'] if lesson.get('fullTextAt') else '')
    if not lesson_text:raise ValueError('当前站缺完整讲授正文')
    return {'teacherOnly':True,'routeId':route['routeId'],'stationId':s['stationId'],
        'commonAction':route['commonAction'],'earlierConcreteTeaching':route['earlierConcreteTeaching'],
        'requiredOutputs':card['requiredOutputs'],'currentTask':s['currentTask'],
        'sameActionFromEarlier':s['sameActionFromEarlier'],'differentConditions':s['differentConditions'],
        'executionMode':mode,'attemptInstruction':s['attemptInstruction'],
        'helpAsWritten':s['assistedAsWritten'],'missingFormalPrerequisites':copy.deepcopy(missing),
        'additionalEarlierEventIds':s.get('additionalEarlierEventIds',[]),
        'missingFormalEarlierParts':earlier_missing,
        'afterSubmissionChecks':copy.deepcopy(s['afterSubmissionChecks']),
        'remediation':dict(copy.deepcopy(s['remediation']),currentFailureReturn=copy.deepcopy(card['failureReturn'])),
        'completeMaterials':{'question':copy.deepcopy(card['question']),
            'lesson':dict(copy.deepcopy(lesson),text=lesson_text),
            'normativeAnswerAfterSubmission':copy.deepcopy(card['answerAfterSubmission']),
            'frameworkAfterSubmission':copy.deepcopy(card['frameworkAfterSubmission'])},
        'fixedCompleteRetentionMissing':route['fixedCompleteRetentionMissing'],
        'evidenceBoundary':route['evidenceBoundary'],
        'studentDelivery':'仅沿当前T1.studentPayload及N1发送门；路线名、配对、方法和教师正文不进入净题。保护题不另开单题发送口。',
        'studentPayloadUnchanged':True,'independenceCertified':False,'notLearningFacts':True}

def prepare_station(root,event_id,range_id,context=None):
    root=Path(root);hit=station(root,event_id,range_id)
    if hit is None:raise ValueError('不在现有31站范围')
    route,s,m,e=hit
    if e['kind']!='retest':
        module=runpy.run_path(str(root/'方案/课堂执行/T1课堂任务.py'))
        module['prepare'].__globals__['ROOT']=root
        return module['prepare'](event_id,range_id,context)
    rt=next(x for x in read(root,'资料/教学备课母本/N1训练与补救/训练执行索引.json')['retests'] if x['eventId']==event_id)
    part=next(x for x in rt['parts'] if x['rangeId']==range_id)
    return {'teacherOnly':True,'eventId':event_id,'rangeId':range_id,'day':e['day'],'minutes':e['minutes'],
        'requiredOutputs':s['requiredOutputs'],'originalQuestionRequiredOutputs':part['requiredOutputs'],
        'scope':part['scope'],'fullOriginalRange':part['fullOriginalRange'],
        'activation':part['activation'],'cleanDelivery':source(root,rt['cleanDelivery']),
        'answerAfterSubmission':source(root,rt['teacherAnswer']),
        'failureReturn':copy.deepcopy(rt['N1FailureRouting']),
        'originalActionRouteTeacherGuide':copy.deepcopy(s),
        'studentPayload':None,'studentDelivery':'复验只经现有N1复验发送门；本查询不认证启用、不授独立/保持。',
        'independenceCertified':False,'notLearningFacts':True}

if __name__=='__main__':
    # 只配置CLI数学正文的UTF-8管道；导入不改变宿主输出流。
    import sys
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['prepare']);ap.add_argument('--event',required=True)
    ap.add_argument('--range',required=True);ap.add_argument('--context');a=ap.parse_args()
    context=json.loads(Path(a.context).read_text(encoding='utf-8-sig')) if a.context else None
    print(json.dumps(prepare_station(ROOT,a.event,a.range,context),ensure_ascii=False,indent=2))
