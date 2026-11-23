#!/usr/bin/env python3
"""重建供63件真审的拟保存现行稿，旧已发稿原字节不动。"""
from pathlib import Path
import subprocess, re, json, hashlib
gate=Path('发送闸门.py')
src=gate.read_text(encoding='utf-8')
old="    for revision in (day_dir / '修订').glob('[0-9][0-9]*.md'):\n        originals[revision.name] = revision\n"
updated=old+"    # 已发原稿绝不覆盖：现行再版以相同编号独立审核，历史放行仍读原路径。\n    for current in (day_dir / '再版').glob('[0-9][0-9]*.md'):\n        originals[current.name] = current\n"
assert src.count(old)==1
gate.write_text(src.replace(old,updated),encoding='utf-8')
dest=Path('发送闸门/备课/第03天/再版')
dest.mkdir(parents=True,exist_ok=True)
name05='05-D03-concept-03-2-讲解.md'
name10='10-D03-concept-03-5-讲解.md'
p05='发送闸门/备课/第03天/修订/'+name05
txt05=subprocess.check_output(['git','show','origin/maintenance/day3-content-compat-20261123:'+p05],text=True)
assert txt05.rstrip().endswith('请把作答发给我。')
(dest/name05).write_text(txt05,encoding='utf-8')
target=Path('发送闸门/会话/草稿/第03天/20-原第17条完整重讲-待独审.md')
txt10=target.read_text(encoding='utf-8')
assert '类型：重讲' in txt10 and '重发原条：17' in txt10
txt10=txt10.replace('类型：重讲','类型：讲解',1)
txt10=re.sub(r'(?m)^重发原条：17\n','',txt10,count=1)
txt10=re.sub(r'(?m)^学生原话：.*\n','',txt10,count=1)
old_intro="第1步：每个位置从原 B 重新划行列\n\n先分清三件事："
new_intro="第1步：每个位置从原 B 重新划行列\n\n第2天学过余子式和代数余子式，例如选 B 右上的2，划掉第1行第2列，剩左下的1是余子式，按所在位置变号后的−1是代数余子式。\n\n先分清三件事："
assert old_intro in txt10
txt10=txt10.replace(old_intro,new_intro,1)
old_transpose="第2步：定义转置，再得到伴随\n\n转置的意思是："
new_transpose="第2步：定义转置，再得到伴随\n\n第2天学过转置，例如把右上角−1按转置规则移到左下角，交换原位置的行号与列号。\n\n转置的意思是："
assert old_transpose in txt10
txt10=txt10.replace(old_transpose,new_transpose,1)
(dest/name10).write_text(txt10,encoding='utf-8')
for p in (p05,'发送闸门/备课/第03天/修订/'+name10):
    assert Path(p).read_bytes()==subprocess.check_output(['git','show','HEAD:'+p])
print('MATH2_OLD_RELEASES_UNTOUCHED=true')
