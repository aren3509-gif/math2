from pathlib import Path
exec(Path('/tmp/K5-limits-implement.py').read_text().split("a=load(root/")[0])
targets={f'L{i:02d}' for i in range(1,10)}|{'L15','L16','C01','C02'}
d=load(b/'资料/教学备课母本/逐题教师备课.json');rs={r['id']:r for p in d['parents']for r in p['ranges']if r.get('typeId')in targets};pidmap={rid.removesuffix('-WHOLE'):rid for rid in rs}
for rel in ['资料/教学备课母本/同型训练索引.json','方案/覆盖与容量/题型母题逐日分配.json','资料/教学备课母本/N1训练与补救/训练执行索引.json','资料/教学备课母本/N1训练与补救/S2训练任务.json']:
 path=b/rel;d=load(path)
 def walk(x,rid=None,key=None):
  if isinstance(x,dict):
   direct=x.get('rangeId',x.get('id'))
   if isinstance(direct,str)and direct.startswith('M2-'):rid=direct if direct in rs else None
   for k in ['teacherText','source','answer','teacherAnswer']:
    v=x.get(k)
    if isinstance(v,str)and v.endswith('.md')and Path(v).stem in pidmap:rid=pidmap[Path(v).stem]
   if key=='ordinaryFailureReturn' and rid in rs:
    x['firstAction']=rs[rid]['firstAction'];x['conditions']=rs[rid]['conditions'];x['section']='参考推导与答卷依据（教师使用）'
   if rid in rs and 'section'in x:x['section']='参考推导与答卷依据（教师使用）'
   if rid in rs and 'preparedSteps'in x:
    assert x['preparedSteps']==rs[rid]['steps']
    x['section']='参考推导与答卷依据（教师使用）'
   for k,v in x.items():
    if k not in ['completeWitness','originalRange']:walk(v,rid,k)
  elif isinstance(x,list):
   for y in x:walk(y,rid,key)
 walk(d);save(path,d)
# Refine the next-step descriptions in the audit to be factual about the current baseline.
p=root/'进度/方法体系工作/极限与连续.json';a=load(p)
for x in a['需改文件']:
 if x['路径'].startswith('资料/教学备课母本/题型母题逐日分配'):x['路径']=x['路径'].replace('资料/教学备课母本/','方案/覆盖与容量/')
 x['改什么']=x['改什么'].replace('L14主线改统一夹逼','L14复用已验直接夹逼').replace('新章20个类型','十三个缺失主挂，七型复用原主挂')
a['审查后施工边界']='本稿保存于施工前；随后实施的是十三缺失主挂及其实际消费者。L10—L14/C03/C04未回退；最终冻结后独审、统一重绑与发布仍由主控执行。'
save(p,a)
p=root/'进度/方法体系工作/极限与连续.md';s=read(p);s=s.replace('资料/教学备课母本/题型母题逐日分配','方案/覆盖与容量/题型母题逐日分配');s=s.replace('L14主线改统一夹逼','L14复用已验直接夹逼');s=s.replace('本次未把它们当课堂曝光或学生完成证据','本次不把它们当课堂曝光或学生完成证据');write(p,s)
print('\n'.join(changed))
