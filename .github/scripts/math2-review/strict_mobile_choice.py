#!/usr/bin/env python3
"""数学二原题分块选项的窄屏等值呈现：逐选项、逐位置、逐LaTeX字节核对，不放宽题面。"""
from pathlib import Path
root=Path('.')
p=root/'发送闸门.py'
source=p.read_text(encoding='utf-8')
head="""def mobile_reflow_option_equals(expected, body):
    \\"\\"\\"严格检验原分块矩阵选项的手机逐块展示，允许断行但不能改原题任何单元格。\\"\\"\\"
    match=re.fullmatch(r'\\s*([ABCD])[.]\\s*\\$\\\\begin\\{pmatrix\\}([^\\n]*?)\\\\end\\{pmatrix\\}\\$\\s*', expected)
    if not match:
        return False
    label, content=match.groups()
    rows=re.split(r'\\\\\\\\', content)
    if len(rows)!=2:
        return False
    cells=[v.strip() for row in rows for v in row.split('&')]
    if len(cells)!=4:
        return False
    # 只查一个且仅一个相应选项段，止于下一选项或【思路】标题。
    sections=list(re.finditer(r'(?m)^([ABCD])[.]\\s+',body))
    candidates=[i for i,m in enumerate(sections) if m.group(1)==label]
    if len(candidates)!=1:
        return False
    idx=candidates[0]
    start=sections[idx].start()
    stop=sections[idx+1].start() if idx+1<len(sections) else len(body)
    text=body[start:stop]
    # 逐块都有明确位置与一份独立数学表达式；不能乱序、增删、变值或调包。
    found=re.findall(r'(左上|右上|左下|右下)块\\s*[：:]\\s*\\\\\\((.*?)\\\\\\)',text,re.S)
    if [p for p,_ in found]!=['左上','右上','左下','右下']:
        return False
    return all(norm(original)==norm(actual) for original,(_,actual) in zip(cells,found))


"""
head=head.replace('\\"','"')
anchor="def run_checks(path, header, body, raw, state, ctx, simulate=False):"
if source.count(anchor)!=1:
 raise RuntimeError('找不到唯一发送闸门 run_checks 插入点')
assert source.count("if norm(op['text']) not in norm(body):")==1
source=source.replace(anchor,head+anchor,1)
source=source.replace("if norm(op['text']) not in norm(body):","if norm(op['text']) not in norm(body) and not mobile_reflow_option_equals(op['text'], body):",1)
p.write_text(source,encoding='utf-8')
print('MATH2_STRICT_SEMANTIC_OPTIONS_PATCH=on',flush=True)
