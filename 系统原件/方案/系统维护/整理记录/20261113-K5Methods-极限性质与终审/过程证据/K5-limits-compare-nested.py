import runpy,json,collections
from pathlib import Path
root=Path('/workspace/math2-k4b-release');out=Path('/tmp/K5-limits-final-audit');read=lambda p:json.loads((root/p).read_text(encoding='utf-8-sig'))
choice=read('进度/方法体系工作/极限与连续.json');ids={r['rangeId'] for r in choice['覆盖细表']}
ps=read('系统原件/资料/教学备课母本/逐题教师备课.json')['parents'];canon={r['id']:r for p in ps for r in p['ranges'] if r['id'] in ids}
files=json.load(open('/tmp/K5-limits-files.json'))
fields={'firstAction':'firstAction','actualFirstAction':'firstAction','specificStart':'firstAction','conditions':'conditions','checks':'checks','teacherOnlyChecks':'checks','steps':'steps','preparedSteps':'steps','requiredOutputs':'demand','completeRequiredOutputs':'demand','typeFramework':'effectiveAnswerFramework','effectiveAnswerFramework':'effectiveAnswerFramework','rangeSpecificFramework':'effectiveAnswerFramework'}
mis=collections.defaultdict(list);count=collections.Counter();breakdown=[];supports=[]
def walk(x,path,scope=None):
 if isinstance(x,dict):
  if x.get('rangeId',x.get('id')) in ids:scope=x.get('rangeId',x.get('id'))
  for k in x:
   if k in ids:walk(x[k],path+'/'+k,k)
  if scope in ids:
   c=canon[scope]
   for k,z in fields.items():
    if k in x and z in c:
     count[k]+=1
     if x[k]!=c[z]:mis[(scope,k,json.dumps(x[k],ensure_ascii=False),json.dumps(c[z],ensure_ascii=False))].append(path+'/'+k)
   if 'minuteBreakdown' in x:breakdown.append([scope,path,x['minuteBreakdown']])
   if 'publicSupports' in x:supports.append([scope,path,x['publicSupports']])
  for k,v in x.items():
   if k not in ids:walk(v,path+'/'+k,scope)
 elif isinstance(x,list):
  for i,v in enumerate(x):walk(v,path+f'/{i}',scope)
for p in files:
 if p.endswith('.json'):walk(read(p),p)
with (out/'mismatches.txt').open('w') as f:
 for (rid,k,actual,expected),paths in mis.items():f.write(f'{rid} {k} ({len(paths)}处) {paths[0]}\n实际:{actual}\n教师基准:{expected}\n')
(out/'minuteBreakdown.json').write_text(json.dumps(breakdown,ensure_ascii=False,indent=2))
(out/'supports.json').write_text(json.dumps(supports,ensure_ascii=False,indent=2))
print('compared',dict(count));print('unique mismatch',len(mis),'occurrences',sum(map(len,mis.values())));print('breakdown',len(breakdown),'supports',len(supports))
