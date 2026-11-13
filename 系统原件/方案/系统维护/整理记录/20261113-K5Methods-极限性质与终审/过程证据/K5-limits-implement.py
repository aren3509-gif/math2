import json,copy,difflib,re,hashlib
from pathlib import Path
root=Path('/workspace/math2-limits'); b=root/'系统原件'; back=Path('/tmp/K5-limits-before');back.mkdir(exist_ok=True)
changed=[]
def read(p):return p.read_bytes().decode('utf-8-sig').replace('\r\n','\n')
def write(p,s):
 old=p.read_bytes() if p.exists() else b'';bom=old.startswith(b'\xef\xbb\xbf');oldtext=old.decode('utf-8-sig');new=s.replace('\r\n','\n')
 if oldtext.replace('\r\n','\n')==new:return
 if old:
  q=back/p.relative_to(root);q.parent.mkdir(parents=True,exist_ok=True)
  if not q.exists():q.write_bytes(old)
  ol=oldtext.splitlines(keepends=True);norm=[x.rstrip('\r\n') for x in ol];nl=new.splitlines(keepends=True);nn=[x.rstrip('\r\n') for x in nl];result=[]
  default='\r\n' if oldtext.count('\r\n')>oldtext.count('\n')/2 else '\n'
  for tag,i,j,k,l in difflib.SequenceMatcher(None,norm,nn,autojunk=False).get_opcodes():
   if tag=='equal':result.extend(ol[i:j])
   elif tag in ['replace','insert']:
    near=ol[i] if i<len(ol) else ol[-1] if ol else ''
    ending='\r\n' if near.endswith('\r\n') else '\n' if near.endswith('\n') else default
    result.extend(x.rstrip('\r\n')+(ending if x.endswith('\n') else '') for x in nl[k:l])
  raw=(''.join(result)).encode();raw=(b'\xef\xbb\xbf' if bom else b'')+raw
 else: raw=new.encode()
 p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);changed.append(p.relative_to(root).as_posix())
def load(p):return json.loads(read(p))
def save(p,d):write(p,json.dumps(d,ensure_ascii=False,indent=2)+'\n')
a=load(root/'进度/方法体系工作/极限与连续.json')
for x in a['前置日序核对']:
 x['事件']=x['事件'].replace('D12-question-01/D12-question-02','D12-question-01/D12-question-11').replace('D12-question-03/04/07/09','D12-question-04/07').replace('D13-question-01','D13-question-09')
