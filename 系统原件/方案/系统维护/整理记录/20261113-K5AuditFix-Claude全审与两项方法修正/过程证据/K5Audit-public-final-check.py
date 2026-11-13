from pathlib import Path
import ast,collections,copy,hashlib,importlib.util,io,json,re,subprocess,sys,tarfile
w=Path('/workspace/math2-k4b-release');base='7999a288dd2b9a64e06473e33d87a368bd0d31a9';claim='09cbdde751ed77165e4d06960c6ad0f3af9d7ccf'
read=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'));sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();cache={}
def old(rel):
 if rel not in cache:cache[rel]=subprocess.check_output(['git','-C',str(w),'show',base+':'+rel])
 return cache[rel]
def at(o,p):
 for k in p.split('/')[1:]:o=o[int(k)] if isinstance(o,list) else o[k.replace('~1','/').replace('~0','~')]
 return o
def leaves(o,p=''):
 if isinstance(o,dict):
  for k,v in o.items():yield from leaves(v,p+'/'+str(k).replace('~','~0').replace('/','~1'))
 elif isinstance(o,list):
  for i,v in enumerate(o):yield from leaves(v,p+'/'+str(i))
 else:yield p,o
changed=subprocess.check_output(['git','-C',str(w),'diff','--name-only','-z',base]).decode().strip('\0').split('\0');newfiles=subprocess.check_output(['git','-C',str(w),'ls-files','--others','--exclude-standard','-z']).decode().strip('\0').split('\0')
excluded={'授课权.json','系统原件/学习记录/系统状态.json','系统原件/方案/系统维护/当前版本清单.json'}
watched={p:sha(w/p) for p in changed+newfiles if p and p not in excluded and not p.startswith('系统原件/方案/系统维护/整理记录/') and not p.startswith('进度/方法体系工作/改写/') and (w/p).is_file()}
# Exact lexical layer, independently reconstructed from the original baseline rather than trusting an apply report.
en=read('/tmp/claude-eight-baseline-text-enumeration.json');tails=list(en['tails']);labels=collections.defaultdict(list)
for x in en['initialTagPattern']:labels[x['path']].extend(x['matches'])
dirs=['系统原件/资料/教学备课母本/逐题备课','系统原件/资料/教学备课母本/教师专用预留题'];teacherPaths=subprocess.check_output(['git','-C',str(w),'ls-tree','-rz','--name-only',base,'--',*dirs]).decode().strip('\0').split('\0');mathOnly={'系统原件/资料/教学备课母本/逐题备课/M2-2019-Q09.md','系统原件/资料/教学备课母本/逐题备课/M2-2024-Q21.md'};exactChanged=[];unchangedTeacher=0
oldq12=r'y=x-1+\frac1{3x^2}+o(1)=x-1+o(1).';newq12=r'y=x-1+o(1).';parallel='JL-3（对数后选JL-1或JL-2）：JL-3＋JL-1（基本等价）：'
for rel in teacherPaths:
 if not rel.endswith('.md'):continue
 raw=old(rel);expected=raw
 for phrase in tails:expected=expected.replace(phrase.encode(),b'')
 expected=expected.replace('。。'.encode(),'。'.encode())
 for label in labels[rel]:
  token=(label+'：'+label+'：').encode();assert token in expected,(rel,label);expected=expected.replace(token,(label+'：').encode(),1)
 if rel.endswith('/M2-2022-Q11.md'):assert expected.count(parallel.encode())==1;expected=expected.replace(parallel.encode(),'JL-3＋JL-1（基本等价）：'.encode())
 if rel.endswith('/M2-2025-Q12.md'):assert expected.count(oldq12.encode())==1;expected=expected.replace(oldq12.encode(),newq12.encode())
 current=(w/rel).read_bytes()
 if rel not in mathOnly:assert current==expected,('unexplained teacher Markdown change',rel)
 if expected!=raw:exactChanged.append(rel)
 elif rel not in mathOnly:unchangedTeacher+=1
 for phrase in tails:assert phrase not in current.decode('utf-8-sig'),rel
 assert '。。' not in current.decode('utf-8-sig'),rel
