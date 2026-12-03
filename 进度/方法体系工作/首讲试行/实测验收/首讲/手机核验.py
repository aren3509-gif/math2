"""以仓库的原生 KaTeX/浏览器程序检查每份首讲、独立题和核答的四种手机宽度。"""
import argparse
import base64
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from 报告输出 import safe_output, write_report
WIDTHS = [320, 360, 390, 430]
MATH = re.compile(r"\$\$(?P<display>[\s\S]+?)\$\$|\$(?P<inline>[^$\n]+?)\$")
IMAGE = re.compile(r"!\[([^]\n]+)\]\(([^)\n]+)\)")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fraction_format(tex):
    if "/" in tex:
        raise ValueError("数学分式须排作横线分式，指数中的分式也须检查")
    for command in re.finditer(r"\\(?:[dt]?frac)(?![A-Za-z])", tex):
        pos = command.end()
        for part in ("分子", "分母"):
            if pos == len(tex) or tex[pos] != "{":
                raise ValueError(f"横线分式的{part}必须有成对花括号")
            depth = 1
            pos += 1
            while pos < len(tex) and depth:
                if tex[pos] == "{": depth += 1
                elif tex[pos] == "}": depth -= 1
                pos += 1
            if depth:
                raise ValueError(f"横线分式的{part}花括号不配对")


def prepare(path, screenshot):
    text = path.read_text(encoding="utf-8")
    formulas = []
    images = []

    def image(m):
        target = (path.parent/m.group(2)).resolve()
        if not target.is_relative_to(ROOT) or target.suffix.lower() != ".svg":
            raise ValueError(f"未识别的本地图 {target.name}")
        images.append({"路径":str(target.relative_to(ROOT)),"SHA256":sha(target)})
        data = base64.b64encode(target.read_bytes()).decode("ascii")
        return f"![{m.group(1)}](data:image/svg+xml;base64,{data})"

    def formula(m):
        display = m.group("display") is not None
        tex = m.group("display") if display else m.group("inline")
        fraction_format(tex)
        key = len(formulas)
        formulas.append({"tex":tex.strip(),"display":display})
        return f"MATHSLOT{key}END"

    text=IMAGE.sub(image,text)
    text=MATH.sub(formula,text)
    if "$" in text:
        raise ValueError(f"有未配对公式标记 {path}")
    if not formulas:
        raise ValueError(f"本项未识别出数学公式 {path}")
    return {"text":text,"formulas":formulas,"path":str(screenshot)},images


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--仓库",type=Path,required=True,help="含发送闸门/手机呈现.cjs的工作树")
    parser.add_argument("--截图目录",type=Path,required=True)
    parser.add_argument("--报告",type=Path,required=True)
    parser.add_argument("--节点命令",default="node")
    parser.add_argument("--仅",nargs="*",help="限定复核文件的短文件名")
    opts=parser.parse_args()
    report = safe_output(opts.报告, opts.仓库)
    renderer=opts.仓库.resolve()/"发送闸门/手机呈现.cjs"
    out=safe_output(opts.截图目录, opts.仓库, directory=True)
    out.mkdir(parents=True,exist_ok=True)
    files=sorted(ROOT.glob("A[0-9][0-9]-*.md"))
    files+=sorted((ROOT/"独立净题").glob("P*.md"))+sorted((ROOT/"教师核答").glob("P*.md"))
    if opts.仅:files=[p for p in files if p.name in opts.仅]
    if not files:raise SystemExit("没有指定的活动资料")
    def measure(p):
        loc=p.relative_to(ROOT).as_posix()
        target=out/(loc.replace("/","-")+".png")
        entry,images=prepare(p,target)
        task=subprocess.run([opts.节点命令,str(renderer)],input=json.dumps({"segments":[entry]},ensure_ascii=False).encode("utf-8"),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        msg=task.stderr.decode("utf-8",errors="replace").strip()
        return {"文件":loc,"材料SHA256":sha(p),"公式数":len(entry["formulas"]),"配图":images,
                "通过":task.returncode==0,"情况":msg,"390像素截图SHA256":sha(target) if task.returncode==0 and target.exists() else None}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(measure,files))
    good=sum(row["通过"] for row in rows)
    result={"视口像素":WIDTHS,"仓库手机呈现程序SHA256":sha(renderer),
            "浏览器":Path(os.environ.get("MATH2_CHROMIUM","Playwright内置Chromium")).name,
            "数学分式":"活动文档所有数学片段先查横线分式及分子分母的花括号，再渲染。",
            "方式":"原生移动视口渲染；按公式个数、原码外露、横向边界与内容高度检查。390像素全幅截图留存。","文件数":len(rows),"通过数":good,"各件":rows}
    write_report(report, result, opts.仓库)
    for row in rows:
        if not row["通过"]:print(row["文件"],row["情况"])
    print(f"{good}/{len(rows)}件通过 {WIDTHS}")
    raise SystemExit(0 if good==len(rows) else 1)


if __name__=="__main__":
    main()