a['审查身份']='K5施工作者在施工前逐题复审，冻结后仍须未参与施工者独审。'
save(root/'进度/方法体系工作/极限与连续.json',a)
idx=load(b/'资料/教学备课母本/同型训练索引.json');gm={g['typeId']:g for g in idx['groups']}
targets={f'L{i:02d}' for i in range(1,10)}|{'L15','L16','C01','C02'}
methods={t: next(x for x in a['题型'] if x['typeId']==t).get('小题主法') or next(x for x in a['题型'] if x['typeId']==t).get('大题主法') for t in targets}
# Use explicit method IDs without repackaging the reviewed mathematical routes.
methods.update({'L01':'JL-1＋JL-4','L02':'JL-1','L03':'JL-5＋JL-1','L04':'JL-1','L05':'JL-3（对数后选JL-1或JL-2）','L06':'JL-3＋JL-1','L07':'JL-5','L08':'JL-5','L09':'JL-5','L15':'JL-1','L16':'JL-5＋JL-4','C01':'JL-6（本题工具按实际前置）','C02':'JL-6＋JL-3'})
# Publish the teaching table, not the audit's construction checklist or protected calculations.
s=read(root/'进度/方法体系工作/极限与连续.md');overview=s[s.index('## 一、'):s.index('## K5施工前')];detail=s[s.index('## 三、'):s.index('## 四、')]
overview=overview.replace('另复用积分章的黎曼和','复用积分章的黎曼和、积分比较和导数章的差商').replace('2017Q15','本章积分估计题')
# The old range-coverage counters did not describe exclusive ownership; omit them from the teaching artifact.
detail=re.sub(r'\n主挂/支持覆盖[^\n]*\n','\n',detail)
detail=detail.replace('## 三、六个主干方法与复习卡','## 二、六个主干方法与复习卡')
header='''# 极限与连续 主干方法表\n\n本表按140/150的稳→懂→快→全过程→通用迁移选法。先核合法性和已教前置，再比较步骤与限时；每个主法都有考场可完成的验算。选择、填空以每题约3—4分钟为粗参考，拿不准回通法；解答须交条件、存在性、余项与原所求。计划分钟以现行日序为准，不把预计省时记成真实节余。\n\n教师在核答或既有复练提交后使用复习卡；学生独立阶段只取净题，不投主干标签、教师答案或保护范围关联。\n\n'''
rows=['## 三、题型挂靠与通法兜底（教师用）','','|题型|用途|小题主法|解答主法|固定核对及边界|','|---|---|---|---|---|']
for x in a['题型']:
 t=x['typeId'];kind=x['小题或大题']; m=methods.get(t,'')
 if t in ['L10','L11']:m='YJ-7（积分章主挂，复用）'
 if t=='L12':m='YJ-7主挂＋DI-1网格支持（复用）'
 if t in ['L13','L14']:m='YJ-6（已验主挂）；JL-4同原理支持'
 if t in ['C03','C04']:m='YD-1（导数章主挂）；JL-6核点值'
 boundary={'L01':'先计内变量和上限的阶；积分主项先用非负比较证明','L02':'先消低阶再配系数；同阶允许负的非零比值','L03':'先证两列趋零；倍率最终小于固定1才能几何夹逼','L04':'定义作商；反例须满足非零、无穷小等全部前提','L05':'底数局部正；有限展开与洛必达按逐题前置分流，最后指数还原','L06':'目标幂趋1对应对数趋0；必要系数消去后必须代回','L07':'原列已知收敛才能设有限L；方程根须全部查','L08':'连续外层不自动可逆；实际值域上的连续逆方可恢复','L09':'发散含振荡；反例可否定，正确必然项仍须一般证明','L10':'宽度×样值；不能对全区间样点逐项作近零等价','L11':'项数、样点和权重三项一起核；常函数只能排错','L12':'格面积和实际区域一起算；只用题给对称','L13':'界覆盖整个积分区间；倒数方向、长度、外因子一起核','L14':'非负权和正分母；直接夹逼保主线，缩放只验尺度','L15':'先通分，分母阶决定保留精度；余项除分母趋零','L16':'不变域→单调有界→合法取限；除候选极限前先分零与非零','C01':'逐接点核点值、左限、右限；2017Q01仅用第1天整块等价','C02':'列全异常点；先核各侧有限性，再分可去/跳跃/第二类','C03':'连续、差商、极值分别取证；只用一阶等价不足求接点导数','C04':'参数分侧还原；二阶用导函数差商，不能用f(h)/h²代替'}[t]
 rows.append('|'+t+'|'+kind+'|'+(m if kind!='大题' else '—')+'|'+(m if kind!='小题' else '—')+'|'+boundary+'|')
end='''\n\n## 四、可简化动作与教学顺序\n\n- 阶比较小题先算各首项、再比较幂次；这是比值定义的简写，负系数不影响同阶。相减抵消则先通分/组合，不逐项粗略替换。\n- 命题小题可用常列、正负交替或成对交替作反例排除；反例逐项满足原前提。剩余正确命题仍用连续复合、连续逆或全部根的证明确认。\n- 正底幂统一取对数。2016Q15用四阶展开；2019Q09位于第12天洛必达首教之后，用一次洛必达作主线，基本极限仅作核验；不能反向覆盖两题不同前置。\n- 直接上下界足够的积分估计不强制缩放；黎曼和不另教Stolz或三角消项。闭区间有界、最值、介值保留现有完整概念与接手，后续寻找极值或证明唯一性再接一元性质章。\n\n|方法范围|首教及首次应用|后续动作|\n|---|---|---|\n|JL-1局部整块等价、JL-6局部连续|第1天D01-question-02|第2天D02-retest-02仅撤提示复验已教动作；不提前展开或洛必达|\n|JL-1一般比值、JL-3入口、JL-4、JL-5|第11天D12-concept-01在先，D12-question-01/11在后|复杂递推、不等式及反例在对应原问内具体完成|\n|JL-1有限展开|第12天D12-concept-02在先，D12-question-04/07在后|保系数和余项，不预用第18天带符号余项证明|\n|JL-2洛必达|第12天D12-concept-03在先，D12-question-12在后|25分钟概念与10分钟原问预算均保留|\n|JL-6完整间断分类|第12天D13-concept-01在先，D13-question-09在后|各侧有限性、候选点和点值须逐题查|\n|跨章复用|积分定义与保序第5天，差商第2天|L10—L14、C03/C04继续读已验主挂正文，不另立平行算法|\n\n函数表示、定义域值域、复合、反函数、基本函数与图形是前置任务。周期函数的定义域须在正负固定周期平移后都保持；不得只核函数式而漏合法输入。概念演示、原接手和全部原问保留，不因主干数量少就删掉考纲死角。\n\n复习卡只唤回实际已教范围。整卷独立窗口不追加提示；同题重建、局部检验、完整保持和异题迁移分别按真实原答取证。\n'''
write(b/'资料/教学备课母本/主干方法/极限与连续.md',header+overview+detail+'\n'.join(rows)+end)
# Add only missing ownership; keep all prior chapter registrations byte-for-byte as JSON objects.
p=b/'资料/教学备课母本/主干方法/题型挂靠.json';h=load(p);prior=copy.deepcopy(h['题型']);h['章节']['极限与连续']={'文件':'资料/教学备课母本/主干方法/极限与连续.md','主干方法':{x['代号']:x['名称'] for x in a['主干方法']}}
for x in a['题型']:
 t=x['typeId']
 if t not in targets:continue
 assert t not in h['题型'],t
 kind=x['小题或大题'];h['题型'][t]=[{'章':'极限与连续','小题或大题':kind,'小题主法':methods[t] if kind!='大题' else None,'大题主法':methods[t] if kind!='小题' else None,'改否':False}]
