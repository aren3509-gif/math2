"""RF7接手发现的叙述缺陷；直接更新，不恢复，不产生学习事实。"""
from pathlib import Path
import copy, datetime, hashlib, importlib.util, json, re, sys

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).parent
BATCH = OUT.name
REL = OUT.relative_to(ROOT).as_posix()
STATE = '学习记录/系统状态.json'
MANIFEST = '方案/系统维护/当前版本清单.json'
CONFIG = '方案/系统维护/当前叙述绑定.json'
CHECKER = '方案/系统维护/当前叙述核验.py'
NEW_CHECKER = '方案/系统维护/当前日程叙述核验.py'

def read(p): return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def write(p, x): (ROOT/p).write_text(json.dumps(x, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
def sha(p): return hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
def mod(p, name):
    s=importlib.util.spec_from_file_location(name, ROOT/p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
def save(p):
    target=OUT/'修改前'/p
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes((ROOT/p).read_bytes())

def init():
    assert not (OUT/'修改前').exists(), '不可覆盖修改前证据'
    s=read(STATE); a=s['activeMaintenance']; m=read(MANIFEST)
    assert a['overallAccepted'] and a['batch']==m['currentBatch']
    ready=mod(CHECKER,'h1_baseline').check(ROOT,ready=True)
    assert ready['passed'],ready['errors']
    write(REL+'/修改前核验.json',ready)
    targets=[STATE,MANIFEST,CONFIG,CHECKER,'方案/每日教学安排.md',
       '资料/教学备课母本/逐日实施稿/入口.md','方案/系统维护/系统问题与整改表.md',
       '学习记录/教师问题与整改表.md','学习记录/三方卡点逐项闭环表.md']
    targets += [p.relative_to(ROOT).as_posix() for p in (ROOT/'资料/教学备课母本/逐日实施稿').glob('第*天.md')]
    targets += [a['executionEntry'],a['verificationReceipt'],a['finalAcceptanceReceipt']]
    for p in targets: save(p)
    write(REL+'/本轮说明.json',dict(batch=BATCH,scope='接手实际读到的RF7当前容量叙述冲突、目录旧分钟及相同漏检；仅叙述和定向防线，未改数学、事件、容量或学习事实',
       priorBatch=a['batch'],priorFinalReceipt=a['finalAcceptanceReceipt'],directUpdate=True,restorationRequired=False,
       findings=['D6旧30分钟余量及可选保持默认','D24置换已移至D30的2016Q20','D27补救池33与事件21冲突，遗漏公开原问12',
                 '日稿残留EV5默认提前保持分支及目录旧分钟','每日末段旧8932/225默认','三表RF7末段D30旧26及恢复措辞'],
       unchangedEvidence='修改前当前版本清单及同批实际接受回执；逐字节复用，实改冻结后独审',formalStarted=False))
    s['previousMaintenanceBeforeRF7H1']=copy.deepcopy(a)
    s['activeMaintenance']=dict(batch=BATCH,status='接手人工发现叙述冲突，限定实修中，暂不教学',
       scope=read(REL+'/本轮说明.json')['scope'],overallAccepted=False,formalStartAuthorized=False,crossSystemDelivery='已取消，不发送',
       executionEntry=REL+'/本轮说明.json',verificationReceipt=REL+'/定向验收结果.json',finalAcceptanceReceipt=REL+'/最终更新验收结果.json',
       acceptanceMode='direct_update_no_restore_user_requested',restorationRequired=False,versions=a['versions'],
       remainingWork=['修当前叙述与直接关联','补漏检并做定向反例','冻结后独审、主控亲核、同批直接验收'],
       knownOpenPreparationDefects=read(REL+'/本轮说明.json')['findings'],owners={'root':'全部实修及验收；独审代理只读准备文件并仅写本批独审回执'},
       acceptanceCondition='本批叙述内容、未改字节复用、真实底账、定向反例及冻结后独立复核通过；不恢复，不开课',
       knownExecutionLimits=a['knownExecutionLimits'])
    s.update(phase='preparation_revision',mode='接手叙述缺陷实修；正式未开课');write(STATE,s)
    mod(CHECKER,'h1_init_sync').sync(ROOT)
    print(json.dumps({'registered':BATCH,'formalStarted':False},ensure_ascii=False))

def edit():
    assert read(STATE)['activeMaintenance']['batch']==BATCH
    p=ROOT/'方案/每日教学安排.md'; t=p.read_text(encoding='utf-8-sig')
    t=t.replace('版本1.26；','版本1.27；',1)
    d6='本日2025Q16完整通解保持17分钟已固定计入299分钟基线，日窗外仅1分钟。公共准备若仍未完成，先取得完整20分钟真实容量；延期固定复练须保留足额返回，不能沿用旧30分钟余量或另领一份可选保持。'
    d24='公共准备已完成则不重复收费；若仍未完成，先取得完整20分钟真实容量及被置换任务的足额返回。2016Q20已排在第30天，不能再作为本日未开始题释放25分钟；第30天共享仅1分钟，无足额返回不得批准置换。必要补救和休息不挪作默认新增。'
    t=re.sub(r'^T4本日分配：.*$',d6,t,flags=re.M)
    t=re.sub(r'^默认已做公共准备，今日不重复收费。.*$',d24,t,flags=re.M)
    t=t.replace('固定完整复练17分钟，独立的唯一必要补救池33分钟','固定完整复练17分钟，完整公开原问12分钟，独立的唯一必要补救池21分钟')
    t=t.replace('恢复10、固定完整复练17、唯一补救池33均已入基线','恢复10、固定完整复练17、完整公开原问12、唯一补救池21均已入基线')
    start=t.index('## T3：同一150小时内的深度执行')
    end=t.index('## EV6课堂取用补充',start)
    t=t[:start]+'''## 当前分段讲练与固定复练

矩阵45、基本函数40、导数48分钟按T3分段正文及真实反馈取用。固定完整复练按RF7执行页和当前事件底账；原五包保持已固定，不并行执行EV5晚日默认或提前保持默认。原11道自编题只在真实前置、必要补救和足额唯一容量满足时替代，不预授节余。

当前454事件共8982分钟，含405分钟必要补救和72分钟共享余池，窗外散余18分钟；D30共享仅1分钟。全部固定复练、真实返回和可选训练共用同一实际账，不能据旧8932/225共享预算再次领时。旧文保存在本批修改前快照，仅供追溯。

'''+t[end:]
    p.write_text(t,encoding='utf-8')
    replacement='RF7本日执行：开场和日末核当前事件及S2同一实际账。固定完整复练沿RF7入口取用，原五包不再执行EV5默认提前或晚日可选路线。必要前置、补救和已锁返回优先；实际不足保留具体未完和足额返回，不预授节余、保持或学习完成。'
    for p in (ROOT/'资料/教学备课母本/逐日实施稿').glob('第*天.md'):
        t=p.read_text(encoding='utf-8-sig'); old=t
        t=re.sub(r'^EV5本日执行：.*$',replacement,t,flags=re.M)
        t=re.sub(r'^本日必要前置及公共准备优先。原30分钟真实.*$',d6,t,flags=re.M)
        t=t.replace('本日固定17分钟，剩余唯一补救池33分钟','本日固定17分钟，另有完整公开原问12分钟，剩余唯一补救池21分钟')
        if t!=old: p.write_text(t,encoding='utf-8')
    ledger=read('方案/覆盖与容量/逐日执行事件.json')['events']
    p=ROOT/'资料/教学备课母本/逐日实施稿/入口.md';t=p.read_text(encoding='utf-8-sig')
    def index_line(m):
        day=int(m[1]);return m[0].replace(m[2]+'分钟准备估计',str(sum(e['minutes'] for e in ledger if e['day']==day))+'分钟准备估计')
    t=re.sub(r'^.*第(\d{2})天.*（(\d+)分钟准备估计）.*$',index_line,t,flags=re.M);p.write_text(t,encoding='utf-8')
    for rel in ['方案/系统维护/系统问题与整改表.md','学习记录/教师问题与整改表.md','学习记录/三方卡点逐项闭环表.md']:
        p=ROOT/rel;t=p.read_text(encoding='utf-8-sig')
        t=t.replace('D30弹性由71变26的代价及40分钟返回不足必须显式保留','D30共享余池现为1分钟，旧25/40分钟返回均无默认足额位置')
        t=t.replace('本批材料、运行、独审和恢复完成状态统一读取activeMaintenance','本批材料、运行、独审和直接更新验收状态统一读取activeMaintenance')
        t+='\n## RF7H1接手叙述复发处置\n\n沿S07/S22/S23/S37、J30/J42追查本次漏同步；实际改动、原文快照、底账核算、定向反例和独审见当前activeMaintenance所指本批说明及回执。未改数学和C/E学习证据逐字节保留；叙述修复不授学习通过。\n'
        p.write_text(t,encoding='utf-8')
    s=read(STATE);s['currentTask']['status']='试课暂停E017；当前准备读取activeMaintenance，正式未开课';write(STATE,s)
    print('当前叙述已实改；尚未验收')

def verify():
    facts=mod(CHECKER,'h1_facts'); prose=mod(NEW_CHECKER,'h1_prose')
    baseline=read(REL+'/修改前/'+MANIFEST)
    changed={p:dict(before=h,after=sha(p)) for p,h in baseline['preparationFiles'].items() if sha(p)!=h}
    saved={p.relative_to(OUT/'修改前').as_posix() for p in (OUT/'修改前').rglob('*') if p.is_file()}
    assert set(changed)<=saved, '发现本批未保全的额外变化：'+str(set(changed)-saved)
    allowed={'方案/每日教学安排.md',CHECKER,CONFIG,'方案/系统维护/系统问题与整改表.md',
        '学习记录/教师问题与整改表.md','学习记录/三方卡点逐项闭环表.md'}
    allowed.update(p.relative_to(ROOT).as_posix() for p in (ROOT/'资料/教学备课母本/逐日实施稿').glob('*.md'))
    assert set(changed)<=allowed,changed
    s=read(STATE);before=read(REL+'/修改前/'+STATE)
    excluded={'activeMaintenance','previousMaintenanceBeforeRF7H1','preparation','lastCompletedMaintenance','phase','mode'}
    for k in set(s)|set(before):
        if k in excluded:continue
        if k=='currentTask':
            a=copy.deepcopy(s[k]);b=copy.deepcopy(before[k]);a.pop('status');b.pop('status');assert a==b
        else:assert s.get(k)==before.get(k),'非维护字段改变：'+k
    assert s['formalTeachingStarted'] is False and s['formalTeachingStartDate'] is None and s['dailyRecords']['formalDays']==0
    current=prose.check(ROOT);assert current['passed'],current['errors']
    old_overrides={p:(OUT/'修改前'/p).read_text(encoding='utf-8-sig') for p in saved if p.endswith('.md')}
    old=prose.check(ROOT,old_overrides);assert not old['passed'] and len(old['errors'])>=20
    cases=[]
    def reject(label,rel,content):
        r=prose.check(ROOT,{rel:content});assert not r['passed'],label;cases.append(dict(case=label,passed=True,errors=r['errors']))
    daily='方案/每日教学安排.md';t=(ROOT/daily).read_text(encoding='utf-8-sig')
    reject('D27当前池21篡为33',daily,t.replace('独立的唯一必要补救池21分钟','独立的唯一必要补救池33分钟'))
    rel='资料/教学备课母本/逐日实施稿/第27天.md';t=(ROOT/rel).read_text(encoding='utf-8-sig')
    reject('日稿D27池21篡为33',rel,t.replace('剩余唯一补救池21分钟','剩余唯一补救池33分钟'))
    for day in (6,24):
        r=prose.check(ROOT,{daily:old_overrides[daily]});assert not r['passed']
        cases.append(dict(case=f'修改前D{day:02d}旧置换被拦',passed=True,errors=[e for e in r['errors'] if ('235' if day==6 else '908') in e]))
        assert cases[-1]['errors']
    rel='资料/教学备课母本/逐日实施稿/入口.md';t=(ROOT/rel).read_text(encoding='utf-8-sig')
    reject('目录分钟300篡为290',rel,t.replace('300分钟准备估计','290分钟准备估计',1))
    rel='资料/教学备课母本/逐日实施稿/第24天.md';t=(ROOT/rel).read_text(encoding='utf-8-sig')
    reject('日稿恢复已撤EV5默认',rel,t+'\nEV5本日执行：恢复旧默认\n')
    rel='学习记录/教师问题与整改表.md';t=(ROOT/rel).read_text(encoding='utf-8-sig')
    reject('闭环D30池1篡为26',rel,t.replace('D30共享余池现为1分钟','D30共享余池现为26分钟'))
    rel='资料/教学备课母本/逐日实施稿/入口.md';t=(ROOT/rel).read_text(encoding='utf-8-sig')
    reject('目录D28恢复旧标题',rel,t.replace('第28天：2026整卷连续独立作答','第28天：2022答卷复盘与定向复验'))
    rel='资料/教学备课母本/逐日实施稿/第06天.md';t=(ROOT/rel).read_text(encoding='utf-8-sig')
    reject('固定任务恢复旧S2默认取用',rel,t+'\n按S2 select→reserve_selection→retention_view及N1执行\n')
    rel='资料/教学备课母本/逐日实施稿/第27天.md';t=(ROOT/rel).read_text(encoding='utf-8-sig')
    reject('三卷恢复旧50整池默认',rel,t+'\nT3本日单池优先候选为26＋24＝50，已含本日300内。\n')
    rel='资料/教学备课母本/逐日实施稿/第30天.md';t=(ROOT/rel).read_text(encoding='utf-8-sig')
    reject('D30恢复26分钟池',rel,t.replace('1分钟唯一共享池','26分钟唯一共享池'))
    assert len(cases)==11
    for rel in ('学习记录/教师问题与整改表.md','学习记录/三方卡点逐项闭环表.md'):
        appended=(ROOT/rel).read_text(encoding='utf-8-sig')+'\n普通课堂实际归档示例（仅内存，不写真实记录）\n'
        assert prose.check(ROOT,{rel:appended})['passed'],'普通记录追加被误拦'
        cases.append(dict(case='可变记录允许普通追加：'+rel,passed=True))
    normal=facts.check(ROOT,ready=False);assert normal['passed'],normal['errors']
    diff=[]
    import difflib
    for p in sorted(saved):
        if p.endswith('.md') and (ROOT/p).read_bytes()!=(OUT/'修改前'/p).read_bytes():
            oldtext=(OUT/'修改前'/p).read_text(encoding='utf-8-sig');newtext=(ROOT/p).read_text(encoding='utf-8-sig')
            diff.append('\n'.join(difflib.unified_diff(oldtext.splitlines(),newtext.splitlines(),fromfile='修改前/'+p,tofile=p,lineterm='')))
    (OUT/'全部正文差分.txt').write_text('\n\n'.join(diff)+'\n',encoding='utf-8')
    result=dict(batch=BATCH,passed=True,errors=[],scope=read(REL+'/本轮说明.json')['scope'],
        changedBaselineFiles=changed,reusedUnchangedFiles=len(baseline['preparationFiles'])-len(changed),
        originalDefectsCaught=old['errors'],regressionCases=cases,currentNarrative=normal,
        formalStarted=False,learningFactsUnchanged=True,restorationPerformed=False)
    write(REL+'/定向验收结果.json',result)
    print(json.dumps(dict(passed=True,changed=len(changed),reused=result['reusedUnchangedFiles'],regressions=len(cases)),ensure_ascii=False))

def freeze():
    config=read(CONFIG)
    if NEW_CHECKER not in config['sourceFiles']:config['sourceFiles'].append(NEW_CHECKER)
    write(CONFIG,config)
    s=read(STATE);s['activeMaintenance']['remainingWork']=['冻结后的独立复核、主控采纳及最终直接更新验收'];write(STATE,s)
    facts=mod(CHECKER,'h1_freeze_sync');facts.sync(ROOT)
    verify()
    m=read(REL+'/修改前/'+MANIFEST);m['previousAcceptedBatch']=m['currentBatch'];m['currentBatch']=BATCH
    m['versions']=facts.actual_versions(ROOT)
    saved=OUT/'修改前'
    for p in saved.rglob('*'):
        if not p.is_file():continue
        rel=p.relative_to(saved).as_posix()
        if rel in (STATE,MANIFEST) or rel.startswith('方案/系统维护/整理记录/'):continue
        if (ROOT/rel).read_bytes()!=p.read_bytes():m['preparationFiles'][rel]=sha(rel)
    for rel in config.get('mutableRecordFiles',[]):m['preparationFiles'].pop(rel,None)
    for rel in [NEW_CHECKER,REL+'/接手实修.py']:m['preparationFiles'][rel]=sha(rel)
    m['auditEvidenceBoundary']='RF7H1仅审叙述漏同步及定向防线；未改RF7数学/事件/容量/工具逐字节复用原验据；正式权限只取当前同批回执'
    write(MANIFEST,m)
    mutable_review={rel:sha(rel) for rel in config.get('mutableRecordFiles',[]) if rel in saved.as_posix() or (saved/rel).is_file()}
    frozen_sources=dict(m['preparationFiles']);frozen_sources.update(mutable_review)
    write(REL+'/冻结待独审.json',dict(batch=BATCH,sourceSHA256=frozen_sources,
        currentVersionManifestSHA256=sha(MANIFEST),verificationSHA256=sha(REL+'/定向验收结果.json'),
        changedFiles=read(REL+'/定向验收结果.json')['changedBaselineFiles'],newFiles=[NEW_CHECKER,REL+'/接手实修.py'],
        reviewedMutableFiles=mutable_review,mutableMeaning='仅冻结本批独审瞬间；不加入当前不可变清单，不阻断正式学习正常归档'))
    print('实改已冻结，等待未施工代理独审')

def accept():
    review=read(REL+'/独立复核.json');frozen=read(REL+'/冻结待独审.json')
    assert review['passed'] and review['batch']==BATCH and not review.get('remainingIssues')
    assert review['currentVersionManifestSHA256']==frozen['currentVersionManifestSHA256']==sha(MANIFEST)
    assert review['frozenSHA256']==sha(REL+'/冻结待独审.json')
    for rel,h in frozen['sourceSHA256'].items():assert sha(rel)==h,rel
    assert frozen['verificationSHA256']==sha(REL+'/定向验收结果.json')
    facts=mod(CHECKER,'h1_accept');r=facts.check(ROOT,ready=False);assert r['passed'],r['errors']
    s=read(STATE);previous_completed=copy.deepcopy(s.get('lastCompletedMaintenance'))
    try:
        a=s['activeMaintenance'];a.update(overallAccepted=True,remainingWork=[],knownOpenPreparationDefects=[],
            status='RF7H1接手叙述缺陷已实修，定向反例、冻结后独审及直接更新验收通过；正式未开课')
        s.update(phase='preparation_ready',mode='准备已直接更新并复核；正式未开课');write(STATE,s);facts.sync(ROOT)
        write(REL+'/主控采纳.json',dict(batch=BATCH,accepted=True,review=REL+'/独立复核.json',
            basis='主控亲读全部正文差分与独审结果，按当前事件核D6=299余1、D24已无2016Q20、D27=240+10+17+12+21，全部学习事实与事件字节未改',notLearningEvidence=True))
        write(REL+'/最终更新验收结果.json',dict(batch=BATCH,passed=True,acceptanceMode=a['acceptanceMode'],
            restorationPerformed=False,archiveCreated=False,acceptedInputDigest=facts.input_digest(ROOT),
            verificationSha256=sha(REL+'/定向验收结果.json'),independentReview=REL+'/独立复核.json',independentReviewSha256=sha(REL+'/独立复核.json'),
            completedAt=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
            totalMinutes=8982,maximumMinutes=9000,formalStarted=False,learningFactsUnchanged=True,notLearningEvidence=True))
        ready=facts.check(ROOT,ready=True);assert ready['passed'],ready['errors']
        write(REL+'/最终ready核验.json',ready)
    except Exception as exc:
        s=read(STATE);s['activeMaintenance'].update(overallAccepted=False,status='本批最终验收未通过，禁止教学',remainingWork=[str(exc)])
        if previous_completed is None:s.pop('lastCompletedMaintenance',None)
        else:s['lastCompletedMaintenance']=previous_completed
        s.update(phase='preparation_revision',mode='本批验收未完成；正式未开课');write(STATE,s);facts.sync(ROOT)
        write(REL+'/主控采纳.json',dict(batch=BATCH,accepted=False,reason='最终验收失败，独审结论不等于接受',errors=[str(exc)]))
        write(REL+'/最终更新验收结果.json',dict(batch=BATCH,passed=False,errors=[str(exc)],restorationPerformed=False))
        raise
    print(json.dumps({'passed':True,'batch':BATCH,'ready':True,'formalStarted':False},ensure_ascii=False))

def followup():
    p=ROOT/'资料/教学备课母本/逐日实施稿/入口.md';t=p.read_text(encoding='utf-8-sig')
    def title(m):
        day=int(m[1]);h=(ROOT/f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md').read_text(encoding='utf-8-sig').splitlines()[0]
        return '- ['+h.removeprefix('# ').replace(f'第{day:02d}天 ',f'第{day:02d}天：',1)+f'](第{day:02d}天.md)（{m[2]}分钟准备估计）'
    t=re.sub(r'^- \[第(\d{2})天：[^\]]+\]\(第\d{2}天\.md\)（(\d+)分钟准备估计）$',title,t,flags=re.M);p.write_text(t,encoding='utf-8')
    for day in (6,25,27,28):
        p=ROOT/f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md';t=p.read_text(encoding='utf-8-sig')
        t=t.replace('## T4本日实际训练与补救','## RF7本日固定复练与补救')
        t=re.sub(r'^按S2 select→reserve_selection→retention_view.*$',
            '固定任务按RF7完整复练.py的prepare→亲读全部来源→take→提交后review及N1最终发送核验执行，真实结果进入S2同一实际账。教师核验清单不发学生；正式启动、来源、全部输出、最近帮助、间隔及实际余额分别核，准备不算学习事实。',t,flags=re.M)
        p.write_text(t,encoding='utf-8')
    note=read(REL+'/本轮说明.json');note['findings'].append('主控读回追加：日稿目录D28/D29/D30旧标题及4份固定任务旧S2默认取用串');write(REL+'/本轮说明.json',note)

def review_fixes():
    for day in (25,27,28):
        p=ROOT/f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md';t=p.read_text(encoding='utf-8-sig')
        t=re.sub(r'^T3本日单池优先候选.*$',
            '原D/E或J/K整包仍为有真实容量时的替代材料，不再默认占用50分钟。必要补救、固定复练及本日公开原问先保留实际时间；可选任务只在足额唯一余额时取用，不能减少必要教学或恢复。同一attempt与claim保留原答、帮助及真实耗时，受助订正不授独立。',t,flags=re.M)
        p.write_text(t,encoding='utf-8')
    p=ROOT/'资料/教学备课母本/逐日实施稿/第30天.md';t=p.read_text(encoding='utf-8-sig')
    t=t.replace('26分钟唯一共享池承担真实断点与失败返回；25分钟返回仅在实际未占余额足额时可安排，40分钟返回当前没有默认足额位置。原71中的45已转为四项完整复练及相应整问移位，不能继续承诺25与40都能返回。',
        '1分钟唯一共享池承担真实断点与失败返回；25/40分钟完整返回均无默认足额位置，须另外取得真实足额容量后才可批准置换。固定任务及移入完整原问的分钟已逐项计入，不能再次领用旧池。')
    p.write_text(t,encoding='utf-8')
    note=read(REL+'/本轮说明.json');note['findings'].append('独审发现并实修：三纸卷日稿旧26+24=50默认以及D30正文旧26池');write(REL+'/本轮说明.json',note)

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    {'init':init,'edit':edit,'verify':verify,'freeze':freeze,'accept':accept,'followup':followup,'review-fixes':review_fixes}[sys.argv[1]]()
