from pathlib import Path
exec(Path('/tmp/K5-limits-implement.py').read_text().split("a=load(root/")[0])
targets={f'L{i:02d}' for i in range(1,10)}|{'L15','L16','C01','C02'}
new=load(b/'资料/教学备课母本/逐题教师备课.json');old=load(back/'系统原件/资料/教学备课母本/逐题教师备课.json');rs={r['id']:r for p in new['parents'] for r in p['ranges'] if r.get('typeId')in targets};olds={r['id']:r for p in old['parents'] for r in p['ranges'] if r.get('typeId')in targets}
replacement={}
for rid,r in rs.items():
 for k in ['why','firstAction','typeFramework','effectiveAnswerFramework']:
  if olds[rid].get(k) and r[k]!=olds[rid][k]:replacement[olds[rid][k]]=r[k]
for day in range(2,31):
 path=b/f'资料/教学备课母本/逐日实施稿/第{day:02d}天.md'
 if not path.exists():continue
 text=read(path)
 for k,v in replacement.items():text=text.replace(k,v)
 if day==2:
  pat=r'(^### D02-retest-02[^\n]*\n)'
  note='\n教师核答后按JL-6＋JL-1的第1天局部范围：先核$a\\ne0$，列点值与左右极限，令$u=\\sqrt{x}\\to0^+$，仅用已教的完整$1-\\cos u$等价。核答、规范答卷与复习卡同源；不提前使用展开或洛必达。原18分钟内处理反馈，实际提交状态仍只读真实记录。\n'
  text,n=re.subn(pat,lambda m:m[1]+note,text,count=1,flags=re.M);assert n==1
 elif day in [11,12]:
  pat=r'(^### (?:D12-concept-01|D12-concept-02|D12-concept-03|D13-concept-01)[^\n]*\n)'
  text=re.sub(pat,lambda m:m[1]+'\n本包主干与复习卡取《极限与连续主干方法表》；只在当前接手提交核答后唤回实际教过的分支。一般比值、有限展开、洛必达、间断分类分别按本日先后接通，不把目录标签当已教，不另加固定分钟。\n',text,flags=re.M)
 write(path,text)
path=b/'资料/教学备课母本/概念与方法/方法覆盖对应.json';d=load(path)
for m in d['methods']:
 mid=m['methodId'];codes={'M-EQ':['JL-1'],'M-TAY':['JL-1'],'M-POW':['JL-3'],'M-CONT':['JL-6'],'M-DISC':['JL-6'],'M-SEQ':['JL-5','JL-4'],'M-SEQ-COMP':['JL-5'],'M-SEQ-REC':['JL-5','JL-4'],'M-LH':['JL-2']}.get(mid)
 if codes:m['trunkMethodSource']='资料/教学备课母本/主干方法/极限与连续.md';m['trunkMethodIds']=codes
 if mid=='M-LH':m['effectiveRouteBoundary']='第12天概念首教后，2019Q09用合法取对数加一次洛必达主线并指数还原；基本极限仅核验。其他题按逐题有效路线，不向第1/2天倒灌。'