assert all(h['题型'][k]==v for k,v in prior.items());save(p,h)
# Keep each problem's already-correct route, but expose one consistent teaching framework at every consumer.
p=b/'资料/教学备课母本/逐题教师备课.json';teach=load(p);rs={r['id']:r for x in teach['parents'] for r in x['ranges'] if r.get('typeId') in targets};olds=copy.deepcopy(rs)
framework_map={}
for t in targets:
 old=gm[t]['framework'];framework_map[old]=methods[t]+'：'+old
for rid,r in rs.items():
 t=r['typeId'];code=methods[t]
 if rid=='M2-2016-Q15-WHOLE':code='JL-3＋JL-1（四阶展开）'
 if rid=='M2-2019-Q09-WHOLE':code='JL-3＋JL-2（一次洛必达）'
 if rid=='M2-2022-Q11-WHOLE':code='JL-3＋JL-1（基本等价）'
 if rid=='M2-2017-Q01-WHOLE':code='JL-6＋JL-1（第1天整块等价）'
 r['why']=code+'。'+r['why'];r['methodNames']=[code]+r['methodNames']
 for k in ['typeFramework','effectiveAnswerFramework']:
  old=r.get(k)
  if old:
   framework_map.setdefault(old,methods[t]+'：'+old);r[k]=framework_map[old]
 r['checks']=r['checks']+['按原趋向核合法性，交回本问所求；每条极限等号保留lim。']
 r['pitfalls']=r['pitfalls']+['主干表的复习卡仅在提交核答后调用，不把未教分支当已知。']
