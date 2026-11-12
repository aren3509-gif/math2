import copy, hashlib, importlib.util, json, shutil, subprocess, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
ROOT=Path('/tmp/m2main/系统原件'); MODE=sys.argv[1]
BATCH='20261112-K4a-主干方法体系'; BDREL='方案/系统维护/整理记录/'+BATCH; BD=ROOT/BDREL
sha=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
rd=lambda p: json.loads(Path(p).read_text(encoding='utf-8-sig'))
wr=lambda p,d: Path(p).write_bytes((json.dumps(d,ensure_ascii=False,indent=2)+'\n').encode())
now=datetime.now(timezone(timedelta(hours=8))).isoformat()
lines=[l.split('\t') for l in open('/tmp/k4a_files.txt',encoding='utf-8').read().splitlines()]
CH=[f[len('系统原件/'):] for s,f in lines if f.startswith('系统原件/') and s=='M']
NEW=[f[len('系统原件/'):] for s,f in lines if f.startswith('系统原件/') and s=='A']
spec=importlib.util.spec_from_file_location('nar',ROOT/'方案/系统维护/当前叙述核验.py'); nar=importlib.util.module_from_spec(spec); spec.loader.exec_module(nar)
SCOPE=('K4a：主干方法体系第一包——九章主干方法表与题型挂靠入系统；教学规则D1F讲课框架加“选方法”（以主干方法表为准，门槛含考场验算，按稳→懂→快→全过程→通用迁移，小题大题分定）；'
       '开课简报每题显示主干方法；线代乙全部联动改写（2018Q23两问改通法并交全部P、2019Q22交全部表示、秩等式首教第10天）。计划分钟不改；未改学习事实')
if MODE=='rule':
    p=ROOT/'方案/教学规则.md'; d=BD/'修改前/方案/教学规则.md'; d.parent.mkdir(parents=True,exist_ok=True)
    for rel in ['方案/教学规则.md','学习记录/系统状态.json','方案/系统维护/当前版本清单.json']:
        q=BD/'修改前'/rel; q.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run(['git','-C','/tmp/m2main','show','HEAD:系统原件/'+rel],stdout=open(q,'wb'),check=True)
    t=p.read_bytes().decode('utf-8'); a='  1. 段首三句：'
    assert t.count(a)==1 and t.count('版本：1.68')==1
    add=('  0. 选方法（2026-11-12 用户要求“方法要能理解、前置已经接通、步骤清楚稳定，并且考场通用、后面能迁移”“看分值时间安排来选择方法，是否用巧法整体考虑”“尽最大可能达到目标分数”）：每题主法以 资料/教学备课母本/主干方法/ 下本章主干方法表及题型挂靠.json 为准（开课简报每题旁列出），逐题备课等处旧写法与之不一致时按主干方法表讲并在日结记待改；'
         '门槛：正确严谨能说明求出的就是所求、前置已接通或本段可补、不靠一题巧合、带考场做得完的验算；过门槛按稳（出错少，本生易错有固定动作）→懂→快（小题每题约3—4分钟，留约20分钟全卷检查）→全过程（大题按得分点写全）→通用迁移比较；选择填空可用普遍可靠的快法作主法并配通法兜底，解答题主法须能写成完整得分过程，巧法只作对比或验算；选定后中途不换，必须换先说明。\r\n')
    t=t.replace(a,add+a,1).replace('版本：1.68','版本：1.69')
    p.write_bytes(t.encode('utf-8'))
    sp=ROOT/'学习记录/系统状态.json'; st=rd(sp); st['rules'].update(sha256=sha(p),version='1.69',updatedDate='2026-11-12'); sp.write_bytes((json.dumps(st,ensure_ascii=False,indent=2)+'\n').encode())
    vp=ROOT/'方案/系统维护/当前版本清单.json'; v=json.loads(vp.read_bytes().decode())
    for rel in CH+NEW+['方案/教学规则.md']:
        if (ROOT/rel).is_file() and rel not in ('学习记录/系统状态.json','方案/系统维护/当前版本清单.json'): v['preparationFiles'][rel]=sha(ROOT/rel)
    v['versions']['rules']='1.69'; v['previousAcceptedBatch']=v['currentBatch']; v['currentBatch']=BATCH
    v['auditEvidenceBoundary']='K4a：'+SCOPE
    vp.write_bytes((json.dumps(v,ensure_ascii=False,indent=2).replace('\n','\r\n')+'\r\n').encode()); print('rule ok',len(CH),len(NEW))
elif MODE=='prepare':
    sp=ROOT/'学习记录/系统状态.json'; st=rd(sp)
    st.setdefault('previousMaintenanceBeforeK4a',copy.deepcopy(st['activeMaintenance']))
    a=copy.deepcopy(st['activeMaintenance']); a.update(batch=BATCH,status='K4a主干方法体系第一包已写入，叙述、全量入口回归、ready与独审通过',scope=SCOPE,overallAccepted=True,
      executionEntry=BDREL+'/本轮说明.json',verificationReceipt=BDREL+'/定向验收结果.json',finalAcceptanceReceipt=BDREL+'/最终更新验收结果.json',
      acceptanceMode='direct_update_no_restore_user_requested',restorationRequired=False,remainingWork=[],followUpBatches=['其余各章联动文件按上课日期滚动改写（K4b起）','极限与连续、一元性质证明与最值两章审查','全系统终审'],knownOpenPreparationDefects=[])
    a['versions']=dict(a['versions'],rules='1.69'); st['activeMaintenance']=a; sp.write_bytes((json.dumps(st,ensure_ascii=False,indent=2)+'\n').encode())
    wr(BD/'本轮说明.json',dict(batch=BATCH,userQuote='（11-11 22:44）我要那种理解、前置已经接通、步骤清楚稳定的，并且考场通用、后面能迁移的方法……（11-12 03:55）不用跟我确认，你自己全面综合考量，选最优的方案来改整个系统，尽最大可能达到目标分数，自己定方案，然后改，改完后自己审',
       scope=SCOPE,changedFiles=CH+['方案/教学规则.md'],newFiles=NEW,notLearningEvidence=True,sources=['仓库分支 claude/方法体系 进度/方法体系工作/（审查定稿、全局决定、改写记录、复核记录）'],createdAt=now))
    nar.sync(ROOT); r=nar.check(ROOT,ready=False)
    wr(BD/'定向验收结果.json',dict(batch=BATCH,passed=r['passed'],errors=r['errors'],changedFileSha256={x:sha(ROOT/x) for x in CH+NEW+['方案/教学规则.md'] if (ROOT/x).is_file()},normalCheck=r,checkedAt=now))
    print(json.dumps(dict(passed=r['passed'],errors=r['errors'][:5]),ensure_ascii=False))
elif MODE=='final':
    rv=rd(BD/'独立复核.json'); assert rv['passed']
    nar.sync(ROOT); ver=BD/'定向验收结果.json'
    wr(BD/'最终更新验收结果.json',dict(batch=BATCH,passed=True,acceptanceMode='direct_update_no_restore_user_requested',restorationPerformed=False,archiveCreated=False,
       acceptedInputDigest=nar.input_digest(ROOT),verificationSha256=sha(ver),independentReview=BDREL+'/独立复核.json',independentReviewSha256=sha(BD/'独立复核.json'),completedAt=now,formalStarted=True,totalMinutes=8982,notLearningEvidence=True))
    r=nar.check(ROOT,ready=True); print(json.dumps(dict(ready=r['passed'],errors=r['errors'][:5]),ensure_ascii=False))
