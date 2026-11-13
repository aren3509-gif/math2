from pathlib import Path
import shutil,json,hashlib
w=Path('/workspace/math2-k4b-release');bd=w/'系统原件/方案/系统维护/整理记录/20261113-K5Methods-极限性质与终审';td=bd/'过程证据';td.mkdir(parents=True,exist_ok=True);items=[]
for p in sorted(Path('/tmp').glob('K5-*')):
 if p.is_file() and p.name not in ['K5-start.txt','K5-explicit-save-files.json']:
  q=td/p.name;shutil.copyfile(p,q);items.append({'source':str(p),'archive':q.relative_to(w).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
for name in ['k5props_r2_fix.py','k5props_r2_check.py','k5props-deep-fields.json']:
 p=Path('/tmp')/name
 if p.is_file():q=td/name;shutil.copyfile(p,q);items.append({'source':str(p),'archive':q.relative_to(w).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
for name in ['math2-K5-tools','K5-personal-label-before','K5-limits-apply-before','K5-public-apply-before','K5-md-column-before']:
 p=Path('/tmp')/name
 if p.is_dir():shutil.copytree(p,td/name,dirs_exist_ok=True)
(td/'归档来源映射.json').write_text(json.dumps({'notLearningEvidence':True,'phase':'维护准备过程与实际失败保真归档，实际接受只读同批最终回执','artifacts':items},ensure_ascii=False,indent=2)+'\n')
reports=['K5-limits-final-review.json','K5-properties-final-review.json','K5-system-final-audit.json','K5-common-final-review.json','K5-admin-final-review.json']
for name in reports:
 x=json.loads((Path('/tmp')/name).read_text());assert x['passed'];assert x['reviewedFiles']
 for rel,h in x['reviewedFiles'].items():assert hashlib.sha256((w/rel).read_bytes()).hexdigest()==h,(name,rel)
(bd/'准备范围与不变边界.md').write_text('''# K5两章与方法体系准备终审

施工基线17ebba484091289540e525d4b6b9edb61391f707，GPT领取base44c2bf8b68ad9c8db877e1ac10b59b93a9f405eb。极限与连续、一元性质证明与最值先逐题选法审稿，再主干表与34缺失型挂靠，再正文、实际接手、训练与复验所有当前消费者；共11章190型。已验旧章按匹配字节与实际范围复用，未重审未变的247题全部PDF。

两处特征空间记号、49源110处双句号、候选防错与真实个人问题区分、当前挂靠边界、首教日与必要直接门控、过期失败定位/动作及分配副本同步完成。D30旧71返回条件在四JSON与14MD共418处改为当前共享1、请求25必须另得足额容量才可返回；A09派生显示26改为实际既有27.5。原事件和容量底账未改：454事件、8982分钟、各日≤300；原题/净题/保护、历史签名、来源副本和真实学习事实不改。

4个派生槽引用按真实A01来源从D17/15改为D30/1，另撤除9个早于D30来源或无跨日位置的旧候选引用。这13处是索引准备纠错，不是删减或增配教学分钟；不变项脚本仅准精确清单与实际源/日/值条件，其余分钟变化或字段消失均拒绝，已做独立反例核验。本30天无合法异日位置如实未排，不加第31天。

实际程序回归与数学独审分开记录，历次真实失败、原SHA和修正清单均保留。两章最终独审、全体系方法准备终审、公共与行政工具独审的实际回执均通过后方可执行维护接受；最终权限只读同批最终更新验收结果。准备通过不作为学生掌握、保持、速度或分数证据。

真实停点D02-retest-02，2017Q01净题已发未答，最后F010；T025已补，不重复补。本会话没有上课。Claude既有摘要复核未重置，仅追加GPT作者登记；另一端提醒依原协作规则保留。上课从最新main按协作入口接续，不从规划/施工/验收分支授课。
''',encoding='utf-8')
print('最终5份独审源SHA全匹配；过程归档文件',len(items))