# Earliest real checkpoint: explicit whole-block equivalence with no future method.
r=rs['M2-2017-Q01-WHOLE'];r['why']='JL-6＋JL-1（第1天整块等价）。连续要点值与各侧极限匹配；右段先核分母，再把整个一减余弦对应已教结构，不拆开常数和余弦各算。'
r['firstAction']=r'先由右段$x>0$及$ax\ne0$得$a\ne0$，列$f(0)$与左、右极限；右侧对应$u=\sqrt{x}\to0^+$的整体$1-\cos u$。'
r['steps']=[r'右段须$a\ne0$；点值$f(0)=b$，$\lim_{x\to0^-}f(x)=b$。',r'由第1天已教的整体等价$1-\cos u\sim\frac{u^2}{2}$，取$u=\sqrt{x}\to0^+$，得$1-\cos\sqrt{x}\sim\frac{x}{2}$。',r'在$a\ne0$、$x>0$下，$\lim_{x\to0^+}\frac{1-\cos\sqrt{x}}{ax}=\lim_{x\to0^+}\frac{x/2}{ax}=\frac{1}{2a}$。',r'连续要求$b=\frac{1}{2a}=f(0)$，故$ab=\frac12$，选A。',r'代回$ab=\frac12$核$a\ne0$，点值、左极限、右极限三者一致；不使用尚未首教的展开或洛必达。']
r['conditions']=[r'$a\ne0$在首次使用右段分式前推出；约分时还须$x>0$。',r'$u=\sqrt{x}\to0^+$；只替换完整的$1-\cos u$，第1天已教的局部等价足够。']
# Strengthen the full written proof on the two protected cancellation problems without adding methods.
r=rs['M2-2021-Q17-WHOLE'];r['why']='JL-1。两项分别发散，先通分才能看清差的低阶抵消；分母主阶决定分子须保留到二阶。'
r['conditions']=[r'$x\to0$两侧；在足够小去心邻域$e^x-1$、$\sin x$非零。',r'由$|e^{t^2}-1|\le Ct^2$在$0$与$x$之间积分，得$\int_0^xe^{t^2}\,dt=x+O(|x|^3)$，负$x$按区间方向取绝对误差。']
r['steps']=[r'原式通分为$\frac{\sin x[1+\int_0^xe^{t^2}\,dt]-(e^x-1)}{(e^x-1)\sin x}$；原去心分母非零。',r'用$\int_0^xe^{t^2}dt=x+O(|x|^3)$、$\sin x=x+O(|x|^3)$及$e^x-1=x+\frac{x^2}{2}+O(|x|^3)$，分子为$\frac{x^2}{2}+O(|x|^3)$。',r'分母与$x^2$等价；余项除以$x^2$趋0，故原两侧极限为$\frac12$。核不能把两个发散项分别取限或逐项粗略等价相减。']
r=rs['M2-2026-Q12-WHOLE'];r['conditions']=[r'$x\to0$两侧，取足够小邻域$x>-1$；去心时$x\sin x\ne0$。',r'先通分；分母二阶，分子必须保留抵消后的二阶项及高阶余项。']
r=rs['M2-2022-Q01-WHOLE'];r['conditions']=[r'$\alpha,\beta$同一趋向均趋0且去心邻域非零，各商与倒数才合法。',r'平方只控制比值的平方，不能无条件恢复比值符号；反例须同时保留非零与无穷小。']
r=rs['M2-2022-Q06-WHOLE'];r['conditions']=[r'$x_n\in[-\frac\pi2,\frac\pi2]$，故$\cos x_n\in[0,1]$。',r'$\sin$在$[0,1]$上单射，其像$[0,\sin1]$上的$\arcsin$连续；恢复$\cos x_n$不能再恢复$x_n$正负。']
r=rs['M2-2022-Q11-WHOLE'];r['conditions']=[r'底数$\frac{1+e^x}{2}>0$；足够小去心邻域内$\sin x$及$\cos x$均非零，$\cot x$和转成的商合法。',r'$u=\frac{e^x-1}{2}\to0$且$1+u>0$；求对数极限后用指数连续性还原，两侧都须成立。']
r=rs['M2-2018-Q21-WHOLE'];r['steps'][0]=r'对任意$x>0$，$1<e^t<e^x$在$0<t<x$上成立，积分得$x<e^x-1<xe^x$；除正数$x$得$1<\frac{e^x-1}{x}<e^x$。'
# Source-to-effective content synchronization by existing keys, with historic witnesses deliberately immutable.
replacement={}
for rid,old in olds.items():
 new=rs[rid]
 for k in ['why','firstAction','typeFramework','effectiveAnswerFramework']:
  if old.get(k) and new.get(k)!=old[k]:replacement[old[k]]=new[k]
replacement.update(framework_map)
# Build exact list replacements separately so repeated conditions in other chapters cannot change.
listmap={}
for rid,old in olds.items():
 for k in ['steps','conditions','checks','pitfalls','methodNames']:
  listmap[(rid,k)]=rs[rid][k]
