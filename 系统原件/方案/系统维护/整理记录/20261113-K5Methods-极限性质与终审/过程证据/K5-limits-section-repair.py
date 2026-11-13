from pathlib import Path
import json,hashlib
r=Path('/workspace/math2-k4b-release'); b=r/'系统原件/资料/教学备课母本'; back=Path('/tmp/K5-limits-section-repair-before');back.mkdir(exist_ok=True)
items={
'教师专用预留题/M2-2021-Q01.md':('### 提交后的实际讲解与规范答卷','#### 参考推导与答卷依据（教师使用）'),
'逐题备课/M2-2023-Q11.md':('### 提交后的实际讲解与规范答卷','#### 参考推导与答卷依据（教师使用）'),
'教师专用预留题/M2-2026-Q12.md':('### 提交后的实际讲解与规范答卷','#### 参考推导与答卷依据（教师使用）'),
'教师专用预留题/M2-2020-Q02.md':('### 提交后的实际讲解与规范答卷','#### 参考推导与答卷依据（教师使用）'),
'逐题备课/M2-2023-Q03.md':('### 交流后给的规范参考答卷','#### 参考推导与答卷依据（教师使用）'),
'逐题备课/M2-2016-Q15.md':('## 接手交流后：完整规范参考答卷','### 参考推导与答卷依据（教师使用）'),
'逐题备课/M2-2019-Q09.md':('## 接手交流后：完整规范参考答卷','### 参考推导与答卷依据（教师使用）')}
report=[]
for rel,(old,new)in items.items():
 p=b/rel;raw=p.read_bytes();text=raw.decode('utf-8-sig');ending='\r\n'if'\r\n'in text else'\n'
 token=old+ending;assert text.count(token)==1,(rel,text.count(token));assert new not in text
 replaced=text.replace(token,token+ending+new+ending,1)
 assert replaced.replace(token+ending+new+ending,token,1)==text
 q=back/rel;q.parent.mkdir(exist_ok=True,parents=True);q.write_bytes(raw)
 out=(b'\xef\xbb\xbf'if raw.startswith(b'\xef\xbb\xbf')else b'')+replaced.encode();p.write_bytes(out)
 report.append({'path':str(p.relative_to(r)),'beforeSHA256':hashlib.sha256(raw).hexdigest(),'afterSHA256':hashlib.sha256(out).hexdigest(),'insertedHeading':new,'parentHeading':old,'otherBytesRestorableExactly':True})
rel='逐题备课/M2-2019-Q01.md';p=b/rel;raw=p.read_bytes();text=raw.decode('utf-8-sig');ending='\r\n'if'\r\n'in text else'\n';needle='1. 由 $\\cos x\\to1$';assert text.count(needle)==1;new='### 参考推导与答卷依据（教师使用）';assert new not in text;insertion=new+ending+ending
replaced=text.replace(needle,insertion+needle,1);assert replaced.replace(insertion+needle,needle,1)==text
q=back/rel;q.parent.mkdir(exist_ok=True,parents=True);q.write_bytes(raw);out=(b'\xef\xbb\xbf'if raw.startswith(b'\xef\xbb\xbf')else b'')+replaced.encode();p.write_bytes(out)
report.append({'path':str(p.relative_to(r)),'beforeSHA256':hashlib.sha256(raw).hexdigest(),'afterSHA256':hashlib.sha256(out).hexdigest(),'insertedHeading':new,'parentHeading':'## M2-2019-Q01-WHOLE；正式编号推导之前','otherBytesRestorableExactly':True})
# Each alias must contain real mathematical body before the next same-or-higher heading.
for x in report:
 text=(r/x['path']).read_text(encoding='utf-8-sig');head=x['insertedHeading'];level=len(head)-len(head.lstrip('#'));after=text.split(head+'\n',1)[1];part=[]
 for line in after.splitlines():
  if line.startswith('#')and len(line)-len(line.lstrip('#'))<=level:break
  part.append(line)
 body='\n'.join(part).strip();assert len(body)>150,(x['path'],len(body));assert any(z in body for z in ['\\frac','\\lim','极限','收敛']);x['proofBodyCharacters']=len(body);x['proofStart']=body[:180]
Path('/tmp/K5-limits-section-repair.json').write_text(json.dumps({'authorRepairOnly':True,'notIndependentAcceptance':True,'files':report,'affectedFieldPlan':'/tmp/K5-limits-section-plan-fields.json','sharedJSONWritten':False},ensure_ascii=False,indent=2)+'\n')
for x in report:print(x['path'],x['afterSHA256'],x['proofBodyCharacters'])
