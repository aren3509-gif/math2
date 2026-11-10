"""只核T2实改及消费者；模拟输入不写真实学习账。"""
from pathlib import Path
import argparse,copy,hashlib,importlib.util,json,re,sys,subprocess
ap=argparse.ArgumentParser();ap.add_argument('--root');ap.add_argument('--output');a=ap.parse_args()
O=Path(__file__).resolve().parent;R=Path(a.root).resolve() if a.root else O.parents[3]
BATCH=O.name;checks=[]
def read(rel):return json.loads((R/rel).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def module(name,rel):
    s=importlib.util.spec_from_file_location(name,R/rel);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def require(c,msg='核对不成立'):
    if not c:raise AssertionError(msg)
def check(name,fn):
    try:checks.append(dict(name=name,passed=True,detail=fn()))
    except Exception as exc:checks.append(dict(name=name,passed=False,error=repr(exc)))
def rejects(fn):
    try:fn()
    except (ValueError,AssertionError,KeyError):return True
    raise AssertionError('应拒绝的输入被接受')
before=read('方案/系统维护/整理记录/'+BATCH+'/修前清单.json')['files']
ledger=read('方案/覆盖与容量/逐日执行事件.json');capacity=read('方案/覆盖与容量/容量计算.json');events={e['id']:e for e in ledger['events']}
old=read('方案/系统维护/整理记录/'+BATCH+'/修改前/方案/覆盖与容量/逐日执行事件.json');old_events={e['id']:e for e in old['events']}
def schedule():
    require(len(events)==len(ledger['events'])==446)
    require(len(old_events)==440 and all(events[k]==v for k,v in old_events.items()),'旧440事件被删改')
    require(sum(e['minutes'] for e in events.values())==8919)
    require(sum(d['maximumWindowMinutes'] for d in capacity['daily'])==9000)
    require(sum(e['minutes'] for e in events.values() if e['kind']=='review_spare')==225)
    for d in range(1,31):
        es=sorted((e for e in events.values() if e['day']==d),key=lambda e:e['order'])
        require([e['order'] for e in es]==list(range(1,len(es)+1)))
        require(sum(e['minutes'] for e in es)<=300)
    for e in events.values():
        for dep in e.get('knowledgePrerequisiteEventIds',[])+e.get('budgetDependsOnEventIds',[]):
            require(dep in events and (events[dep]['day'],events[dep]['order'])<(e['day'],e['order']))
    scopes=lambda es:sorted(r for e in es if e.get('coversOriginalRange') for r in e.get('rangeIds',[]))
    require(scopes(ledger['events'])==scopes(old['events']) and len(scopes(ledger['events']))==274)
    require(sorted(e['day'] for e in events.values() if e['kind']=='paper')==[25,27,28])
    for e in events.values():
        if e['kind']=='paper':require(e['minutes']==180 and e['rangeIds']==old_events[e['id']]['rangeIds'])
    return dict(events=446,originalEventsRetained=440,ranges=274,total=8919,maximum=9000,shared=225)
check('全部事件保全、真实前置、每日和总容量',schedule)

def sources():
    count=0
    prefixes=('资料/课堂题面/','资料/真题原卷/','资料/用户指定题面/','资料/教学备课母本/逐题备课/','资料/教学备课母本/教师专用预留题/')
    for rel,info in before.items():
        if rel.startswith(prefixes):require((R/rel).is_file() and sha(R/rel)==info['sha256'],rel);count+=1
    require(count>247)
    return dict(unchangedSourceFiles=count,oldMathEvidenceReusedByIdenticalBytes=True,not247MathReaudit=True)
check('原题、保护与旧逐题数学字节保全',sources)
teacher=module('t2_teacher','方案/课堂执行/T1课堂任务.py')
runtime=module('t2_runtime','资料/教学备课母本/N1训练与补救/S2训练执行.py')
gate=module('t2_gate','方案/课堂执行/N1发送负载核验.py')

def all_tasks():
    idx=read('资料/教学备课母本/N1训练与补救/训练执行索引.json');count=0
    for typ in idx['types']:
        for member in typ['sequence']:
            rid=member['rangeId'];ev=next(e for e in events.values() if e.get('coversOriginalRange') and rid in e.get('rangeIds',[]))
            card=teacher.prepare(ev['id'],rid);require(card['day']==ev['day'] and card['minutes']==ev['minutes'])
            require(card['mayDeliverFormalLesson'] is False)
            if member['protected']:require(card['studentPayload'] is None)
            else:
                require(card['studentPayload'] is not None)
                for link in re.findall(r'\]\(([^\n]+?)\)',card['studentPayload']['text']):
                    if not link.startswith(('https:','http:','data:','#')):require(R in Path(link).resolve().parents and Path(link).is_file())
            count+=1
    require(count==274);return dict(ranges=count,notMathOrPedagogyCertification=True)
check('全部现行范围调用、保护未交与恢复图链',all_tasks)

def staged_lesson():
    card=teacher.prepare('D14-question-09','M2-2018-Q21-WHOLE');st=card['stagedDelivery']
    require(len(st['stages'])==2 and card['minutes']==25)
    require([s['id'] for s in st['stages']]==['convergence','limit'])
    for s in st['stages']:require(s['teachingText'] and s['handoffText'] and s['failureReturns'])
    require('Le^L' in card['answerAfterSubmission']['text'] and '规范答卷'==card['answerAfterSubmission']['sectionHeading'])
    require('阶段一' not in card['studentPayload']['text'] and 'STAGE' not in card['studentPayload']['text'])
    require(all(st['afterWholeSubmission'][k] for k in ('reviewHeading','summaryHeading','frameworkHeading')))
    require('取对数' in st['stages'][0]['teachingText'] and 'x_1>0' in st['stages'][0]['teachingText'])
    require('最早断点' in st['remediationText'] or '教师故障返回' in st['remediationText'])
    rejects(lambda:teacher.section('## 同名\na\n## 同名\nb','同名'))
    return '两阶段完整正文/接手、独立答案、三种总结与具体补救实际取出；没有发学生或授学习结果'
check('连贯讲稿进入实际任务工具',staged_lesson)

def bank():
    bank=read('资料/教学备课母本/N1训练与补救/T1专项训练/任务索引.json');tasks={x['taskId']:x for x in bank['tasks']}
    require(len(tasks)==9 and set(tasks)=={'T1-A','T1-B','T1-C','T2-D','T2-E','T2-F','T2-G','T2-H','T2-I'})
    require(sum(tasks['T2-'+x]['plannedMinutes'] for x in 'DEFGHI')==150)
    for t in tasks.values():
        require(t['cleanQuestion']!=t['teacherAnswer'] and (R/t['cleanQuestion']).is_file() and (R/t['teacherAnswer']).is_file())
        require(t['plannedMinutes']==sum(t['minuteBreakdown'].values()))
        require(all(e in events for e in t['prerequisites']))
        net=(R/t['cleanQuestion']).read_text(encoding='utf-8-sig')
        require(not any(x in net for x in ('教师核答','题型：','本题用','答案为')))
        require(not any(re.search(rf'(?<!\d){y}(?!\d)',net) for y in (2021,2022,2026)))
        p={'questionIds':[],'phase':'independent','selfComposedTaskId':t['taskId'],'selfComposedCleanSHA256':sha(R/t['cleanQuestion']),'text':net}
        r=gate.inspect(p);require(not r['pass'] and any('真实完整时间槽' in x for x in r['errors']))
    return '9个唯一自编任务；全部净题/核答/前置/完整估时可读；无真实槽均拒绝，不冒真题'
check('完整新训练实际材料与无槽不发',bank)

def metadata():
    narrative=module('t2_narrative','方案/系统维护/当前叙述核验.py')
    require(narrative.check(R)['passed'],str(narrative.check(R)))
    budget=module('t2_budget','方案/系统维护/当前预算视图.py');require(budget.check(R)['passed'])
    j=read('方案/覆盖与容量/逐日真题配置.json')
    require(j['consumerScheduleSync']['ledgerSHA256']==sha(R/'方案/覆盖与容量/逐日执行事件.json'))
    require(j['timeWindows']['mockDailyMaximum']==300)
    require('148小时39分' in (R/'方案/30天带学规划.md').read_text(encoding='utf-8-sig'))
    require('| 28 | 2026整卷连续独立作答 | 300 |' in (R/'方案/覆盖与容量/容量与全量任务安排.md').read_text(encoding='utf-8-sig'))
    return '规则、规划、日程、容量、静态说明与配置来源指纹按实际内容一致'
check('预算正文与次级入口同步',metadata)

def history():
    for rel,info in before.items():
        if rel.startswith(('学习记录/学习事件记录','学习记录/阶段学习小结','学习记录/原始')) or rel.endswith(('S2实际占用账.json','S2训练实证.json')):
            require(sha(R/rel)==info['sha256'],rel)
    s=read('学习记录/系统状态.json');require(s['formalTeachingStarted'] is False and s['formalTeachingStartDate'] is None and s['dailyRecords']['formalDays']==0)
    old_s=read('方案/系统维护/整理记录/'+BATCH+'/修改前/学习记录/系统状态.json')
    for key in ('learner','sessionEvidence','currentEvidenceLimits'):require(s[key]==old_s[key],key)
    require(s['currentTask']['lastEvidence']=='E017' and s['activeMaintenance']['crossSystemDelivery']=='已取消，不发送')
    rejects(lambda:runtime.transact(lambda j:j))
    return '原答/帮助/接触与真实占用账未改变；未开课拒绝写真实账，831不发送'
check('真实历史、正式启动与取消同步边界',history)

def execution():
    p=R/'方案/系统维护/整理记录'/BATCH/'定向运行测试.py'
    proc=subprocess.run([sys.executable,'-B','-X','utf8',str(p)],capture_output=True,text=True,encoding='utf-8')
    require(proc.returncode==0,proc.stdout+proc.stderr)
    result=json.loads(proc.stdout);require(result['passed'] and result['realJournalsUnchanged'])
    return result
check('容量实占、未交和部分续做等实际运行分支',execution)

def final_send_gate():
    from unittest.mock import patch
    fixture=module('t2_send_fixture','方案/系统维护/整理记录/'+BATCH+'/定向运行测试.py')
    m=fixture.m;j=fixture.prepared()
    tasks={t['taskId']:t for t in m.read(m.OUT/'T1专项训练/任务索引.json')['tasks']}
    for tid in ('T2-D','T2-E'):
        t=tasks[tid]
        for dep in t['prerequisites']:fixture.prior(j,dep)
        j=m.reserve_practice(tid,25,j,dict(evidenceRef='TEST_ONLY-send',trainingNeed='撤提示',fullEstimateIncludesFeedback=True,actualCompleteMinutesEstimate=t['plannedMinutes']))
    pending=dict(questionIds=[],phase='independent',selfComposedTaskId='T2-E',selfComposedCleanSHA256=sha(R/tasks['T2-E']['cleanQuestion']),text=(R/tasks['T2-E']['cleanQuestion']).read_text(encoding='utf-8-sig'))
    old_reader=Path.read_text
    def inspect_with(journal,payload):
        def reader(path,*args,**kw):
            if path.resolve()==m.JOURNAL.resolve():return json.dumps(journal,ensure_ascii=False)
            return old_reader(path,*args,**kw)
        with patch.object(Path,'read_text',reader):return gate.inspect(payload)
    require(inspect_with(j,pending)['pass'])
    late=m.record_result(j,dict(taskId='T2-D',actualDay=25,actualMinutes=30,evidenceRef='TEST_ONLY-overrun',completedWholeRange=True,feedbackCompleted=True))
    require(not inspect_with(late,pending)['pass'],'旧净题绕过新容量警报')
    part=m.record_result(j,dict(taskId='T2-D',actualDay=25,actualMinutes=10,evidenceRef='TEST_ONLY-partial',completedWholeRange=False,feedbackCompleted=False,remainingOutputs=['当前D原题未完部分'],lastEstablishedStep='t=2已核'))
    resume=m.practice_view('T2-D',part)['studentPayload'];require(resume['phase']=='resume')
    require(inspect_with(part,resume)['pass'],'已开始原题的净题续做应可核过')
    wrong=copy.deepcopy(resume);wrong['phase']='independent';require(not inspect_with(part,wrong)['pass'])
    wrong=copy.deepcopy(pending);wrong['phase']='resume';require(not inspect_with(j,wrong)['pass'])
    for day in (25,27,28):
        event=next(e for e in events.values() if e['day']==day and e['kind']=='paper')
        paper_path=R/event['studentPaperPath']
        payload=dict(questionIds=sorted({re.match(r'M2-\d{4}-Q\d{2}',rid)[0] for rid in event['rangeIds']}),
            phase='independent',paperEventId=event['id'],paperSourceSHA256=sha(paper_path),
            paperActivationEvidence=dict(eventId=event['id'],readinessEvidence='TEST_ONLY-文字准备',startEvidence='TEST_ONLY-文字启动'),
            text='',attachments=[str(paper_path)])
        missing=fixture.journal(day)
        require(not inspect_with(missing,payload)['pass'],'文字activation不能代替真实准备和开场')
        ready=fixture.prepared(day)
        require(inspect_with(ready,payload)['pass'],'真实已完成公共准备和开场应可核过原卷')
        ready['actualCompletions']=[r for r in ready['actualCompletions'] if r['eventId']!=m.COMMON_PREPARATION]
        require(not inspect_with(ready,payload)['pass'],'开场与卷记录不能代替公共准备真实输出')
    return '独立净题重核真实容量；超时阻断未开始题，原题仅续做；三整卷文字activation不能绕过真实公共准备和开场；全内存未写真账'
check('最终发送口防旧净题绕过与原题续做',final_send_gate)

result=dict(batch=BATCH,passed=all(x['passed'] for x in checks),checks=checks,notLearningFacts=True,
    scope='T2新增容量、实际正文与有限完整训练的定向检查；数学、教学语义另由亲核与限定独审证明，不冒全247重新独审')
out=Path(a.output) if a.output else O/'定向验收结果.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2));sys.exit(0 if result['passed'] else 1)