q12='系统原件/资料/教学备课母本/逐题备课/M2-2025-Q12.md';assert oldq12 not in (w/q12).read_text(encoding='utf-8-sig')
cleanup=read('/tmp/K5audit-cleanup-result.json');assert cleanup['counts']=={'labels':19,'publicBoilerplate':7,'protectedBoilerplate':30,'punctuation':30}
structured=[x for x in cleanup['changes'] if x['kind']=='2025Q12结构化当前步骤'];assert len(structured)==3
for item in structured:
 for ptr in item['pointers']:
  a=at(json.loads(old(item['file']).decode('utf-8-sig')),ptr);b=at(read(w/item['file']),ptr);assert oldq12 in a and b==a.replace(oldq12,newq12),(item['file'],ptr)
# Local first teaching and later generalization are read in the actual event sections.
def event_segment(day,eid):
 s=(w/f'系统原件/资料/教学备课母本/逐日实施稿/第{day:02d}天.md').read_text(encoding='utf-8-sig');a=s.index('### '+eid+'：');z=s.find('\n### ',a+4);return s[a:len(s) if z<0 else z]
firsts=[(1,'D01-question-02',['S06-03','S06-04','S10-01','S10-02']),(4,'D03-question-07',['S14-01','S14-02']),(13,'D09-question-04',['S30-03'])]
for day,eid,ids in firsts:
 s=event_segment(day,eid);line=next(x for x in s.splitlines() if x.startswith('本事件实际首教范围：'));assert all(i in line for i in ids)
for day,eid,ids in [(11,'D12-concept-01',['S06-03','S06-04']),(12,'D13-concept-01',['S10-01','S10-02']),(13,'D13-concept-02',['S14-01','S14-02'])]:
 s=event_segment(day,eid);firstline=next(x for x in s.splitlines() if x.startswith('本事件实际首教范围：'));deepen=next(x for x in s.splitlines() if x.startswith('本事件实际深化范围：'));assert all(i not in firstline and i in deepen for i in ids)
# Current review artifacts cannot become sources of false student diagnoses.
risk=read('/tmp/K5Audit-progress-risk-labels-observed.json');riskCount=0
for item in risk:
 p=w/item['path'];text=p.read_text(encoding='utf-8-sig');assert '本生易错' not in text and '本卡防错' in text and '候选' in text
 for hit in item['items']:
  expected=hit['text'].replace('本生易错','本卡防错')
  if p.suffix=='.json':assert at(json.loads(text),hit['pointer'])==expected
  else:assert expected in text
  riskCount+=1
 if p.suffix=='.md':assert '独立复核通过定稿' in text.splitlines()[0]
assert riskCount==24
# Reuse unchanged audited implementations, then independently inspect the real projections.
initial=read('/tmp/K5Audit-tools-initial-review.json');toolMap={}
for p,h in initial['reviewedFiles'].items():
 target=w/p.split('/workspace/math2-main-check/',1)[1] if p.startswith('/workspace/math2-main-check/') else Path(p);assert sha(target)==h,(target,'tool changed since 60 isolated cases');toolMap[str(target)]=h
