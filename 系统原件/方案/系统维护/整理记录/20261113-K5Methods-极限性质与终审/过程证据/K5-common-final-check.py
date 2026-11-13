from pathlib import Path
import ast,collections,copy,hashlib,json,re,subprocess,sys
w=Path('/workspace/math2-k4b-release');base='17ebba484091289540e525d4b6b9edb61391f707'
read=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
gitold=lambda rel:subprocess.check_output(['git','-C',str(w),'show',base+':'+rel])
def at(o,p,default=None):
 try:
  for k in p.split('/')[1:]:o=o[int(k)] if isinstance(o,list) else o[k.replace('~1','/').replace('~0','~')]
  return o
 except (KeyError,IndexError):return default
def leaves(o,p=''):
 if isinstance(o,dict):
  for k,v in o.items():yield from leaves(v,p+'/'+str(k).replace('~','~0').replace('/','~1'))
 elif isinstance(o,list):
  for i,v in enumerate(o):yield from leaves(v,p+'/'+str(i))
 else:yield p,o
fmt=read('/tmp/K5-format-changes.json');extra=read('/tmp/K5-extra-punctuation.json');pub=read('/tmp/K5-public-applied.json');mdobs=read('/tmp/K5-D30-current-md-observation.json');cap=read('/tmp/K5-derived-capacity-reference-fix.json');sp=read('/tmp/K5-spectrum-allocation-fix.json');mdfix=read('/tmp/K5-md-column-fix.json')
punct=fmt['punctuation']+[(x['path'],x['duplicateFullStopsRemoved']) for x in extra['changes']]
symbols=['系统原件/资料/教学备课母本/'+p for p in fmt['symbols']]
paths=set(p for p,_ in punct)|set(symbols)|set(pub['files'])|{x['file'] for x in mdfix['changes']}
paths.update(['交接状态.md','进度/进度说明.md','进度/方法体系工作/工作稿状态.md','进度/方法体系工作/全局决定.md','开课简报基准.json','开课简报.py','系统原件/方案/30天带学规划.md','系统原件/方案/覆盖与容量/逐日执行事件.json','系统原件/方案/覆盖与容量/容量计算.json','系统原件/资料/教学备课母本/逐题教师备课.json','系统原件/资料/教学备课母本/首课与前五天/2016Q02-分段原函数完整讲练.md','系统原件/资料/教学备课母本/主干方法/一元积分与黎曼和.md','系统原件/资料/教学备课母本/主干方法/线代甲-行列式与矩阵.md','系统原件/资料/教学备课母本/主干方法/线代乙-秩方程组向量组.md','系统原件/资料/教学备课母本/主干方法/题型挂靠.json'])
risk=read('/tmp/K5-four-risk-before.json');paths.update(risk)
watched={rel:sha(w/rel) for rel in sorted(paths)}
# The punctuation and notation layer is checked separately from authorized chapter and return-resource edits.
assert len(punct)==49 and sum(n for _,n in punct)==110
for rel,n in punct:
 old=gitold(rel).decode('utf-8-sig');cur=(w/rel).read_text(encoding='utf-8-sig');assert old.count('。。')-cur.count('。。')==n,(rel,n);assert '。。' not in cur,rel
for rel in symbols:assert gitold(rel).replace(b'A-\\lambda E',b'\\lambda E-A')==(w/rel).read_bytes(),rel
for folder in ['逐日实施稿','N1训练与补救/保护后讲练']:
 assert not [p.name for p in (w/'系统原件/资料/教学备课母本'/folder).glob('*.md') if '。。' in p.read_text(encoding='utf-8-sig')]