save(path,d)
# Only these five syllabus entries are in this worker's ownership.
local={
'S06-03':'仅2017Q01这一对象：在a≠0、x>0下整块等价后约分，商化为常数再取限；不是一般极限四则运算法则完整已教。',
'S06-04':'仅2017Q01这一对象：识别分子分母都趋0而不能直接定商，借x/x例说明还需看比例；不表示所有未定式转化已教。',
'S10-01':'仅2017Q01这一对象：沿x→0⁺先由√x→0再到cos√x→1，并处理1−cos√x与ax的趋向；不是连续函数一般四则与复合封闭性质完整已教。',
'S10-02':'仅2017Q01这一对象：核√x在右侧合法、余弦在内变量0处的趋近行为和常数段；不是初等函数全部定义区间连续性完整已教。'}
source='资料/教学备课母本/首课与前五天/2017Q01-完整认可讲解与答卷框架.md'
full={'S06-03':('D12-concept-01',11,'资料/教学备课母本/概念与方法/极限比值与等价替换入口.md','一般有限极限的和差积商与分母非零条件，结合接手完成运算合法性核对。'), 'S06-04':('D12-concept-01',11,'资料/教学备课母本/概念与方法/极限比值与等价替换入口.md','一般未定商与比值、替换边界；第12天按有限展开和洛必达各自条件继续分流。'), 'S10-01':('D13-concept-01',12,'资料/教学备课母本/M1概念实做/一元-D13-连续间断与根.md','连续函数四则与复合的定义域和分母条件，和完整间断分类、闭区间性质分清。'), 'S10-02':('D13-concept-01',12,'资料/教学备课母本/M1概念实做/一元-D13-连续间断与根.md','初等函数在定义区间连续及全部候选异常点的系统检查。')}
path=b/'资料/教学备课母本/概念与方法/考纲子项对应.json';d=load(path)
for it in d['items']:
 sid=it['id']
 if sid not in local:continue
 ev,day,src,scope=full[sid]
 it['firstTeachingDay']=1;it['firstTeachingEvent']='D01-question-02';it['firstTeachingScope']=local[sid];it['scheduledEventId']='D01-question-02';it['plannedDays']=sorted({1,day}|({4} if sid.startswith('S10')else set()))
 it['firstTeachingOperation'].update({'eventId':'D01-question-02','eventKind':'question','source':source,'scope':local[sid],'instruction':'使用该已认可正文中的具体对象解释必要动作并完成本题；一般性质按后续深化来源执行。路径登记不是已教、独立、保持或掌握证据。'})
 scopes=[{'eventId':'D01-question-02','day':1,'source':source,'scope':local[sid],'role':'本对象局部首教'}]
 if sid.startswith('S10'):
  scopes.append({'eventId':'D03-question-07','day':4,'source':'资料/教学备课母本/首课与前五天/2016Q02-分段原函数完整讲练.md','scope':'2016Q02只在各段合法域内用多项式、对数与乘积普通求导；接点分开核点值、连续和差商。由段内可导支持连续，不以此代替第12天一般性质课。','role':'原问内必要迁用与解释'})
 scopes.append({'eventId':ev,'day':day,'source':src,'scope':scope,'role':'后续完整首教或深化'})
 it['firstTeachingScopes']=scopes
 it['teachingEvidence']='教师准备路径：首日仅本对象局部动作，后续按列明来源深化；真实是否讲完和掌握只读学习事件。'
 it['coverageState']='局部首教与后续深化来源均已登记；不是学生学习完成或掌握证据'
save(path,d)
path=b/'资料/教学备课母本/概念与方法/考纲子项概念与操作.md';text=read(path)
for sid,scope in local.items():
 action=next(it['action'] for it in d['items']if it['id']==sid);ev,day,src,deep=full[sid]
 line='- '+sid+'：'+action+'。局部首次第1天 `D01-question-02`；范围：'+scope+'来源：`'+source+'`。'
 if sid.startswith('S10'):line+='第4天 `D03-question-07` 在2016Q02完整讲练中说明段内合法求导与接点连续/差商，来源：`资料/教学备课母本/首课与前五天/2016Q02-分段原函数完整讲练.md`。'
 line+='第'+str(day)+'天 `'+ev+'` 完整首教或深化：'+deep+'来源：`'+src+'`。这些是教师准备路径，实际完成只读学习事件。'
 text,n=re.subn(r'^- '+sid+r'：[^\n]*',lambda m:line,text,count=1,flags=re.M);assert n==1
text,n=re.subn(r'(^- S02-01：[^\n]*首次)第5天',r'\1第6天',text,count=1,flags=re.M);assert n==1
write(path,text)
# Give public support copies precise sections after replacing their actual prepared steps.
for rel in ['资料/教学备课母本/同型训练索引.json','方案/覆盖与容量/题型母题逐日分配.json','资料/教学备课母本/N1训练与补救/训练执行索引.json','资料/教学备课母本/N1训练与补救/S2训练任务.json']:
 path=b/rel;d=load(path)
 def walk(x):
  if isinstance(x,dict):
   if x.get('rangeId')in rs and 'preparedSteps'in x and 'answer'in x:
    x['section']='参考推导与答卷依据（教师使用）；主干定位与核答后复习卡'
   for k,v in x.items():
    if k!='completeWitness':walk(v)
  elif isinstance(x,list):
   for y in x:walk(y)
 walk(d);save(path,d)
print('finished',len(changed));print('\n'.join(changed))