syncPath=w/'系统原件/方案/系统维护/同步题型组框架.py';spec=importlib.util.spec_from_file_location('final_public_sync',syncPath);sync=importlib.util.module_from_spec(spec);spec.loader.exec_module(sync)
grel='系统原件/资料/教学备课母本/同型训练索引.json';arel='系统原件/方案/覆盖与容量/题型母题逐日分配.json';group=read(w/grel);alloc=read(w/arel);gm={g['typeId']:g for g in group['groups']};am={g['typeId']:g for g in alloc['types']};assert len(gm)==len(am)==190 and all(am[t][k]==gm[t][k] for t in gm for k in ['framework','frameworkSteps'])
applied=read('/tmp/K5audit-framework-applied.json');assert applied['passed'] is True and applied['applied'] is True and len(applied['groupFields'])==63 and len({x['typeId'] for x in applied['groupFields']})==32
oldAlloc={g['typeId']:g for g in json.loads(old(arel).decode('utf-8-sig'))['types']}
for item in applied['groupFields']:assert oldAlloc[item['typeId']][item['field']]==item['old'];assert am[item['typeId']][item['field']]==item['new']
er='系统原件/方案/覆盖与容量/逐日执行事件.json';ledger=read(w/er);events={e['id']:e for e in ledger['events']};sourceMd=w/'系统原件/资料/教学备课母本/同型训练索引.md';targetMd=w/'系统原件/方案/覆盖与容量/题型母题逐日分配.md';canonical=None;actualRows=0
for p in [sourceMd,targetMd]:
 text=p.read_bytes().decode('utf-8-sig');projected,groups,paragraphs,members=sync.project(text,group['groups'],events,canonical);assert projected==text and groups==[] and members==[],p;canonical=paragraphs
 headers=list(re.finditer(r'(?m)^## ([A-Z]\d{2})[^\r\n]*\r?\n',text));assert len(headers)==190
 for i,h in enumerate(headers):
  block=text[h.start():headers[i+1].start() if i+1<len(headers) else len(text)];g=gm[h[1]];mother=g['motherExample'];seq=g['N1ExecutionPlan']['sequence']
  motherLine=next(ln for ln in block.splitlines() if ln.startswith('母例：'))
  expectedMother='母例：'+mother['rangeId']+'；发生 '+mother['eventId']+'（第'+str(events[mother['eventId']]['day'])+'天）；核答最早 '+mother['answerAndFrameworkReleaseEventId']+'。'
  assert motherLine==expectedMother,(p,h[1],'mother display day or identity')
  motherMembers=[m for m in seq if m['rangeId']==mother['rangeId'] and m['eventId']==mother['eventId']];assert len(motherMembers)==1
  expectedPrereq='母例真实前置：'+'、'.join(motherMembers[0]['prerequisites'])+'。后续成员前置见各行。'
  assert next(ln for ln in block.splitlines() if ln.startswith('母例真实前置：'))==expectedPrereq,(p,h[1],'mother prerequisite summary')
  resources=g['N1ExecutionPlan']['resources'];expectedResources='资源：全部不同父题 '+str(len(resources['allDifferentParents']))+'；当前公开不同父题 '+str(len(resources['publicDifferentParents']))+'。资源数量不授迁移。'
  assert next(ln for ln in block.splitlines() if ln.startswith('资源：'))==expectedResources,(p,h[1],'resource summary')
  rows=[ln for ln in block.splitlines() if ln.startswith('|M2-')];assert len(rows)==len(seq),(p,h[1]);actualRows+=len(rows)
  for line,member in zip(rows,seq):
   if member.get('blocked'):continue
   c=sync.cells(line);identity=member['rangeId']+'，D'+str(events[member['eventId']]['day'])+' '+member['eventId']+('，保护' if member['protected'] else '');assert c[0]==identity and c[2]=='、'.join(member['prerequisites'])
 # Projection log's old rows must exist in the true baseline, and question/link cells are byte-identical.
 rel=p.relative_to(w).as_posix();records=applied['memberProjections'][rel[len('系统原件/'):]]
 for record in records:
  a=sync.cells(record['old']);b=sync.cells(record['new']);assert a[1]==b[1] and a[3]==b[3] and a[0].split('，')[0]==b[0].split('，')[0];assert record['old'] in old(rel).decode('utf-8-sig') and record['new'] in text
