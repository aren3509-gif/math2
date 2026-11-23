#!/usr/bin/env python3
"""Patch only the not-yet-sent Day-3 item17 reissue and draw 3 missing exact 2x2 minor diagrams.
Must run on an isolated maintenance branch. Never alters the 19 historical released lesson files.
"""
from pathlib import Path
from hashlib import sha256
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

root=Path.cwd()
target=root/"发送闸门/会话/草稿/第03天/20-原第17条完整重讲-待独审.md"
original=target.read_bytes()
expected="257e094238ae5438ecd872ffeee9f606a57560c6a4e674217afa27c2a28004f6"
assert sha256(original).hexdigest()==expected, "day3 original 17 draft changed: do not overwrite"
assert subprocess.check_output(["git","branch","--show-current"],text=True).strip().startswith("maintenance/"),"run only maintenance"

directory=root/"发送闸门/备课/第03天/配图"
directory.mkdir(parents=True,exist_ok=True)
fontfile=next((p for p in [
 "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
 "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
 "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
] if os.path.isfile(p)),None)
assert fontfile is not None,"Chinese font is needed for literal, precise instructional grid"
font=lambda n:ImageFont.truetype(fontfile,n)

B=[[1,2],[1,4]]
configs=[
 ("左上",0,0,4,"正",4,2,2),
 ("左下",1,0,2,"负",-2,1,2),
 ("右下",1,1,1,"正",1,1,1)
]
files=[]
for label,r,c,value,sign,cofactor,remain_row,remain_col in configs:
    im=Image.new("RGB",(660,510),"#FFFFFF")
    d=ImageDraw.Draw(im)
    fg="#122438"
    d.rounded_rectangle((10,12,649,494),radius=18,fill="#FBFCFE",outline="#D5DEE8",width=2)
    title=f"取第{r+1}行第{c+1}列的余子式（{label}）"
    d.text((26,22),title,fill=fg,font=font(29))
    d.text((26,73),"红框选位置 · 灰线划去行列 · 绿框是留下的数",fill="#425466",font=font(21))
    left,top=172,130
    dx,dy=135,111
    for row in range(2):
        for col in range(2):
            x=left+col*dx;y=top+row*dy
            deleted=(row==r or col==c)
            fill="#E6E9ED" if deleted else "#DCF5E8"
            d.rounded_rectangle((x,y,x+102,y+92),radius=12,fill=fill)
            if (row,col)==(r,c):
                d.rounded_rectangle((x+2,y+2,x+100,y+90),radius=12,outline="#AD3522",width=6)
            if not deleted:
                d.rounded_rectangle((x+2,y+2,x+100,y+90),radius=12,outline="#047857",width=6)
            value_text=str(B[row][col])
            bb=d.textbbox((0,0),value_text,font=font(58))
            d.text((x+51-(bb[2]-bb[0])/2,y+12),value_text,font=font(58),fill="#13293D")
    # Big matrix brackets
    x0=145; x1=440; y0=121;y1=356
    for ax,dir in [(x0,1),(x1,-1)]:
        d.line([(ax+dir*15,y0),(ax,y0),(ax,y1),(ax+dir*15,y1)],fill=fg,width=4,joint="curve")
    # Gray row / col cancel lines, always across all original cells
    rr=top+r*dy+46
    cc=left+c*dx+51
    d.line([(left-7,rr+22),(left+dx+112,rr-22)],fill="#6B7280",width=4)
    d.line([(cc-17,top-8),(cc+17,top+dy+100)],fill="#6B7280",width=4)
    # Border after gray lines makes selected/preserved cells unambiguous
    selx=left+c*dx;sely=top+r*dy
    d.rounded_rectangle((selx+2,sely+2,selx+100,sely+90),radius=12,outline="#B33527",width=6)
    keepx=left+(1-c)*dx;keepy=top+(1-r)*dy
    d.rounded_rectangle((keepx+2,keepy+2,keepx+100,keepy+90),radius=12,outline="#087B50",width=6)

    msg=f"删第{r+1}行、第{c+1}列；留下原第{remain_row}行第{remain_col}列的 {value}"
    d.text((25,373),msg,font=font(24),fill=fg)
    signed=f"行号+列号={r+c+2}（{'偶数' if sign=='正' else '奇数'}）；代数余子式 = {cofactor}"
    d.text((25,415),signed,font=font(25),fill="#075E47")
    d.text((25,457),"每次都从原矩阵 B 重新划，不沿用上一格。",font=font(21),fill="#445466")
    name=f"第3天-伴随余子式-{label}-逐格划行列.png"
    dst=directory/name
    im.save(dst,optimize=True)
    files.append((label,dst.relative_to(root).as_posix()))
    assert dst.is_file() and dst.stat().st_size>7000,(label,dst)

