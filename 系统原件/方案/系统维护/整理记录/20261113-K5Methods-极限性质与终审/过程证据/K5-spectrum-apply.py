from pathlib import Path
import json,copy
w=Path('/workspace/math2-k4b-release');p=w/'系统原件/方案/覆盖与容量/题型母题逐日分配.json';raw=p.read_bytes();d=json.loads(raw.decode('utf-8-sig'));s=json.loads((w/'系统原件/资料/教学备课母本/同型训练索引.json').read_text(encoding='utf-8-sig'))
ids={'M2-2017-Q08-WHOLE','M2-2018-Q07-WHOLE','M2-2025-Q22-P02'};fields=['why','firstAction','conditions','methodNames','typeFramework','effectiveAnswerFramework','rangeSpecificFramework'];patches=[]
def apply(a,b,ptr,keys):
 assert a['rangeId']==b['rangeId']
 for k in keys:
  if k in b and a.get(k)!=b[k]:
   patches.append({'file':str(p.relative_to(w)),'pointer':ptr+'/'+k,'rangeId':a['rangeId'],'old':copy.deepcopy(a.get(k)),'new':copy.deepcopy(b[k])});a[k]=copy.deepcopy(b[k])
sm={r['rangeId']:r for r in s['ranges']}
for i,r in enumerate(d['ranges']):
 if r['rangeId'] in ids:apply(r,sm[r['rangeId']],f'/ranges/{i}',fields)
sg={g['typeId']:g for g in s['groups']}
for i,g in enumerate(d['types']):
 if 'N1ExecutionPlan' not in g:continue
 src={r['rangeId']:r for r in sg[g['typeId']]['N1ExecutionPlan']['sequence']}
 for j,r in enumerate(g['N1ExecutionPlan']['sequence']):
  if r.get('rangeId') in ids:apply(r,src[r['rangeId']],f'/types/{i}/N1ExecutionPlan/sequence/{j}',fields)
# 已验公开支持的实际动作也与同一rangeId的当前有效稿对齐。
g=d['types'][172];ss=sg[g['typeId']]['N1ExecutionPlan']['protectedPacket']['publicSupports'];arr=g['N1ExecutionPlan']['protectedPacket']['publicSupports']
source={r['rangeId']:r for r in ss};assert arr[0]['rangeId']=='M2-2023-Q22-P02'
apply(arr[0],source[arr[0]['rangeId']],'/types/172/N1ExecutionPlan/protectedPacket/publicSupports/0',['actualFirstAction','preparedSteps'])
Path('/tmp/K5-spectrum-allocation-before.json').write_bytes(raw);nl='\r\n' if b'\r\n' in raw else '\n';p.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'')+(json.dumps(d,ensure_ascii=False,indent=2)+'\n').replace('\n',nl).encode())
Path('/tmp/K5-spectrum-allocation-fix.json').write_text(json.dumps({'reason':'实际分配索引三范围及一公开支持遗留旧主法，按同一范围既有已验当前源联动','patches':patches,'notLearningEvidence':True},ensure_ascii=False,indent=2)+'\n');print('谱章分配精确联动',len(patches))