assert actualRows==548
assert [len(v) for v in applied['memberProjections'].values()]==[10,12]
assert [len(v) for v in applied['mdGroups'].values()]==[0,53]
# Full mother metadata and all exact late summary/mirror fixes are independently checked.
summaryFixes=read('/tmp/K5Audit-math-MD-summary-fixes.json');lateFixes=read('/tmp/K5audit-frozen-issue-fixes.json');assert len(summaryFixes['jsonFixes'])==17 and len(summaryFixes['mdFixes'])==17 and len(summaryFixes['mdPrerequisiteFixes'])==19
for dataset in [group['groups'],alloc['types']]:
 for g in dataset:
  m=g['motherExample'];assert m['day']==events[m['eventId']]['day'] and m['releaseDay']==events[m['answerAndFrameworkReleaseEventId']]['day'],(g['typeId'],'mother cache')
for fix in summaryFixes['jsonFixes']:
 assert fix['pointer'].endswith('/releaseDay');assert at(json.loads(old(fix['file']).decode('utf-8-sig')),fix['pointer'])==fix['before'];assert at(read(w/fix['file']),fix['pointer'])==fix['after']
for fix in summaryFixes['mdFixes']+summaryFixes['mdPrerequisiteFixes']:
 assert fix['before'] in old(fix['file']).decode('utf-8-sig') and fix['after'] in (w/fix['file']).read_text(encoding='utf-8-sig')
e04=[x for x in lateFixes['fixes'] if x.get('identity')=='E04/M2-2018-Q14-WHOLE'];assert len(e04)==4
typeIndex=next(i for i,g in enumerate(alloc['types']) if g['typeId']=='E04');rangeIndex=next(i for i,r in enumerate(alloc['ranges']) if r['rangeId']=='M2-2018-Q14-WHOLE');seqIndex=next(i for i,m in enumerate(am['E04']['N1ExecutionPlan']['sequence']) if m['rangeId']=='M2-2018-Q14-WHOLE')
e04Pointers=[f'/types/{typeIndex}/knowledgePrerequisiteEventIds',f'/types/{typeIndex}/allMemberPrerequisiteEventIds',f'/types/{typeIndex}/N1ExecutionPlan/sequence/{seqIndex}/prerequisites',f'/ranges/{rangeIndex}/knowledgePrerequisiteEventIds']
for fix,pointer in zip(e04,e04Pointers):
 assert at(json.loads(old(arel).decode('utf-8-sig')),pointer)==fix['before'] and at(alloc,pointer)==fix['after'];assert 'D07-concept-02' in at(alloc,pointer)
for fmt in read('/tmp/K5audit-index-format-restored.json'):
 assert sha(w/fmt['file'])==fmt['currentSHA256'] and fmt['oldStylePreserved'] and fmt['normalizedContentUnchanged']
 assert old(fmt['file']).startswith(b'\xef\xbb\xbf')==(w/fmt['file']).read_bytes().startswith(b'\xef\xbb\xbf')
 if b'\r\n' in old(fmt['file']):assert b'\r\n' in (w/fmt['file']).read_bytes()

# All old source extra checks and range-specific blocks survive the readable projection.
oldGroup=json.loads(old(grel).decode('utf-8-sig'));oldEvents={e['id']:e for e in json.loads(old(er).decode('utf-8-sig'))['events']};_,_,oldParagraphs,_=sync.project(old(sourceMd.relative_to(w).as_posix()).decode('utf-8-sig'),oldGroup['groups'],oldEvents)
oldgm={g['typeId']:g for g in oldGroup['groups']};tailsPreserved=[]
for tid,p in oldParagraphs.items():
 suffix=p.replace(oldgm[tid]['framework'],'',1).strip()
 if suffix:assert suffix in canonical[tid],(tid,'additional check lost');tailsPreserved.append(tid)