src=original.decode("utf8")
old_thought=("二阶方阵划掉所选位置的整行和整列，只剩一个数。"
            "先求每个位置的代数余子式，按原位置排好；再定义转置并据此造伴随。"
            "最后把 B 与伴随按两种顺序相乘，判断什么时候能除以行列式。")
new_thought=("要找 B 的逆，需要有一张候选矩阵。\\n"
             "它与 B 的两种乘法顺序，都应得到单位矩阵。\\n\\n"
             "第2天学过代数余子式和行列式展开。\\n"
             "它们能把原矩阵的位置与乘积联系起来。\\n\\n"
             "乘法依照“左行配右列”进行。\\n"
             "原位置的余子式需要互换行号、列号，才对准要乘的列。\\n\\n"
             "候选矩阵还要经过两个乘积的核对。\\n"
             "只有行列式不为零，才允许除以它求逆。")
assert src.count(old_thought)==1,"original thought section different"
src=src.replace(old_thought,new_thought,1)

old_visual_intro=(
"先看原 B 的右上格：框住第1行第2列的2，灰线划去第1行和第2列，绿框留下原 B 左下的1。\n\n"
"![灰线划去原 B 的第1行第2列，绿框留下左下的1](发送闸门/备课/第03天/配图/第3天-代数余子式-划行列.png)\n\n"
"现在四格逐一做，填回的坐标始终是刚才选中的坐标，不是剩下的数原来的坐标："
)
new_visual_intro=(
"每一格都从原 B 重新开始，不能沿用上一个位置已经划过的矩阵。"
"下面四幅图中，红框是本次选的原位置；灰线表示划去哪一行、哪一列；绿框是留下的那一个数。"
"填回的坐标始终是红框所选的位置，不是绿框留下的数原来的坐标："
)
assert src.count(old_visual_intro)==1,"original minor introduction mismatch"
src=src.replace(old_visual_intro,new_visual_intro,1)

bullets={
 "左上":"1. 选左上（第1行第1列，原数1）。划去原 B 的第1行和第1列；剩下原第2行第2列的4。行列号之和是2，取正，所以该位置代数余子式为4，填在左上。",
 "右上":"2. 选右上（第1行第2列，原数2）。划去原 B 的第1行和第2列；剩下原第2行第1列的1。行列号之和是3，取负，所以该位置代数余子式为−1，填在右上。",
 "左下":"3. 选左下（第2行第1列，原数1）。划去原 B 的第2行和第1列；剩下原第1行第2列的2。行列号之和是3，取负，所以该位置代数余子式为−2，填在左下。",
 "右下":"4. 选右下（第2行第2列，原数4）。划去原 B 的第2行和第2列；剩下原第1行第1列的1。行列号之和是4，取正，所以该位置代数余子式为1，填在右下。"
}
images={**dict(files),"右上":"发送闸门/备课/第03天/配图/第3天-代数余子式-划行列.png"}
alts={
"左上":"红框选B左上1，划去第1行和第1列，绿框留下右下4，代数余子式+4",
"右上":"红框选B右上2，划去第1行和第2列，绿框留下左下1，代数余子式−1",
"左下":"红框选B左下1，划去第2行和第1列，绿框留下右上2，代数余子式−2",
"右下":"红框选B右下4，划去第2行和第2列，绿框留下左上1，代数余子式+1"
}
for name,line in bullets.items():
    assert src.count(line)==1,name+" bullet mismatch"
    image=f"![{alts[name]}]({images[name]})"
    src=src.replace(line,line+"\n\n看图：红框选原位置，绿框留余子式数。\n\n"+image,1)
target.write_text(src,encoding="utf8")
assert len([x for x in src.splitlines() if x.startswith("![")])>=4
assert src.count("重发原条：17")==1
print("MATH2_REISSUE_FOUR_GRID="+str(files),flush=True)
print("MATH2_REISSUE_CURRENT_SHA256="+sha256(target.read_bytes()).hexdigest(),flush=True)
print("MATH2_REISSUE_HISTORY_FILES_UNTOUCHED=true",flush=True)