reserved={'completeWitness','originalRange','originalScopeTextCandidate','sharedConditionsCandidate','fullParentStemSnapshot','verifiedStem','originalText','stem','options','legacyClassificationBackupOnly','historicalDecisionEvidence','historicalBodyReferences','candidateFullReferences','routeSource','sourceEvidence','N2ReviewSource'}
frameworkkeys={'framework','typeFramework','effectiveAnswerFramework','rangeSpecificFramework'}
def transform(x,rid=None,tid=None,key=None):
 if isinstance(x,dict):
  rr=x.get('rangeId',x.get('id',rid));rr=rr if rr in rs else rid
  tt=x.get('typeId',tid)
  # A new explicit type/range stops inherited ownership, including public supports in other chapters.
  if ('rangeId'in x or ('id'in x and isinstance(x['id'],str) and x['id'].startswith('M2-'))) and x.get('rangeId',x.get('id')) not in rs:rr=None
  for k,v in list(x.items()):
   if k in reserved:continue
   if rr in rs and k in ['steps','preparedSteps'] and isinstance(v,list):x[k]=copy.deepcopy(rs[rr]['steps']);continue
   if rr in rs and k in ['conditions','checks','teacherOnlyChecks','pitfalls','methodNames'] and isinstance(v,list):x[k]=copy.deepcopy(rs[rr]['checks' if k=='teacherOnlyChecks' else k]);continue
   if rr in rs and k in ['firstAction','actualFirstAction','specificStart'] and isinstance(v,str):x[k]=rs[rr]['firstAction'];continue
   if rr in rs and k in ['why','selectionEvidence'] and isinstance(v,str):x[k]=rs[rr]['why'];continue
   if rr in rs and k=='firstLineEvidence' and isinstance(v,str):x[k]=rs[rr]['firstAction'];continue
   if rr in rs and k in frameworkkeys and isinstance(v,str):x[k]=rs[rr].get('effectiveAnswerFramework',v);continue
   if k=='framework' and tt in targets and isinstance(v,str):x[k]=framework_map.get(v,v)
   elif isinstance(v,str):
    if v in replacement:x[k]=replacement[v]
   else:transform(v,rr,tt,k)
  # Match failure routing and public support locations to headings that now actually exist.
  if rr in rs and ('section' in x) and (any(k in x for k in ['teacherText','teacherAnswer','answer','source','sourcePath']) or key in ['failure','failureReturn','ordinaryFailureReturn']):
   x['section']='主干定位与核答后复习卡；参考推导与答卷依据（教师使用）'
  if rr in rs and 'solutionEvidence'in x and isinstance(x['solutionEvidence'],dict):
   x['solutionEvidence']['steps']=copy.deepcopy(rs[rr]['steps']);x['solutionEvidence']['checks']=copy.deepcopy(rs[rr]['checks'])
 elif isinstance(x,list):
  for z in x:transform(z,rid,tid,key)
# Every current method-bearing consumer; no event ledger, original questions, records or SHA fields.
files=['资料/教学备课母本/逐题教师备课.json','资料/教学备课母本/有效备课修订.json','资料/教学备课母本/同型训练索引.json','方案/覆盖与容量/题型母题逐日分配.json','资料/教学备课母本/N1训练与补救/训练执行索引.json','资料/教学备课母本/N1训练与补救/S2训练任务.json','资料/数据/方法与组合总表.json']
for rel in files:
 path=b/rel;d=teach if rel.endswith('/逐题教师备课.json') else load(path)
 if rel.endswith('/有效备课修订.json'):
  for rid,r in rs.items():
   eff=d['ranges'].setdefault(rid,{})
   for k in ['why','firstAction','conditions','steps','checks','pitfalls','methodNames','typeFramework','effectiveAnswerFramework']:eff[k]=copy.deepcopy(r[k])
   eff['basis']='K5极限与连续逐题复审：本题主法与已教前置一致；原题、原问、保护、日序及分钟保持。'
 transform(d)
 if rel.endswith('/S2训练任务.json'):
  actions={
   'L02':['完整阅读原问与选项','确认同一趋向和分母合法','组合抵消项，保留足够阶与余项','依定义比较候选幂的比值','按原所求交齐结果与依据','提交后核答，核余项与同阶比值'],
   'L03':['完整阅读原问、初值和两条递推','核正弦不等式的区间与依据','归纳第一列的正性和递减','由单调有界确认存在，再排除非零固定点','由第二列递推取得趋零的几何界','明确比较对象并定义正比值','按递推写比值的下一项倍率','用已证趋零计算倍率极限','在尾部建立固定小于1的上界','几何夹逼证明指定比值趋零','按比值方向判断高阶者','提交后核答并回查全部前提'],
   'L05':['完整阅读原问与趋向','核底数局部正性，定义当前幂并取对数','按抵消结构保留所需有限展开精度','合并首项并核余项除目标幂趋零','求对数表达式极限','由指数连续性还原原所求','提交后核答并核内层系数'],
   'L06':['完整阅读原问和目标幂极限','核底数正性并转成对数条件','消低阶后匹配剩余系数','代回核正性和原幂极限','提交后核答并回查原所求'],
   'L07':['完整阅读原问及已知收敛条件','由已知收敛设有限极限并核外函数连续','给否定项构造合条件的常列反例','对必然项排除正的非零候选','利用奇性核负值并检查零','交回原命题及选项','提交后核答并核反例前提'],
   'L09':['完整阅读原问及非零、发散条件','对候选变换按假设有限收敛建立逆向问题','解正根并核连续逆在全部实值成立','用逆否覆盖全部发散数列','为其他变换构造合条件的振荡反例','核每个反例的非零和变换值','提交后核答并核没有把发散窄化成无穷'],
   'L16':['完整阅读原问、初值和递推','积分比较建立当前正输入的双边界','取对数并归纳正性、递减及下界','由单调有界确认收敛并在原式取极限','分零和正候选，以严格不等式排除正根','提交后核答并核完整收敛证明'],
   'C02':['完整阅读原函数和所问间断类别','从定义域和各因子找全候选点','将合法正底幂写成指数形式','分别核第一个候选点的左右极限','分别核第二个候选点的左右极限','分别核第三个候选点的左右极限','按有限性分类后交原所求数量','提交后核答并回查没有漏点漏侧']}
  for task in d['tasks']:
   t=task.get('typeId')
   if t in actions:
    assert len(actions[t])==len(task['minuteBreakdown']),(t,len(actions[t]),len(task['minuteBreakdown']))
    for row,act in zip(task['minuteBreakdown'],actions[t]):row['action']=act
   # Budget-only rows carry no stale stage references; preserve their action and every numeric minute.
 save(path,d)
