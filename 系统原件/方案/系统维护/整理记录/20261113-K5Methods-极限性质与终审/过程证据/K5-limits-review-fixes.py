from pathlib import Path
exec(Path('/tmp/K5-limits-implement.py').read_text().split("a=load(root/")[0])
p=root/'进度/方法体系工作/极限与连续.json';a=load(p)
for t in a['题型']:
 if t['typeId']=='L13':t['小题主法']='YJ-6主挂；JL-4同原理支持';t['理由']='复用已验积分章主挂与消费者，不改主法、不夺主挂。'
 if t['typeId']=='L14':t['大题主法']='YJ-6主挂；JL-4同原理支持';t['题型名']='含参积分的估计极限'
for r in a['覆盖细表']:
 if r['rangeId']=='M2-2016-Q15-WHOLE':r['主法']='JL-3＋JL-1（四阶展开；首教前不挂JL-2）'
 if r['rangeId']=='M2-2019-Q09-WHOLE':r['主法']='JL-3＋JL-2（一次洛必达，首教后的既有出口）'
 if r['rangeId']=='M2-2022-Q11-WHOLE':r['主法']='JL-3＋JL-1（基本等价）'
for m in a['主干方法']:
 if m['代号']=='JL-2':m['逐题前置边界']='本章现行可执行洛必达主线为2019Q09；2016Q15在首教之前只用JL-1四阶展开，不列JL-2执行支持。将来已实际完成前置后才可另作可选验算，不改变原首教路线。'
for f in a['需改文件']:
 if 'L14'in f['改什么']or 'M2-2017-Q15'in f['位置']:
  f['改什么']='核复用既有YJ-6直接夹逼及消费者不回退；K4b已完成，本次不重做主法，不重复释放省时。'
 if f['路径'].endswith('主干方法/题型挂靠.json'):f['位置']='十三个缺失主挂；其余七型复用原挂靠';f['改什么']='新增L01—L09、L15、L16、C01、C02十三主挂；L10—L14/C03/C04保既有YJ/YD/DI主挂。'
save(p,a)
p=root/'进度/方法体系工作/极限与连续.md';s=read(p)
s=s.replace('|JL-4|不改主法|现行有效主线正确、前置可接、步骤通用；只补主干挂靠、固定验算及复习卡，不为减少名目改坏已有正文。|','|YJ-6主挂；JL-4支持|复用|保留已验积分主挂与消费者，不再改主法。|')
s=s.replace('主挂/支持覆盖3范围；非保护：M2-2016-Q15-WHOLE、M2-2019-Q09-WHOLE。覆盖可重叠，不据之重复计题或授掌握。','现行可执行洛必达主线仅M2-2019-Q09-WHOLE，位于完整首教之后。2016Q15首用更早，只有JL-1四阶展开，不列JL-2支持；完成洛必达前置以后才可另作可选验算，不能回写原首教路线。')
# Keep old candidate checklist for traceability while making each completed item explicitly a reuse check.
lines=s.splitlines()
for i,line in enumerate(lines):
 if line.startswith('|资料/教学备课母本/')and ('L14' in line or 'M2-2017-Q15' in line):
  cells=line.split('|');cells[3]='核复用既有YJ-6直接夹逼及消费者不回退；K4b已完成，本次不重做主法或重复计省时。';lines[i]='|'.join(cells)
s='\n'.join(lines)+'\n';s=s.replace('|新章20个类型|','|十三缺失主挂；七型复用|');write(p,s)
# Disambiguate each L05 executable route, not just its group-level candidate framework.
frameworks={
'M2-2016-Q15-WHOLE':'JL-3＋JL-1（四阶展开）：核方向与局部正性→定义正底幂并取对数→保四阶与余项、合并相消项→用已教对数比值求极限→指数还原并核原所求',
'M2-2019-Q09-WHOLE':'JL-3＋JL-2（一次洛必达）：核方向与底数局部正性→定义幂并取对数→核零比零、去心可导与分母导数非零→一次分别求导求导数比极限→指数还原并核原所求',
'M2-2022-Q11-WHOLE':'JL-3＋JL-1（基本等价）：核正底与去心定义域→定义幂并取对数、化成商→对应已教基本比值并核内变量趋零→求对数极限→指数还原并核两侧'}
p=b/'资料/教学备课母本/逐题教师备课.json';teach=load(p);rs={r['id']:r for pp in teach['parents']for r in pp['ranges']if r['id']in frameworks};oldf={rid:r['effectiveAnswerFramework']for rid,r in rs.items()}
for rid,r in rs.items():r['typeFramework']=r['effectiveAnswerFramework']=frameworks[rid]
save(p,teach)
reserved={'completeWitness','originalRange','originalScopeTextCandidate','sharedConditionsCandidate','fullParentStemSnapshot','verifiedStem','originalText','stem','options','legacyClassificationBackupOnly','historicalDecisionEvidence','historicalBodyReferences','candidateFullReferences','routeSource','sourceEvidence'}
for rel in ['资料/教学备课母本/有效备课修订.json','资料/教学备课母本/同型训练索引.json','方案/覆盖与容量/题型母题逐日分配.json','资料/教学备课母本/N1训练与补救/训练执行索引.json','资料/教学备课母本/N1训练与补救/S2训练任务.json']:
 p=b/rel;d=load(p)
 def walk(x,rid=None):
  if isinstance(x,dict):
   direct=x.get('rangeId',x.get('id'))
   if isinstance(direct,str)and direct.startswith('M2-'):rid=direct if direct in frameworks else None
   for k in ['teacherText','source','answer','teacherAnswer']:
    q=x.get(k)
    if isinstance(q,str)and q.endswith('.md')and Path(q).stem+'-WHOLE'in frameworks:rid=Path(q).stem+'-WHOLE'
   for k,v in x.items():
    if k in reserved:continue
    if k in ['framework','typeFramework','effectiveAnswerFramework','rangeSpecificFramework']and rid in frameworks:x[k]=frameworks[rid]
    else:walk(v,rid)
  elif isinstance(x,list):
   for z in x:walk(z,rid)
 walk(d)
 if rel.endswith('有效备课修订.json'):
  for rid,f in frameworks.items():d['ranges'][rid]['typeFramework']=d['ranges'][rid]['effectiveAnswerFramework']=f
 save(p,d)
for rid,f in frameworks.items():
 protected=rid.startswith('M2-2022-');p=b/('资料/教学备课母本/教师专用预留题/'if protected else '资料/教学备课母本/逐题备课/')/(rid.removesuffix('-WHOLE')+'.md');s=read(p).replace(oldf[rid],f);write(p,s)
# Any retest page carrying this exact range gets only that member's framework.
for p in (b/'资料/教学备课母本/N1训练与补救/复验核答').glob('*.md'):
 s=read(p)
 for rid,f in frameworks.items():
  if rid in s:s=s.replace(oldf[rid],f)
 write(p,s)
print('fixed',len(changed))