# Reconstruct the exact public-only byte transform from the independent saved preimage.
oldcond='仅在D30尚空且真实前置完成时；多个候选竞争同71分钟。';newcond=read('/tmp/K5-D30-stale-return-conditions.json')['items'][0]['suggestedNew'];snap=Path(pub['beforeSnapshot']);display=next(x for x in pub['mutations'] if 'line' in x);spp={(x['file'],x['pointer']) for x in sp['patches']};capp={(x['file'],x['pointer']) for x in cap['items']};postKinds=collections.Counter()
current={};publicCount=0
for rel,record in pub['files'].items():
 before=(snap/rel).read_bytes();assert hashlib.sha256(before).hexdigest()==record['before'];publicCount+=before.count(oldcond.encode());expected=before.replace(oldcond.encode(),newcond.encode())
 if rel==display['file']:assert before.count(display['old'].encode())==1;expected=before.replace(display['old'].encode(),display['new'].encode())
 assert hashlib.sha256(expected).hexdigest()==record['after'],rel
 actual=(w/rel).read_bytes()
 if rel.endswith('.md'):
  for fix in mdfix['changes']:
   if fix['file']==rel:assert expected.count(fix['old'].encode())==1;expected=expected.replace(fix['old'].encode(),fix['new'].encode())
  assert expected==actual,('unexpected MD byte change',rel)
 else:
  a=dict(leaves(json.loads(expected.decode('utf-8-sig'))));current[rel]=json.loads(actual.decode('utf-8-sig'));b=dict(leaves(current[rel]))
  for ptr in set(a)|set(b):
   x=a.get(ptr,'__MISSING__');y=b.get(ptr,'__MISSING__')
   if x==y:continue
   if (rel,ptr) in capp and x==15 and y==1:kind='fourDerivedCapacityReferences'
   elif any(rel==f and (ptr==p or ptr.startswith(p+'/')) for f,p in spp):kind='spectrum25PreparationLeaves'
   elif isinstance(x,str) and isinstance(y,str) and re.fullmatch('[a-f0-9]{64}',x) and re.fullmatch('[a-f0-9]{64}',y):kind='sourceRawSHARebinding'
   else:raise AssertionError(('unexpected post-public JSON change',rel,ptr,x,y))
   postKinds[kind]+=1
assert publicCount==418
conditions=read('/tmp/K5-D30-stale-return-conditions.json')['items'];assert len({(x['path'],x['pointer']) for x in conditions})==390
for it in conditions:
 a=at(read(snap/it['path']),it['parentPointer']);b=at(current[it['path']],it['parentPointer']);assert a['condition']==it['old']==oldcond and a['eventId']=='D30-review_spare-01' and a['minutes']==25
 expected=copy.deepcopy(a);expected['condition']=newcond;assert b==expected,(it['path'],it['pointer'])
mdCount=0
for item in mdobs['items']:
 text=(w/item['path']).read_text(encoding='utf-8-sig');line=next(s for s in text.splitlines() if s.startswith('当前已定位资源：'));data=json.loads(line.split('：',1)[1])
 for hit in item['hits']:
  par=at(data,hit['pointer'].rsplit('/',1)[0]);assert par['eventId']=='D30-review_spare-01' and par['minutes']==25 and par['condition']==newcond;mdCount+=1
assert mdCount==28
for rel in current:
 a={p:v for p,v in leaves(read(snap/rel)) if p.endswith('/unallocatedMaximumMinutes')};b={p:v for p,v in leaves(current[rel]) if p.endswith('/unallocatedMaximumMinutes')};assert a==b
ones=sum(v==1 for rel in current for p,v in leaves(current[rel]) if p.endswith('/unallocatedMaximumMinutes'));assert ones==324
skip=('方案/系统维护/整理记录/','方案/准备验收/核验记录/','方案/会话交接/','资料/核源记录/','学习记录/','资料/教学备课母本/来源副本/')
for p in (w/'系统原件').rglob('*'):
 if p.is_file() and p.suffix in ['.md','.json','.py'] and not p.relative_to(w/'系统原件').as_posix().startswith(skip):assert oldcond not in p.read_text(encoding='utf-8-sig'),p
# Two broken derived table rows are restored exactly; the prompt and protection cells match the original baseline.
for fix in mdfix['changes']:
 before=(Path('/tmp/K5-md-column-before')/fix['file']).read_bytes();assert hashlib.sha256(before).hexdigest()==fix['before'];assert before.count(fix['old'].encode())==1;expected=before.replace(fix['old'].encode(),fix['new'].encode());assert expected==(w/fix['file']).read_bytes() and sha(w/fix['file'])==fix['after']
 baselineRow=next(s for s in gitold(fix['file']).decode('utf-8-sig').splitlines() if s.startswith('|M2-2021-Q18-WHOLE，D25 D25-paper-01，保护|'))
 a=re.split(r'(?<!\\)\|',baselineRow);b=re.split(r'(?<!\\)\|',fix['new']);assert len(a)==len(b)==6 and [a[i] for i in [1,2,4]]==[b[i] for i in [1,2,4]]
 assert b[3]==a[3]+'、D12-concept-01、D12-concept-02'