# Each teacher page receives an actual usable location referenced by failures and review cards.
for rid,r in rs.items():
 p=next(p for p in teach['parents'] if any(x['id']==rid for x in p['ranges']))
 path=b/('资料/教学备课母本/教师专用预留题/' if p['protected'] else '资料/教学备课母本/逐题备课/')/(p['parentId']+'.md')
 text=read(path);old=olds[rid]
 text=text.replace('选择理由：'+old['why'],'选择理由：'+r['why']).replace('第一笔及其目的：'+old['firstAction'],'第一笔及其目的：'+r['firstAction'])
 text=re.sub(r'(条件用途：)[^\n]*',lambda m:m[1]+'；'.join(r['conditions']),text,count=1)
 mark='### 参考推导与答卷依据（教师使用）';tail='本题不可省的依据与输出：'
 if mark in text and tail in text:
  i=text.index(mark)+len(mark);j=text.index(tail,i);text=text[:i]+'\n\n'+'\n\n'.join(str(k)+'. '+v for k,v in enumerate(r['steps'],1))+'\n\n'+text[j:]
 for k in ['typeFramework','effectiveAnswerFramework']:
  if old.get(k):text=text.replace(old[k],r[k])
 # Replace the original check line, keeping the delivery and timing sections.
 text=re.sub(r'^检查：[^\n]*',lambda m:'检查：'+'；'.join(r['checks']),text,flags=re.M)
 card=methods[r['typeId']]
 block='''\n## 主干定位与核答后复习卡\n\n'''+r['why']+'\n\n本题实际起笔：'+r['firstAction']+'\n\n本题主线：'+r['effectiveAnswerFramework']+'\n\n信号：'+gm[r['typeId']]['name']+'。\n步骤：按上列本题主线执行，不把同型候选工具全用一遍。\n验算：'+'；'.join(r['checks'])+'\n易错：极限等号保留lim；遇复合先写里层；核原趋向、分母和最后所求。\n\n在原问实际提交核答后，参照[极限与连续主干表](../主干方法/极限与连续.md)的'+card+'复习卡；只唤回实际已教分支，不追加固定分钟。保护原问只在原释放与提交后用本教师页。\n'
 text=text.rstrip()+'\n'+block
 write(path,text)
# Markdown projections: replace exact current frameworks and starts, then place references inside the matching type section.
for rel in ['资料/教学备课母本/同型训练索引.md','方案/覆盖与容量/题型母题逐日分配.md']:
 path=b/rel;text=read(path)
 for old,new in replacement.items():text=text.replace(old,new)
 # Existing headings vary; attach once immediately after each type heading.
 for t in sorted(targets):
  pattern=r'(^#{2,4} '+re.escape(t)+r'[^\n]*\n)'
  link='\n主干方法：'+methods[t]+'；教师核答后复习卡见 `资料/教学备课母本/主干方法/极限与连续.md`。原问、前置、保护与预算按下表，未教分支不提前使用。\n'
  text,n=re.subn(pattern,lambda m:m[1]+link,text,count=1,flags=re.M)
  assert n==1,(rel,t)
 write(path,text)
