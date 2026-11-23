#!/usr/bin/env python3
"""修订第3天真实手机超宽式：不改已发旧稿、不丢题目选项。仅作用当前未发稿或独立再版。"""
from pathlib import Path
import re
import 发送闸门 as gate
root=gate.ROOT
day=root/'发送闸门/备课/第03天'
changed=[]

def patch(rel,fn):
 p=day/rel
 raw=p.read_text(encoding='utf-8')
 head,sep,body=raw.partition('\n---\n')
 assert sep and head.startswith('---\n'),p
 fixed=fn(body)
 if fixed==body: raise RuntimeError('预期手机宽度修订没有找到目标：'+str(p))
 p.write_text(head+sep+fixed,encoding='utf-8')
 changed.append(rel)

def split_joint_blocks(body):
 # KaTeX同排多个完整矩阵，拆成多个完整竖排公式以适应320px。
 def replace_block(m):
  entire=m.group(0)
  core=m.group(1)
  if not re.search(r',\s*\\(?:qquad|quad)\b',core):
   return entire
  pieces=re.split(r',\s*\\(?:qquad|quad)\s*',core)
  if len(pieces)<2:return entire
  return '\n\n'.join(r'\['+'\n'+piece.strip().rstrip(',.。')+'\n'+r'\]' for piece in pieces)
 return re.sub(r'\\\[\s*(.*?)\s*\\\]',replace_block,body,flags=re.S)

def wide_choices(body):
 # 原题A-D均为2x2分块选项，按四块原位置竖排。每格原LaTeX字节不改。
 pattern=re.compile(r'(?m)^([ABCD])\.\s*\$(\\begin\{pmatrix\}(.*?)\\end\{pmatrix\})\$\s*$',re.S)
 found=[]
 def replace(m):
  letter=m.group(1)
  inside=m.group(3)
  rows=re.split(r'\\\\',inside)
  if len(rows)!=2:raise RuntimeError('选项'+letter+'矩阵不是二行')
  cells=[r.strip() for row in rows for r in row.split('&')]
  if len(cells)!=4:raise RuntimeError('选项'+letter+'分块不是四格：'+str(cells))
  found.append(letter)
  # 手机渲染器随后把行内公式按原规则展开，每格都是合法完整公式。
  return letter+'. 按左上、右上、左下、右下四个分块依次读取：\n'+\
   '\n\n'.join(name+'块：'+r'\('+val+r'\)' for name,val in zip(('左上','右上','左下','右下'),cells))
 # 非贪婪范围，避免跨选项: 按行匹配每道选项
 pattern=re.compile(r'(?m)^([ABCD])\.\s*\$(\\begin\{pmatrix\}([^\n]*?)\\end\{pmatrix\})\$\s*$')
 updated=pattern.sub(replace,body)
 if sorted(found)!=['A','B','C','D']:raise RuntimeError('分块题四选项未完整匹配：'+str(found))
 lead='原题选项各是二行二列的分块矩阵。为适合手机窄屏，下面保留每个选项原有四块的准确值和位置，按左上、右上、左下、右下逐块竖排；原题选项含义不变。\n\n'
 return updated.replace('【思路】',lead+'【思路】',1)

def fix05(body):
 # 已拆分的 C、D 使用 \[...\]，原样保留；把较长的连等式按真正推导分两行。
 old="$$\n1=|AA^{-1}|=|A||A^{-1}|.\n$$"
 new="$$\n1=|AA^{-1}|\n$$\n\n$$\n|AA^{-1}|=|A||A^{-1}|.\n$$"
 if old not in body:
  raise RuntimeError('05原有伴随等式未找到，避免修改不对应原稿')
 return body.replace(old,new,1)

def fix26(body):
 return split_joint_blocks(wide_choices(body))

def fix53(body):
 text=split_joint_blocks(body)
 old=r'\['+'\n'+r'|\lambda E-J|=|\lambda E-K|=(\lambda-2)^2.'+'\n'+r'\]'
 new=(r'\['+'\n'+r'|\lambda E-J|=(\lambda-2)^2'+'\n'+r'\]'
      +'\n\n'+r'\['+'\n'+r'|\lambda E-K|=(\lambda-2)^2'+'\n'+r'\]')
 if old not in text:
  raise RuntimeError('53号特征多连等式不存在或已更新，停止以免错改')
 return text.replace(old,new,1)

# 教师侧核答必须覆盖接手①和②，不能只有伴随而漏掉逆。
p10=day/'再版/10-D03-concept-03-5-讲解.md'
source=p10.read_text(encoding='utf-8')
old_answer=r'接手答案：\begin{pmatrix}3&-1\\-4&2\end{pmatrix}'
new_answer=('接手答案：①行列式2，代数余子式矩阵[[3,-4],[-1,2]]；'
            '②伴随[[3,-1],[-4,2]]，逆[[3/2,-1/2],[-2,1]]')
if source.count(old_answer)!=1:
 raise RuntimeError('教师答案来源变化，未作实核不能改写')
source=source.replace(old_answer,new_answer,1)
assert source.count('核算：伴随([[2,1],[4,3]]) == [[3,-1],[-4,2]]')==1
source=source.replace('核算：伴随([[2,1],[4,3]]) == [[3,-1],[-4,2]]',
 '核算：行列式([[2,1],[4,3]]) == 2\n'
 '核算：伴随([[2,1],[4,3]]) == [[3,-1],[-4,2]]\n'
 '核算：逆([[2,1],[4,3]]) == [[F(3,2),F(-1,2)],[-2,1]]',1)
p10.write_text(source,encoding='utf-8')
changed.append('再版/10-D03-concept-03-5-讲解.md（仅教师侧答案与核算）')

patch('再版/05-D03-concept-03-2-讲解.md',fix05)
patch('修订/26-D03-question-06-1-讲解.md',fix26)
patch('修订/31-D04-concept-02-4-讲解.md',split_joint_blocks)
patch('修订/53-D06-concept-02-8-讲解.md',fix53)
drafts=gate.prepared_drafts(day)
if len(drafts)!=63:raise RuntimeError('修订后备课数量变化')
issues=gate.validate_day_materials(gate.preparation_plan(3),drafts)
if issues:raise RuntimeError('修订后日表结构不合规：'+str(issues))
print('MATH2_MOBILE_PATCH='+str(changed),flush=True)