assert len(tailsPreserved)==12
for p in [sourceMd,targetMd]:
 oldlines=[ln for ln in old(p.relative_to(w).as_posix()).decode('utf-8-sig').splitlines() if ln.startswith('范围专用框架')];now=p.read_text(encoding='utf-8-sig');assert all(ln in now for ln in oldlines),(p,'range-specific content lost')
 phrase='核：交换a、b平均不变；对称区间一次项积分为0；必要性严格负来自统一c<0。';a=now.index('## A22 ');z=now.find('\n## ',a+4);assert now[a:z].count(phrase)==1
# Preserve all old protected sources via a read-only archive stream; no extra source snapshot is written.
classes={'learning':'系统原件/学习记录/','netQuestions':'系统原件/资料/课堂题面/','maintenanceHistory':'系统原件/方案/系统维护/整理记录/','acceptanceHistory':'系统原件/方案/准备验收/核验记录/','handoffHistory':'系统原件/方案/会话交接/','verificationHistory':'系统原件/资料/核源记录/','sourceCopies':'系统原件/资料/教学备课母本/来源副本/','answerPhotos':'作答照片/'};protected=collections.Counter();state='系统原件/学习记录/系统状态.json'
proc=subprocess.Popen(['git','-C',str(w),'archive','--format=tar',base,'--',*classes.values()],stdout=subprocess.PIPE)
with tarfile.open(fileobj=proc.stdout,mode='r|') as archive:
 for member in archive:
  if not member.isfile():continue
  data=archive.extractfile(member).read();rel=member.name
  if rel==state:continue
  assert (w/rel).is_file() and (w/rel).read_bytes()==data,('protected original source changed',rel)
  for k,prefix in classes.items():
   if rel.startswith(prefix):protected[k]+=1;break
assert proc.wait()==0
s0=json.loads(old(state).decode('utf-8-sig'));s1=read(w/state);ignore={'activeMaintenance','preparation','lastCompletedMaintenance','previousMaintenanceBeforeK5AuditFix'};assert {k:v for k,v in s0.items() if k not in ignore}=={k:v for k,v in s1.items() if k not in ignore}
for rel in [er,'系统原件/方案/覆盖与容量/容量计算.json']:assert old(rel)==(w/rel).read_bytes(),rel
qrel='系统原件/资料/教学备课母本/逐题教师备课.json';a=json.loads(old(qrel).decode('utf-8-sig'));b=read(w/qrel);originalFields=0;assert len(a['parents'])==len(b['parents'])
for x,y in zip(a['parents'],b['parents']):
 for k in ['parentId','year','kind','score','verifiedStem','options','graphics','sources','rangeIds','targetDay','protected','protectionRule','sourceLimitation']:assert x.get(k)==y.get(k),(x['parentId'],k);originalFields+=1
 assert len(x['ranges'])==len(y['ranges'])
 for u,v in zip(x['ranges'],y['ranges']):
  for k in ['id','originalRange','target']:assert u.get(k)==v.get(k),(u['id'],k);originalFields+=1
minuteFields=0
for rel in changed:
 if not rel.endswith('.json') or rel in excluded:continue
 a=json.loads(old(rel).decode('utf-8-sig'));b=read(w/rel);ma={p:v for p,v in leaves(a) if 'inute' in p.rsplit('/',1)[-1] and isinstance(v,(int,float)) and not isinstance(v,bool)};mb={p:v for p,v in leaves(b) if 'inute' in p.rsplit('/',1)[-1] and isinstance(v,(int,float)) and not isinstance(v,bool)}
 for p,v in ma.items():assert p in mb and mb[p]==v,(rel,p,v,mb.get(p));minuteFields+=1
assert len(ledger['events'])==454 and sum(e['minutes'] for e in ledger['events'])==8982
# Current handoff, summary registration, and the future-only archive contract do not invent completion.
for rel in ['交接状态.md','进度/进度说明.md']:
 assert (w/rel).read_bytes().startswith(old(rel));tail=(w/rel).read_text(encoding='utf-8-sig').split('## 2026-11-13｜Claude全审清单及两项方法修正')[-1]
 for term in ['D02-retest-02','F010','T025','454事件/8982分钟','最终回执','旧历史','只维护']:assert term in tail,(rel,term)