# Add teacher-only method links to the current retest answers for this chapter, keeping all clean questions intact.
for path in (b/'资料/教学备课母本/N1训练与补救/复验核答').glob('*.md'):
 text=read(path);matches=[rid for rid in rs if rid in text]
 if not matches:continue
 for rid in matches:
  old=olds[rid];r=rs[rid]
  for k in ['why','firstAction','typeFramework','effectiveAnswerFramework']:
   if old.get(k):text=text.replace(old[k],r[k])
  start=text.find('## '+rid)
  if start<0:continue
  endpos=text.find('\n## ',start+4);endpos=len(text) if endpos<0 else endpos
  note='\n本范围核答后复习：'+r['methodNames'][0]+'。'+r['effectiveAnswerFramework']+'；验算：'+'；'.join(r['checks'])+'只在实际已教范围内唤回，不把局部检验记作完整保持。\n'
  if rid=='M2-2017-Q01-WHOLE':
   note+='\n本问规范核答：\n\n'+'\n\n'.join(str(k)+'. '+v for k,v in enumerate(r['steps'],1))+'\n\n本问只复验第1天已教的整块等价与连续对照；不要求一般展开或洛必达。\n'
  text=text[:endpos]+note+text[endpos:]
 write(path,text)
# Method directory links and the conflicting LH policy are current, not historical witnesses.
path=b/'资料/教学备课母本/概念与方法/方法选择与边界.md';text=read(path)
for method,codes in {'M-EQ':'JL-1','M-TAY':'JL-1','M-POW':'JL-3','M-CONT':'JL-6','M-DISC':'JL-6','M-SEQ':'JL-5（夹逼另接JL-4）','M-SEQ-COMP':'JL-5','M-SEQ-REC':'JL-5＋JL-4','M-LH':'JL-2'}.items():
 pat=r'(^## '+method+r' [^\n]*\n)';text,n=re.subn(pat,lambda m:m[1]+'\n本条在主干方法表中的位置：[极限与连续](../主干方法/极限与连续.md) '+codes+'。先核已教分支和原题条件，提交核答后使用对应复习卡。\n',text,count=1,flags=re.M);assert n==1
text=text.replace('教学口径：syllabus-required-method-optional-per-question。洛必达是本地考纲明确要求，不能因为2019Q09基本极限更短而删去其教学；该题具体主线不必强制使用洛必达。','教学口径：洛必达按考纲必教，逐题仍核是否最稳且有前置。2019Q09紧接完整首教，用一次洛必达作本题现行主线；其他题不强制套用。')
text=text.replace('本轮补备课对应，不修改历史分类：上述补充题支持本方法的相应动作。M-LH在2019Q9仅为合法取对数后的0/0商备选，基本极限主线更短；不得把备选说成必选或原题另编号小问。','本题现行有效路线：2019Q09在正底幂取对数后得到零比零商，核去心可导、分母导数非零及导数比极限，再用一次洛必达并指数还原。基本极限保作核验，不倒灌覆盖既有首教出口；2016Q15发生四阶抵消且在洛必达首教之前，仍用有限展开。')
# Existing YJ-6 entry owns the integration method; add only a cross-reference.
text=text.replace('## M-ICOMP 积分比较与估计\n','## M-ICOMP 积分比较与估计\n\n极限章JL-4复用本条与YJ-6的同一保序、同限原理：权重非负、积分方向、正除数和全区间界均先核；本条既有主挂与已验正文继续使用。\n',1)
write(path,text)
# Concept scripts: retain all exact T3 markers, demonstrations and handoff stops.
for rel,heading,note in [
 ('资料/教学备课母本/概念与方法/极限比值与等价替换入口.md','## 交流后收口并接原题','\n教师主干定位：本包联通JL-1一般比值、JL-3正底对数入口、JL-4夹逼和JL-5存在性。第一接手后核比值方向，第二接手后核内变量与整块替换；核答后用主干表对应复习卡，不提前讲第12天有限展开或洛必达。\n'),
 ('资料/教学备课母本/概念与方法/洛必达合法使用与未定式转商.md',None,'\n## 主干定位与核答后复习\n\n本包落实JL-2，继续保留原25分钟概念与紧接2019Q09的10分钟原问。该题核正底取对数后用一次洛必达作主线；基本极限仅核验。信号→同侧未定商与全部条件→分别求导→原商→原幂，检查复合内层、外系数及lim。只在本包接手或原问实际提交后用复习卡，不提前投给第2天连续复验。\n'),
 ('资料/教学备课母本/概念与方法/有限泰勒与抵消精度.md',None,'\n## 主干定位与核答后复习\n\n本包接通JL-1的有限展开分支。相减先组合，分母阶与低阶抵消决定保留精度；余项除目标分母须趋0，参数求出还要代回核充分性。第12天本包之前只使用已经教过的局部等价，不把展开倒放到第1/2天。核答后按“信号→首项及余项→比值或系数→原所求→验算”唤回，原接手与分钟保持。\n'),
 ('资料/教学备课母本/M1概念实做/一元-D13-连续间断与根.md','## 教师核答与失败返回','\n教师主干定位：JL-6。实际提交后逐点列点值、左极限、右极限三列，再核有限性与是否等于点值；核答后复习卡顺序为“全候选→三列→分类→原所求”。闭区间有界、最值与介值继续保留本稿条件、图、演示和接手，后续求最值/证明唯一性接一元性质章，不在本章新造平行方法。\n')]:
 path=b/rel;text=read(path)
 if heading:assert heading in text;text=text.replace(heading,heading+'\n'+note,1)
 else:text=text.rstrip()+'\n'+note
 write(path,text)