# The spectrum allocation synchronization changes only the listed preparation fields; mathematical approval belongs to the system auditor.
spBefore=read('/tmp/K5-spectrum-allocation-before.json');assert len(sp['patches'])==25
for patch in sp['patches']:assert at(spBefore,patch['pointer'])==patch['old'];assert at(current[patch['file']],patch['pointer'])==patch['new']
# Public wording and ownership corrections remain the actually reviewed versions.
expectedCommon={'系统原件/资料/教学备课母本/主干方法/一元积分与黎曼和.md':'8362f3120928abf4b85e984a17ef9d5a6bcf5aaca4f88c3ff7a1d57832acf321','系统原件/资料/教学备课母本/主干方法/线代乙-秩方程组向量组.md':'55d273a19b9090731c02f7bfdaa6e1d99640135ecae55478a2b70adf6d98448a','系统原件/资料/教学备课母本/主干方法/线代甲-行列式与矩阵.md':'211dbf5ac87e999e8b7c45da0717c5fc15047c05a9fdaf86d12916279c269d39','进度/方法体系工作/全局决定.md':'e69e1d37267f019a1db0fbbda8650ad9ca0dd372331218e21837ed7e808c8bf8'}
for rel,h in expectedCommon.items():assert sha(w/rel)==h,rel
intro='本表“本卡防错”列常见或候选风险，不表示学生已犯过；真实个人问题与固定动作只按学习档案和实际原答认定。';riskCount=0
for rel,source in risk.items():
 text=(w/rel).read_text(encoding='utf-8-sig');assert text.count(intro)==1 and '本生易错' not in text
 oldlines=[s for s in source['text'].splitlines() if '本生易错' in s];riskCount+=len(oldlines)
 for line in oldlines:assert line.replace('本生易错','本卡防错') in text,(rel,line)
assert riskCount==14
regrel='系统原件/资料/教学备课母本/主干方法/题型挂靠.json';r0=json.loads(gitold(regrel).decode('utf-8-sig'));reg=read(w/regrel);assert reg['题型']['M14']==r0['题型']['M14'];assert reg['题型']['M26']==list(reversed(r0['题型']['M26']));assert len(reg['题型'])==190 and len({x['章'] for rows in reg['题型'].values() for x in rows})==11
lesson='系统原件/资料/教学备课母本/首课与前五天/2016Q02-分段原函数完整讲练.md';assert gitold(lesson)==(w/lesson).read_bytes()
# Existing original sources, learning history, and numeric event commitments are independently compared to 17eb.
tracked=subprocess.check_output(['git','-C',str(w),'ls-tree','-rz','--name-only',base]).decode().strip('\0').split('\0')
classes={'learning':'系统原件/学习记录/','questionSources':'系统原件/资料/课堂题面/','maintenanceHistory':'系统原件/方案/系统维护/整理记录/','acceptanceHistory':'系统原件/方案/准备验收/核验记录/','handoffHistory':'系统原件/方案/会话交接/','sourceVerificationHistory':'系统原件/资料/核源记录/','sourceCopies':'系统原件/资料/教学备课母本/来源副本/','answerPhotos':'作答照片/'};preserved=collections.Counter();state='系统原件/学习记录/系统状态.json'
for rel in tracked:
 if rel==state:continue
 for key,prefix in classes.items():
  if rel.startswith(prefix):assert (w/rel).is_file() and gitold(rel)==(w/rel).read_bytes(),rel;preserved[key]+=1
s0=json.loads(gitold(state).decode('utf-8-sig'));s1=read(w/state);ignored={'activeMaintenance','preparation','lastCompletedMaintenance','previousMaintenanceBeforeK5Methods'};assert {k:v for k,v in s0.items() if k not in ignored}=={k:v for k,v in s1.items() if k not in ignored}
qrel='系统原件/资料/教学备课母本/逐题教师备课.json';a=json.loads(gitold(qrel).decode('utf-8-sig'));b=read(w/qrel);qfields=0
for x,y in zip(a['parents'],b['parents']):
 for k in ['parentId','year','kind','score','verifiedStem','options','graphics','sources','rangeIds','targetDay','protected','protectionRule','sourceLimitation']:assert x.get(k)==y.get(k),(x['parentId'],k);qfields+=1
 assert len(x['ranges'])==len(y['ranges'])
 for u,v in zip(x['ranges'],y['ranges']):
  for k in ['id','originalRange','target']:assert u.get(k)==v.get(k),(u['id'],k);qfields+=1
assert len(a['parents'])==len(b['parents'])
er='系统原件/方案/覆盖与容量/逐日执行事件.json';e0=json.loads(gitold(er).decode('utf-8-sig'));e1=read(w/er);projection=lambda o:[{k:e.get(k) for k in ['id','day','order','minutes','rangeIds','kind','coversOriginalRange']} for e in o['events']];assert projection(e0)==projection(e1)
eventDiff=[];events={e['id']:e for e in e1['events']}
for a,b in zip(e0['events'],e1['events']):
 if a!=b:
  changed={k for k in set(a)|set(b) if a.get(k)!=b.get(k)};assert changed<={'budgetDependsOnEventIds','knowledgePrerequisiteEventIds','earliestDay'},(a['id'],changed)
  for k in changed:
   if k=='earliestDay':assert a['id']=='D23-question-04' and a[k]==13 and b[k]==18
   else:
    assert b[k][:len(a[k])]==a[k],(a['id'],k)
    for gate in b[k]:assert (events[gate]['day'],events[gate]['order'])<(b['day'],b['order']),(b['id'],gate)
  eventDiff.append({'id':a['id'],'fields':sorted(changed)})
