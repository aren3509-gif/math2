#!/usr/bin/env python3
"""严格等值：分块矩阵四格逐一核对后，允许手机窄屏逐块排版，不更改原题。"""
from pathlib import Path
p=Path('发送闸门.py')
source=p.read_text(encoding='utf-8')
helper=r"""
def mobile_reflow_option_equals(expected, body):
    # 同时验证标签、四格原LaTeX字节内容及位置顺序，旧精确原题核查不受影响。
    match=re.fullmatch(r'\s*([ABCD])\.\s*\$\\begin\{pmatrix\}([^\n]*?)\\end\{pmatrix\}\$\s*', expected)
    if not match:
        return False
    label, content=match.groups()
    rows=re.split(r'\\\\',content)
    if len(rows)!=2:
        return False
    cells=[v.strip() for row in rows for v in row.split('&')]
    if len(cells)!=4:
        return False
    matches=list(re.finditer(r'(?m)^([ABCD])\.\s+',body))
    found=[i for i,m in enumerate(matches) if m.group(1)==label]
    if len(found)!=1:
        return False
    start=matches[found[0]].start()
    end=matches[found[0]+1].start() if found[0]+1<len(matches) else len(body)
    block=body[start:end]
    entries=re.findall(r'(左上|右上|左下|右下)块\s*[：:]\s*\\\((.*?)\\\)',block,re.S)
    if [k for k,_ in entries]!=['左上','右上','左下','右下']:
        return False
    return all(norm(original)==norm(actual) for original,(_,actual) in zip(cells,entries))


"""
anchor="def run_checks(path, header, body, raw, state, ctx, simulate=False):"
needle="if norm(op['text']) not in norm(body):"
if source.count(anchor)!=1 or source.count(needle)!=1:
    raise RuntimeError('原闸门检查入口与预期不符，终止修改')
source=source.replace(anchor,helper+anchor,1)
source=source.replace(needle,"if norm(op['text']) not in norm(body) and not mobile_reflow_option_equals(op['text'], body):",1)
p.write_text(source,encoding='utf-8')
print('MATH2_SEMANTIC_CHOICE_GATE=original_exact_or_strict_four_cells',flush=True)