# Day script references live inside the actual event, so retrieval includes the intended method and timing boundary.
for day in range(2,31):
 path=b/f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md'
 if not path.exists():path=b/f'资料/教学备课母本/逐日实施稿/第{day}天.md'
 if not path.exists():continue
 text=read(path)
 for old,new in replacement.items():text=text.replace(old,new)
 # Attach only to chapter events or teacher retest notes; protect independent paper sections.
 if day==2:
  pat=r'(^## [^\n]*D02-retest-02[^\n]*\n)'
  note='\n教师核答后按JL-6＋JL-1的第1天局部范围：先核$a\\ne0$，列点值与左右极限，令$u=\\sqrt{x}\\to0^+$，仅用已教的完整$1-\\cos u$等价。核答、规范答卷与复习卡同源；不提前使用展开或洛必达。原18分钟内处理反馈，未答仍按真实停点记录。\n'
  text,n=re.subn(pat,lambda m:m[1]+note,text,count=1,flags=re.M);assert n==1,('day2',path)
 elif day in [11,12]:
  pat=r'(^## [^\n]*(?:D12-concept-01|D12-concept-02|D12-concept-03|D13-concept-01)[^\n]*\n)'
  text=re.sub(pat,lambda m:m[1]+'\n本包主干与复习卡取《极限与连续主干方法表》；只在当前接手提交核答后唤回实际教过的分支。一般比值、有限展开、洛必达、间断分类分别按本日先后接通，不把目录标签当已教，不另加固定分钟。\n',text,flags=re.M)
 if text!=read(path):write(path,text)
# Method coverage metadata points to the table without revising historic associations or schedule facts.
path=b/'资料/教学备课母本/概念与方法/方法覆盖对应.json';d=load(path)
for m in d['methods']:
 mid=m['methodId'];codes={'M-EQ':['JL-1'],'M-TAY':['JL-1'],'M-POW':['JL-3'],'M-CONT':['JL-6'],'M-DISC':['JL-6'],'M-SEQ':['JL-5','JL-4'],'M-SEQ-COMP':['JL-5'],'M-SEQ-REC':['JL-5','JL-4'],'M-LH':['JL-2']}.get(mid)
 if codes:m['trunkMethodSource']='资料/教学备课母本/主干方法/极限与连续.md';m['trunkMethodIds']=codes
 if mid=='M-LH':m['effectiveRouteBoundary']='第12天概念首教后，2019Q09用合法取对数加一次洛必达主线并指数还原；基本极限仅核验。其他题按逐题有效路线，不向第1/2天倒灌。'
save(path,d)
Path('/tmp/K5-limits-changed.json').write_text(json.dumps(sorted(set(changed)),ensure_ascii=False,indent=2)+'\n')
print('changed',len(set(changed)));print('\n'.join(sorted(set(changed))))