day=collections.Counter()
for e in e1['events']:day[e['day']]+=e['minutes']
assert len(e1['events'])==454 and sum(day.values())==8982 and max(day.values())==300 and day[15]==299
assert events['D30-review_spare-01']['day']==30 and events['D30-review_spare-01']['minutes']==1
# Numeric minute fields may differ only in the four explicitly validated derived references.
def mins(o):return {p:v for p,v in leaves(o) if 'inute' in p.rsplit('/',1)[-1] and isinstance(v,(float,int)) and not isinstance(v,bool)}
changed=subprocess.check_output(['git','-C',str(w),'diff','--name-only','-z',base]).decode().strip('\0').split('\0');minuteChecks=0;minuteDiff=[];removedReferences=[]
removedObserved=read('/tmp/K5-derived-minute-reference-removals-observed.json');removedAllowed={(x['file'],x['pointer']):x for x in removedObserved['items']};assert len(removedAllowed)==9
for rel in changed:
 if not rel.startswith('系统原件/') or not rel.endswith('.json') or rel in [state,'系统原件/方案/系统维护/当前版本清单.json']:continue
 old=json.loads(gitold(rel).decode('utf-8-sig'));cur=read(w/rel);a=mins(old);b=mins(cur)
 for p,v in a.items():
  minuteChecks+=1
  if p not in b:
   assert (rel,p) in removedAllowed,(rel,p,'unapproved minute removal');record=removedAllowed[(rel,p)];assert at(old,p.rsplit('/',1)[0])==record['oldParent'] and v==record['old'];assert cur['tasks'][48]['typeId']=='A01' and cur['tasks'][48]['candidates']==[];removedReferences.append(record);continue
  if v!=b[p]:assert (rel,p) in capp and v==15 and b[p]==1,(rel,p,v,b[p]);minuteDiff.append({'file':rel,'pointer':p,'old':v,'new':b[p]})
assert len(minuteDiff)==4 and len(removedReferences)==9
# Latest root handoff and rule registration preserve the prior Claude review and prior real stop.
for rel in ['交接状态.md','进度/进度说明.md']:
 text=(w/rel).read_text(encoding='utf-8-sig');assert (w/rel).read_bytes().startswith(gitold(rel));tail=text.split('## 2026-11-13｜K5剩余两章与方法体系准备终审')[-1]
 for phrase in ['D02-retest-02','F010','T025','454事件/8982分钟','最终回执']:assert phrase in tail,(rel,phrase)