baseSummary=json.loads(old('开课简报基准.json').decode());summary=read(w/'开课简报基准.json');assert summary['reviewed']==baseSummary['reviewed'] and summary['pending'][:len(baseSummary['pending'])]==baseSummary['pending'];assert len(summary['pending'])==len(baseSummary['pending'])+1;newSummary=summary['pending'][-1];assert newSummary['by']=='GPT' and len(newSummary['files'])==4;assert all(sha(w/p)==h for p,h in newSummary['files'].items())
policy=(w/'系统原件/方案/系统维护/维护证据归档约定.md').read_text();assert '修改前/' in policy and '旧整理记录' in policy and 'Git历史保持原样' in policy
assert subprocess.run(['git','-C',str(w),'merge-base','--is-ancestor',base,'HEAD']).returncode==0
assert subprocess.check_output(['git','-C',str(w),'rev-parse','HEAD']).decode().strip()==claim
assert all(sha(w/p)==h for p,h in watched.items()),'source changed during public final review'
for p,h in toolMap.items():assert sha(p)==h
# External runtime tools are additionally bound to their actual paths; future metadata/package files remain unfrozen.
for p,h in toolMap.items():
 if p.startswith('/tmp/'):watched[p]=h
assert not any(p in watched for p in excluded)
metrics={'duplicateLabelsRemoved':19,'parallelLabelRemoved':1,'publicTailFiles':7,'publicTailOccurrences':7,'reservedTailFiles':28,'reservedTailOccurrences':30,'punctuationFiles':29,'duplicateFullStopsRemoved':30,'exactCommonTeacherMarkdownFiles':len(exactChanged),'unchangedTeacherMarkdownReusedByByte':unchangedTeacher,'localFirstTeachingItems':7,'deepeningItems':6,'progressCandidateLabelsCorrected':24,'groupFrameworks':32,'groupFields':63,'allocationMdFrameworkParagraphs':53,'rowsPerReadableIndex':274,'memberRowProjections':[10,12],'sourceAdditionalChecksPreserved':12,'motherReleaseDayMetadataCorrections':17,'motherMdOccurrenceDayCorrections':17,'motherMdPrerequisiteSummaryCorrections':19,'E04PrerequisiteMirrorsCorrected':4,'motherJsonObjectsChecked':380,'motherMdSummariesChecked':380,'motherMdPrerequisiteSummariesChecked':380,'readableResourceSummariesChecked':380,'protectedOriginalCounts':dict(protected),'protectedOriginalTotal':sum(protected.values()),'originalQuestionFieldChecks':originalFields,'existingMinuteFieldChecks':minuteFields,'minuteValueChanges':0,'missingMinuteFields':0,'plannedEvents':454,'plannedMinutes':8982,'isolatedToolTestsReused':60,'newSummaryEntries':1,'newRegisteredRuleFiles':4}
report={'passed':True,'reviewKind':'public_cleanup_and_archive_review','baseline':base,'reviewedWorkdir':str(w),'claimCommit':claim,'reviewer':{'identity':'GPT独立只读复核代理 /root/k5_release_review','independentOfImplementation':True},'scope':'本批原8项公共清理、现行依据候选标签、组级/Markdown投影、新工具与归档策略及原问/分钟/学习/历史边界的最终独审。新增2024Q21与2019Q09数学及其全消费者由sys独审，本报告不替代该域，不冒称重审Claude未变362源。','checks':['按7999原始字节独立重建两个备课目录的合法清理：19重复标签+1并列标签，7+30套话仅去尾句，29源30双句号；具体题面、条件、推导和检查完整保留。','日稿7个局部首教与6个后续深化在各自实际事件段落实；其余首教项保留，必要局部操作未提前扩成整章或学生掌握。','2025Q12第三步只写y=x−1+o(1)，原合法余项、两端与立方差保留；3个当前结构化步骤副本精确同步，其他数学修改由sys负责。','两审稿标题以K5已独审定稿标识，MD/JSON24候选标签改本卡防错并声明候选；真实个人档案与学习原答未改。','32组63字段与同型规范来源逐项一致；分配53组段投影同型完整段，保12附加验算与所有范围专用内容，A22重复核句归一。两MD各274成员，10/12行仅更真实日次或前置，所求/链接/公式原字节保留；再次投影0改。','全部10个工具/约定源与60项隔离测试末版rawSHA一致；复用实际测试，不重复未变代码测试。原N1全量构建器未运行，新同步不写成员JSON。','真实逐日事件与容量底账整个文件按7999原字节相同；全部已有minute数字及字段存在性守恒，无旧4/9例外。原题/净题、照片、学习史、旧回执和来源副本逐原字节核对。','新归档协议只约束以后，每个修改前源一份基线原字节，必要差分/哈希/报告和小脚本可留；拒绝额外大源复制。旧Git基线仍为HEAD祖先，既有历史不改。','旧Claude reviewed及三个GPT pending完整保留，只追加一个本批GPT登记，四个实际变更规则SHA当前匹配。根交接/进度仅追加维护说明，停点F010/D02-retest-02及T025已补保持，不把本批准备写成学生事实。'],'metrics':metrics,'issues':[],'resolvedReviewCoverageIssue':{'issue':'前一公共检查覆盖成员行但漏了母例摘要，已撤回该报告。','resolution':'新增17个releaseDay、17个MD发生日、19个MD前置和E04四镜像精确读回，并逐个核全380个母例JSON对象及两MD全部母例/前置/资源摘要；实际事件/容量原字节仍保持。','supersededReview':'/tmp/K5Audit-public-before-summary-fixes-review.json','supersededRawSHA256':sha('/tmp/K5Audit-public-before-summary-fixes-review.json')},'codeReviewEvidence':{'path':'/tmp/K5Audit-tools-initial-review.json','sha256':sha('/tmp/K5Audit-tools-initial-review.json'),'cases':60,'sameBytesAsInitiallyReviewed':True},'retainedFailureEvidence':{'path':'/tmp/K5Audit-archive-initial-probes.json','sha256':sha('/tmp/K5Audit-archive-initial-probes.json'),'status':'初冻归档探针3种漏检已修复；修后16归档反例包含同形态实际拒绝，旧探针不覆写'},'administrativeAndArchiveExecution':'实际证据目录已建立，但修改前单份/prepare/final及最终ready尚待root真实执行并出同批回执；本报告只实测工具与内容，不提前声称实际新包体积或行政已通过。','limits':['状态/当前版本清单、领权释放动态元数据和将写的新包记录未纳入reviewedFiles冻结；非维护学习事实另作与7999投影核验。','源码与现行内容独审通过不等于学生掌握或140分认证；新增两项方法数学需sys的method_change_and_consumer_review同时通过。'],'evidenceFiles':{p:sha(p) for p in ['/tmp/K5audit-cleanup-result.json','/tmp/K5audit-framework-applied.json','/tmp/K5audit-framework-idempotent.json','/tmp/K5Audit-tools-initial-review.json','/tmp/K5Audit-core-tools-tests-round1.json','/tmp/K5Audit-archive-tests-round2.json','/tmp/K5Audit-finish-tests-round2.json','/tmp/K5Audit-math-MD-summary-fixes.json','/tmp/K5audit-frozen-issue-fixes.json','/tmp/K5audit-index-format-restored.json']},'reviewedFiles':watched}
Path('/tmp/K5Audit-public-final-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'passed':True,'report':'/tmp/K5Audit-public-final-review.json','reviewedFiles':len(watched),'metrics':metrics,'reportRawSHA256':sha('/tmp/K5Audit-public-final-review.json')},ensure_ascii=False,indent=2))
