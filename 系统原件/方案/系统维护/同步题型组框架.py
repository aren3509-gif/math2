"""只同步组级框架和可读索引投影；不运行旧N1全量构建器。"""
import argparse,copy,json,re,hashlib
from pathlib import Path
DEFAULT=Path(__file__).resolve().parents[2]
SOURCE='资料/教学备课母本/同型训练索引.json'
TARGET='方案/覆盖与容量/题型母题逐日分配.json'
MDS=['资料/教学备课母本/同型训练索引.md','方案/覆盖与容量/题型母题逐日分配.md']
FIELDS=('framework','frameworkSteps')
def encoded(old,text):return (b'\xef\xbb\xbf' if old.startswith(b'\xef\xbb\xbf') else b'')+text.encode()
def cells(line):
 positions=[]
 for i,ch in enumerate(line):
  if ch!='|':continue
  j=i-1
  while j>=0 and line[j]=='\\':j-=1
  if (i-1-j)%2==0:positions.append(i)
 assert len(positions)==5,('成员行须恰四栏',line)
 return [line[a+1:b] for a,b in zip(positions,positions[1:])]
def project(text,groups,events,canonical=None):
 headers=list(re.finditer(r'(?m)^## ([A-Z]\d{2})[^\r\n]*\r?\n',text));by_id={g['typeId']:g for g in groups}
 assert len(by_id)==len(groups)==len(headers)==190
 assert [m[1] for m in headers]==[g['typeId'] for g in groups],'组次序/身份不一致'
 out=text[:headers[0].start()];changes=[];paragraphs={};member_changes=[]
 for i,m in enumerate(headers):
  end=headers[i+1].start() if i+1<len(headers) else len(text);block=text[m.start():end];heading_end=m.end()-m.start();g=by_id[m[1]]
  mother=re.search(r'(?m)^母例：',block);assert mother,m[1]
  lead=block[heading_end:mother.start()];pieces=re.split(r'(\r?\n(?:\r?\n)+)',lead)
  indices=[j for j in range(0,len(pieces),2) if pieces[j].strip() and not pieces[j].strip().startswith(('主干方法：','当前主干框架：'))]
  assert len(indices)==1,(m[1],'组框架段不唯一，停止而不覆盖')
  j=indices[0];old=pieces[j].strip();assert isinstance(g['framework'],str) and g['framework'].strip()
  if canonical is None:
   assert g['framework'] in old,(m[1],'同型MD组框架尚未对应当前JSON，先人工核对')
   new=old # 保留已审的附加验算，不以重建删除它。
  else:
   new=canonical[m[1]];assert g['framework'] in new
  paragraphs[m[1]]=new
  if old!=new:pieces[j]=pieces[j].replace(old,new,1);changes.append(m[1])
  block=block[:heading_end]+''.join(pieces)+block[mother.start():]
  # 只投影真实日次/成员前置；所求原文、净题核答链接、专用框架一字不动。
  for member in g['N1ExecutionPlan']['sequence']:
   rid=member['rangeId'];lines=block.splitlines(keepends=True);hits=[]
   for n,line in enumerate(lines):
    if line.startswith('|'+rid+'，') or line.startswith('|'+rid+'|'):hits.append(n)
   assert len(hits)==1,(m[1],rid,'成员行缺失/重复')
   if member.get('blocked'):continue
   n=hits[0];line=lines[n];parts=cells(line);e=events[member['eventId']]
   identity=rid+'，D'+str(e['day'])+' '+member['eventId']+('，保护' if member['protected'] else '')
   prerequisites='、'.join(member['prerequisites'])
   assert all(x in events for x in member['prerequisites']),(rid,'不存在前置')
   if parts[0]!=identity or parts[2]!=prerequisites:
    nl='\r\n' if line.endswith('\r\n') else '\n'
    new_line='|'+identity+'|'+parts[1]+'|'+prerequisites+'|'+parts[3]+'|'+nl
    lines[n]=new_line;member_changes.append({'rangeId':rid,'old':line.rstrip('\r\n'),'new':new_line.rstrip('\r\n')});block=''.join(lines)
  out+=block
 return out,changes,paragraphs,member_changes
def refresh(root,apply=False):
 root=Path(root);raw_a=(root/SOURCE).read_bytes();raw_b=(root/TARGET).read_bytes();a=json.loads(raw_a.decode('utf-8-sig'));b=json.loads(raw_b.decode('utf-8-sig'));before=copy.deepcopy(b)
 aa={g['typeId']:g for g in a['groups']};assert len(aa)==len(a['groups'])==len(b['types'])==190;assert {g['typeId'] for g in b['types']}==set(aa)
 changed=[]
 for g in b['types']:
  for k in FIELDS:
   if g[k]!=aa[g['typeId']][k]:changed.append({'typeId':g['typeId'],'field':k,'old':g[k],'new':copy.deepcopy(aa[g['typeId']][k])});g[k]=copy.deepcopy(aa[g['typeId']][k])
 check=copy.deepcopy(b)
 for old,new in zip(before['types'],check['types']):
  for k in FIELDS:new[k]=copy.deepcopy(old[k])
 assert check==before,'同步越过组框架字段'
 outputs={};text=raw_b.decode('utf-8-sig');nl='\r\n' if '\r\n' in text else '\n';m=re.match(r'^( +)',text.splitlines()[1]);indent=len(m[1]) if m else None
 if changed:outputs[TARGET]=encoded(raw_b,(json.dumps(b,ensure_ascii=False,indent=indent)+('\n' if text.endswith('\n') else '')).replace('\n',nl))
 events={e['id']:e for e in json.loads((root/'方案/覆盖与容量/逐日执行事件.json').read_text(encoding='utf-8-sig'))['events']}
 md_changes={};members={};canonical=None
 # 两份MD的组框架与前置都取当前同型；不以分配旧成员副本覆盖正确来源。
 for rel in MDS:
  old=(root/rel).read_bytes();new,ids,paragraphs,rows=project(old.decode('utf-8-sig'),a['groups'],events,canonical)
  canonical=paragraphs
  if new!=old.decode('utf-8-sig'):outputs[rel]=encoded(old,new)
  md_changes[rel]=ids;members[rel]=rows
 if apply:
  for rel,data in outputs.items():(root/rel).write_bytes(data)
 return {'passed':True,'applied':apply,'groupFields':changed,'mdGroups':md_changes,'memberProjections':members,'onlyGroupFieldsAndReadableProjection':True,'sha256':{rel:hashlib.sha256(data).hexdigest() for rel,data in outputs.items()}}
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--root',default=str(DEFAULT));ap.add_argument('--apply',action='store_true');args=ap.parse_args();print(json.dumps(refresh(args.root,args.apply),ensure_ascii=False,indent=2))