assert (w/'进度/方法体系工作/工作稿状态.md').read_bytes().endswith(gitold('进度/方法体系工作/工作稿状态.md'))
baseSummary=json.loads(gitold('开课简报基准.json').decode('utf-8-sig'));summary=read(w/'开课简报基准.json');assert summary['reviewed']==baseSummary['reviewed'];assert len(summary['pending'])==3 and all(x['by']=='GPT' for x in summary['pending']);latest={p:h for item in summary['pending'] for p,h in item['files'].items()};assert all(sha(w/p)==h for p,h in latest.items())
# Guard against any concurrent source edits and deliberately leave state/version metadata unbound.
assert all(sha(w/rel)==h for rel,h in watched.items()),'source changed during independent review';assert state not in watched and '系统原件/方案/系统维护/当前版本清单.json' not in watched
checks=[
'两处齐次方程仅作A−λE→λE−A整体取负的等价记号替换，其他原始字节不变。',
'49源110处重复中文句号逐源计数准确，两现行目录无残留；与两章正文及返回条件重叠的修改分层核查，不代两章数学独审。',
'一元积分可选导函数极限定理改到第18天、保留第4天差商全稿；线乙5卡明确候选防错；M14主挂/衔接无冲突，M26仅甲乙顺序调整；第15天叙述按真实299，不增分钟。',
'四表14处本生易错改本卡防错并声明候选风险；原固定动作文字和真实学习档案均保留。',
'418条D30条件的真实原值和D30/25父对象逐项核实，390 JSON+28 MD精确修改；324个余量1字段及其他分钟值保持，不将25请求当已取得容量，不借保持/休息或第31天。',
'A09分配显示26→27.5与既有15.5+12及三JSON成本一致；19源公共阶段before→after为精确原始字节替换，其他文本及非清单71未泛改。',
'最后同型/分配两MD仅修A09成员表格列位，原题公式、保护及来源单元格与17eb一致；前置进入实际前置列。',
'谱章25字段的快照旧值和当前值精确吻合清单；仅方法准备字段与必要SHA重绑变化。方法内容由系统独审负责，本报告仅核其不变边界。',
'实际事件id/day/order/minutes/range/kind/coversOriginalRange完整投影不变；新增前置均先于使用，A15 earliestDay13→18为准备门控，不挪实际第23天事件。',
'四个派生capacityMinutes仅校正原D17/15引用到真实D30/1；A01原9个过去/重复候选的派生容量引用撤除，当前candidates=[]；除此以外其他已有minute字段不变。原净题、学习原答/帮助、历史/来源副本/照片逐字节保持。',
'根交接/进度仅追加当前维护说明，真实停点D02-retest-02/F010、T025已补保持；旧工作稿降为历史，接受只取本批最终实际回执。',
'旧Claude reviewed基准及前两次GPT pending登记均保留，第三次GPT增量登记的最终合并SHA全部匹配；未冒用Claude新复核。']
report={'passed':True,'reviewKind':'common_public_delta_audit','scope':'K5统一发布树的公共文字/标点/引用/交接/摘要登记及不变边界独立只读终审；不替代两章数学与全系统方法准备独审，不宣称行政prepare/final已经实际完成','reviewer':{'identity':'GPT独立只读复核代理 /root/k5_release_review','independentOfImplementation':True},'reviewedWorkdir':str(w),'baseline':base,'claimCommit':'44c2bf8b68ad9c8db877e1ac10b59b93a9f405eb','checks':checks,'metrics':{'notationFiles':2,'punctuationFiles':49,'duplicateFullStopsRemoved':110,'riskLabelsCorrectedInFourTables':14,'D30Conditions':418,'D30JsonConditions':390,'D30MdConditions':28,'unallocatedOneFieldsPreserved':ones,'A09DisplayCorrections':1,'derivedMdRowsRepaired':2,'spectrumPreparationPatches':25,'preservedOriginalFileCounts':dict(preserved),'preservedOriginalFileTotal':sum(preserved.values()),'originalQuestionFieldChecks':qfields,'existingMinuteFieldChecks':minuteChecks,'derivedMinuteReferenceCorrections':minuteDiff,'removedObsoleteCapacityCandidateReferences':removedReferences,'eventCount':454,'plannedMinutes':8982,'day15Minutes':299,'largestDailyMinutes':300,'changedEventPreparationFields':eventDiff,'postPublicApplyDeltaKinds':dict(postKinds),'pendingSummaryRegistrations':3},'issues':[],'administrativeExecutionStatus':'行政工具审查见K5-admin-final-review.json；本报告时实际prepare/final及同批最终ready仍须root真实执行并取得回执，不能以本报告或程序passed替代。','limits':['两章数学、成员选法/失败定位和谱章方法内容由对应独立数学/系统审查负责；本报告只核上述公共变化与原问、计划和学习事实边界。','系统状态和当前版本清单会由行政收口更新维护元数据，故未纳入reviewedFiles冻结；其非维护学习事实本次独立投影与17eb一致。','保留历史失败、第一次行政报告和中间脚本漏检反例；本报告不改写历史通过状态。'],'evidenceFiles':{p:sha(p) for p in ['/tmp/K5-public-applied.json','/tmp/K5-public-apply-independent-check.json','/tmp/K5-D30-stale-return-conditions.json','/tmp/K5-D30-review-before.json','/tmp/K5-D30-current-md-observation.json','/tmp/K5-derived-capacity-reference-fix.json','/tmp/K5-spectrum-allocation-fix.json','/tmp/K5-spectrum-allocation-before.json','/tmp/K5-md-column-fix.json','/tmp/K5-admin-final-review.json','/tmp/K5-derived-minute-reference-removals-observed.json']},'reviewedFiles':watched}
if '--stage' not in sys.argv:Path('/tmp/K5-common-final-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'passed':True,'report':'/tmp/K5-common-final-review.json','reviewedFileCount':len(watched),'protectedOriginalFiles':sum(preserved.values()),'originalQuestionFieldChecks':qfields,'minuteFieldChecks':minuteChecks,'derivedMinuteChanges':len(minuteDiff),'D30conditions':418},ensure_ascii=False,indent=2))
