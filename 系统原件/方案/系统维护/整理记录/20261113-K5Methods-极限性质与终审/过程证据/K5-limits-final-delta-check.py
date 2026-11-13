import json,re,hashlib,subprocess,collections
from pathlib import Path
r=Path('/workspace/math2-k4b-release');b=r/'系统原件';out=Path('/tmp/K5-limits-final-audit');read=lambda p:json.loads((r/p).read_text(encoding='utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();res={}
# Verify exact approved deltas, retaining the first frozen failure record.
patch=read('/tmp/K5-limits-shared-fixes.json') if False else json.load(open('/tmp/K5-limits-shared-fixes.json'))
bad=[]
for p in patch['patches']:
 z=read(p['file'])
 for k in p['pointer'].strip('/').split('/'):z=z[int(k)] if isinstance(z,list) else z[k]
 if z!=p['new']:bad.append(p['file']+'#'+p['pointer'])
res['approvedPatchLeafCount']=len(patch['patches']);res['approvedPatchNotApplied']=bad
rep=json.load(open('/tmp/K5-limits-section-repair.json'));res['proofSections']=[]
for a in rep['files']:
 raw=(r/a['path']).read_bytes();s=raw.decode('utf-8-sig');matches=list(re.finditer(r'^(#{2,6}) 参考推导与答卷依据（教师使用）\s*$',s,re.M));one=len(matches)==1;body=''
 if one:
  m=matches[0];end=re.search(r'^#{1,'+str(len(m[1]))+r'}\s',s[m.end():],re.M);body=s[m.end():m.end()+end.start() if end else None].strip()
 res['proofSections'].append({'path':a['path'],'oneHeading':one,'bodyCharacters':len(body),'bodyStart':body[:100],'hasMath':bool(re.search(r'\\frac|\\lim|sin|cos|lim|∫',body))})
res['dayPhraseCurrent']={p:( (r/p).read_text(encoding='utf-8-sig').count('按本日先后接通'),(r/p).read_text(encoding='utf-8-sig').count('按既定日序先后接通')) for p in ['系统原件/资料/教学备课母本/逐日实施稿/第11天.md','系统原件/资料/教学备课母本/逐日实施稿/第12天.md']}
main=(b/'资料/教学备课母本/主干方法/极限与连续.md').read_text();res['riskLabel']={'oldCount':main.count('本生易错'),'newCount':main.count('- 本卡防错'),'candidateBoundaryPresent':'不表示学生已犯过' in main,'personalActionsStillPresent':'个人固定动作：极限每个等号保留lim；遇复合先写里层' in main}
# Real final T1 source bytes and student boundary.
s=read('/tmp/K5-limits-final-audit/summary.json') if False else json.load(open(out/'summary.json'));cards=[];mismatch=[];payloadLeak=[]
for q in s['actualT1Results']:
 c=json.load(open(out/(q['rangeId']+'.json')));cards.append(c)
 for k in ['question','lesson','answerAfterSubmission']:
  a=c[k]
  if a['sha256']!=sha(b/a['path']):mismatch.append([q['rangeId'],k,a['path']])
 if c.get('studentPayload') and re.search(r'JL-[1-6]|教师核答|第一笔|按.*洛必达',c['studentPayload']['text']):payloadLeak.append(q['rangeId'])
res['actualSourceHashMismatches']=mismatch;res['studentPayloadMethodLeaks']=payloadLeak;res['protectedWaitCount']=sum(c['teachingRoute']=='protected_wait' for c in cards);res['protectedStudentPayloadEmpty']=all(c['studentPayload'] is None for c in cards if c['teachingRoute']=='protected_wait')
c=next(c for c in cards if c['rangeId']=='M2-2021-Q17-WHOLE');res['Q2021Q17CurrentFirstAction']=c['effectiveRevision']['firstAction']
c=next(c for c in cards if c['rangeId']=='M2-2020-Q02-WHOLE');res['Q2020Q02CurrentWhy']=c['effectiveRevision']['why'];res['Q2020Q02CurrentFramework']=c['frameworkAfterSubmission']
# Every public-support copy, not only the top-level protectedOnlyPackets projection.
ids={q['rangeId'] for q in read('进度/方法体系工作/极限与连续.json')['覆盖细表']};supports=[]
def walk(x,p):
 if isinstance(x,dict):
  if 'publicSupports' in x:
   for a in x['publicSupports']:
    if a['rangeId'] in ids:
     target=b/a['answer'];sec=a.get('section');supports.append({'path':p+'/publicSupports','rangeId':a['rangeId'],'sourceMatches':a.get('sourceSHA256')==sha(target),'sectionPresent':None if not sec else sec in target.read_text(encoding='utf-8-sig')})
  for k,v in x.items():walk(v,p+'/'+k)
 elif isinstance(x,list):
  for i,v in enumerate(x):walk(v,p+'/'+str(i))
for p in ['系统原件/方案/覆盖与容量/题型母题逐日分配.json','系统原件/资料/教学备课母本/同型训练索引.json','系统原件/资料/教学备课母本/N1训练与补救/训练执行索引.json']:walk(read(p),p)
res['publicSupportsCount']=len(supports);res['publicSupportRangeCount']=len({q['rangeId'] for q in supports});res['publicSupportHashOrSpecificSectionIssues']=[q for q in supports if not q['sourceMatches'] or q['sectionPresent'] is False]
# Numeric budgets are checked independently from action wording.
p='系统原件/资料/教学备课母本/N1训练与补救/S2训练任务.json';cur=read(p);old=json.loads(subprocess.check_output(['git','show','17ebba484091289540e525d4b6b9edb61391f707:'+p],cwd=r));om={t['taskId']:t for t in old['tasks']}
def mins(x,p=''):
 z={}
 if isinstance(x,dict):
  for k,v in x.items():
   if isinstance(v,(int,float)) and not isinstance(v,bool) and 'minute' in k.lower():z[p+'/'+k]=v
   z.update(mins(v,p+'/'+k))
 elif isinstance(x,list):
  for i,v in enumerate(x):z.update(mins(v,p+'/'+str(i)))
 return z
res['S2MinuteNumberChangedTasks']=[t['taskId'] for t in cur['tasks'] if t.get('rangeId') in ids and mins(t)!=mins(om[t['taskId']])]
res['L10L13FinalBreakdown']={t['taskId']:{'plannedMinutes':t['plannedMinutes'],'actions':t['minuteBreakdown']} for t in cur['tasks'] if t['taskId'] in ['S2-L10','S2-L13']}
h=json.load(open('/tmp/K5-limits-final-source-sha-before.json'));res['sourceChangesDuringFinalReview']=[p for p,v in h.items() if sha(r/p)!=v]
(out/'final-delta-result.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n');print(json.dumps(res,ensure_ascii=False,indent=2))
