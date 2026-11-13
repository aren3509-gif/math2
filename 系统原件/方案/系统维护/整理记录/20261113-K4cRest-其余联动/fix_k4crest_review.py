from pathlib import Path
import json,subprocess
w=Path('/workspace/math2-main-check');r=w/'系统原件/资料/教学备课母本';n=r/'N1训练与补救'
def rd(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def wr(p,x):
 b=p.read_bytes();s=json.dumps(x,ensure_ascii=False,indent=2)+'\n';p.write_bytes((b'\xef\xbb\xbf' if b.startswith(b'\xef\xbb\xbf') else b'')+s.replace('\n','\r\n' if b'\r\n' in b else '\n').encode())
x=rd(n/'S2训练任务.json');tasks={a['taskId']:a for a in x['tasks']}
labels={
'S2-O03':['独立读全原问','分清任意常数部分与给定特解','用两解之差说明任意常数部分属于齐次解','由重复负指数模式读出二重特征根','展开特征多项式并对应系数a、b','取任意常数为零得到给定特解','求该特解的一阶与二阶导数','代入已定a、b的原方程以确定右端系数c','以两个齐次基解代回核根型与系数','分清非齐次特解与特征根，不额外添加第三个根','核全部参数及所选选项','完整提交与核答反馈'],
'S2-O05':['读题识别齐次比值结构，写y=xu及y′=u+xu′','核合法区间与分离时不丢常值支，再积分并定常数','还原二次关系，由初值选择正确单值分支','代回原方程与初值，核根号正性及局部条件','反馈'],
'S2-O08':['完整读题，分清u与y两种输出及两点条件','展开ue^x的一二阶导，代回消去u并核e^x非零','令v=u′，按非奇点区间求积分因子及v，保K=0','积分得到u一般式，代两点条件确定A/B并还原y2','写y的两常数通解，用比值导数核独立性及非奇点区间完备性','核奇点1/2与本通解的有效非奇点区间，复核参数及两点条件；只说明全轴拼接须另证，匹配证明留教师备查，不作本次必交','代回原方程、核全部输出，完整批改反馈与规范表达'],
'S2-O11':['独立读全原问，分清任一解、半轴与通常反常积分','按已教根型核每个解可积当且仅当两根实部负的适用条件','用实系数二阶规则代入p、q，写出严格不等式','取参数条件交集，并区分半轴可积与全轴有界','用零根常数解和纯虚根余弦解分别核两个端点','核选项与量词，逐模积分只作规则依据或兜底，不重复要求全部长积分','完整提交与核答反馈']}
for tid,arr in labels.items():
 seq=tasks[tid]['minuteBreakdown'];assert len(seq)==len(arr),(tid,len(seq),len(arr))
 for row,label in zip(seq,arr):row['action']=label
wr(n/'S2训练任务.json',x)
x=rd(n/'训练执行索引.json');a=next(v for v in x['retests'] if v.get('eventId',v.get('retestEventId'))=='D17-retest-04');a['RF7FullPractice']['minuteBreakdown']=tasks['S2-O08']['minuteBreakdown']
old='非奇点区间与全轴二阶可导延拓边界';new='说明非奇点区间适用边界；全轴拼接须另证，证明仅作教师备查，不作本次必交'
a['RF7FullPractice']['requiredOutputs']=[v.replace(old,new) for v in a['RF7FullPractice']['requiredOutputs']]
for part in a['parts']:
 if isinstance(part.get('requiredOutputs'),str):part['requiredOutputs']=part['requiredOutputs'].replace(old,new)
wr(n/'训练执行索引.json',x)
# 复原未改I05行的原混合换行，而非全文件转码。
p=r/'同型训练索引.md';base=subprocess.check_output(['git','-C',str(w),'show','61d54dac93680d1b2c5daebaa42b9f674d3231f8:'+p.relative_to(w).as_posix()]);oldline=next(v for v in base.splitlines(keepends=True) if v.startswith('范围专用框架'.encode()) and b'M2-2020-Q03-WHOLE' in v);data=p.read_bytes();current=next(v for v in data.splitlines(keepends=True) if v.startswith('范围专用框架'.encode()) and b'M2-2020-Q03-WHOLE' in v);assert current.rstrip(b'\r\n')==oldline.rstrip(b'\r\n');p.write_bytes(data.replace(current,oldline,1))
# 几何稿未配对的显示公式标记。
p=r/'主干方法/几何积分与物理应用.md';data=p.read_bytes();bad='$$斜长不能当竖直深度。'.encode();assert bad in data;p.write_bytes(data.replace(bad,'斜长不能当竖直深度。'.encode()))
print('ODE-C01/C02/C03/F01及几何公式标记已修，所有minute原值保留')
