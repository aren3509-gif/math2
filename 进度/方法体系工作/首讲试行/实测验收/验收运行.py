"""教师后台可重放验收。模拟数据只居于临时目录，正式记录在运行前及写回执后各验一次。"""
import argparse
from copy import deepcopy
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import xml.etree.ElementTree as ET

from 报告输出 import safe_output, write_report
from 首讲放行 import checked_lesson, digest
from 教学判断 import read, available_slots
import 组合模拟 as combo

HERE = Path(__file__).resolve().parent


def refuse(fn, reason=None):
    try:
        fn()
    except (ValueError, OSError) as exc:
        if reason and reason not in str(exc):
            raise AssertionError(f"意外拒绝原因：{exc}；期望 {reason}") from exc
        return str(exc)
    raise AssertionError("有意破坏的输入获得准入")


def live_fingerprint(root):
    folders=["系统原件","作答照片","发送闸门/会话","授课权.json"]
    result={}
    for name in folders:
        path=root/name
        files=sorted(path.rglob("*")) if path.is_dir() else [path]
        acc=hashlib.sha256()
        for f in files:
            if f.is_file() and "__pycache__" not in f.parts and f.suffix!=".pyc":
                acc.update(f.relative_to(root).as_posix().encode()+b"\0"+bytes.fromhex(digest(f)))
        result[name]=acc.hexdigest()
    return result


def normal(text):
    text=unicodedata.normalize("NFKC",text)
    return re.sub(r"[\s\\{}$^_，。；：、,.()（）]","",text)


def json_strings(value):
    if isinstance(value,str):
        yield value
    elif isinstance(value,list):
        for item in value:
            yield from json_strings(item)
    elif isinstance(value,dict):
        for key,item in value.items():
            yield key
            yield from json_strings(item)


def protected_texts(root):
    state=read(root/combo.STATE)["protection"]
    parents=read(root/combo.CATALOG)["parents"]
    reserved=[p for p in parents if p["year"] in state["reservedWholePapers"] or p["id"] in state["specificIndependentParents"]]
    short=set()
    long=set()
    for row in reserved:
        for key in ("verifiedStem","fullStem"):
            stem=normal(row.get(key) or "")
            if 0<len(stem)<48:
                short.add(stem)
            elif stem:
                long.update(stem[i:i+48] for i in range(len(stem)-47))
    return len(parents),len(reserved),short,long


def check_text(text,short,long,name):
    normalized=normal(text)
    if any(stem in normalized for stem in short):
        raise ValueError(f"保护短题完整题文命中：{name}")
    if any(normalized[i:i+48] in long for i in range(len(normalized)-47)):
        raise ValueError(f"保护长片段命中：{name}")


def scan_protection(root):
    count,reserved,short,long=protected_texts(root)
    docs=[p for pattern in ("A*.md","独立净题/*.md","教师核答/*.md") for p in (HERE/"首讲").glob(pattern)]
    for p in docs:
        check_text(p.read_text(encoding="utf8"),short,long,p.name)
    def check_rescue(path):
        check_text(" ".join(json_strings(read(path))),short,long,path.name)
    check_rescue(HERE/"补救任务.json")
    review=read(HERE/"验收/首讲独立审查.json")
    mobile=read(HERE/"首讲/验收/手机实测.json")
    signed={}
    for row in review["files"]:
        for rel,sha in row["assets"].items():
            if rel.startswith("首讲/图/"):
                decision=row["checks"]["保护与暴露"]
                if row["status"]!="通过" or decision["status"]!="通过" or "图" not in decision["证据"] or not row.get("reviewer"):
                    raise ValueError("配图缺逐件独审来源说明")
                signed[rel]=sha
    measured={"首讲/"+x["路径"].replace("\\","/"):x["SHA256"] for item in mobile["各件"] for x in item["配图"]}
    assets={p.relative_to(HERE).as_posix():digest(p) for p in (HERE/"首讲/图").rglob("*") if p.is_file()}
    if assets!=signed or assets!=measured:
        raise ValueError("在用配图与独审、手机渲染指纹不符")
    for rel in assets:
        if Path(rel).suffix.lower()==".svg":
            xml=ET.parse(HERE/rel)
            check_text(" ".join(xml.getroot().itertext()),short,long,rel)
    with tempfile.TemporaryDirectory(prefix="math2-protection-") as tmp:
        sent=Path(tmp)/"隔离补救.json"
        target=min(short,key=len)
        sent.write_text(json.dumps({"练习":["自编前言",target,"后记"]},ensure_ascii=True),encoding="utf8")
        refuse(lambda:check_rescue(sent),"保护短题"); refuse(lambda:check_text("别处"+target,short,long,"短题复写"),"保护短题")
        refuse(lambda:check_text(next(iter(long)),short,long,"长题复写"),"保护长片段")
    return {"全库":count,"保护":reserved,"实查首讲净题及核答":len(docs),"补救任务":True,"图片独审与指纹":assets,
            "短原文数":len(short),"最短纳入字符":len(min(short,key=len)),"短题、补救JSON、长片段负例":3,"命中":0}


# 只在隔离目录生成，22道合成练习与12月18日真实候选完全分开。选项顺序各自保留。
SIM_EXAM = [
("f(x)=4x³，f′(1)等于多少？",["4","8","12","16"],"幂函数求导得12x²，在1处为12。"),
("从0到2积分3x²，定积分值是多少？",["6","8","9","12"],"原函数x³，代上下限为8。"),
("令g(t)=e^(2t)，g′(0)等于多少？",["0","1","2","4"],"链式法则给2e^(2t)，零点取2。"),
("数列(2n+1)/(n+4)的极限是哪一个？",["0","1","2","4"],"分子分母同除n，极限为2。"),
("对x>0，ln(3x)的导数为哪一个？",["3/x","1/x","ln3","x"],"外层导数1/(3x)乘3得1/x。"),
("函数x²−6x在实轴的极小点横坐标是哪一个？",["−3","0","3","6"],"导数2x−6，二阶导2，极小点3。"),
("对角矩阵diag(2,3,5)的行列式是哪一个？",["10","15","25","30"],"对角元相乘为30。"),
("恰有三行两列且两列线性无关，矩阵的秩等于多少？",["0","1","2","3"],"列秩等于独立列数，两列都独立，秩2。"),
("矩阵diag(4,−2)的迹是哪一个？",["−8","2","4","6"],"主对角元4−2=2。"),
("在0处可导的奇函数必有哪条结论？",["函数值为0","导数为0","二阶导必存在","导数处处为正"],"奇性给f(0)=−f(0)，所以f(0)=0。"),
("写出函数sin(2x)在0处的一阶导数。",[],"导数2cos(2x)，在0取2。"),
("计算从0到1的积分∫(1+x)dx。",[],"原函数x+x²/2，代入得3/2。"),
("求行列式[[3,1],[2,2]]的值。",[],"主对角乘积6减副对角乘积2等于4。"),
("已知y′=3x²且y(0)=2，填y(1)。",[],"积分y=x³+C，初值C=2，得3。"),
("求F(x,y)=x²y在(2,3)处的x偏导数。",[],"对x偏导为2xy，在(2,3)得12。"),
("填出从0到π/2的积分∫cos x dx的值。",[],"原函数sin x，代入上限1减0得1。"),
("对f(x)=x³−3x，求它在[−2,2]的最大值并列出全部取等点。",[],"求导3(x²−1)，内点±1；端点函数值−2,2，驻点值2,−2；最大2在−1和2。"),
("计算从0到1的积分∫xe^x dx，说明计算依据。",[],"分部取u=x,dv=e^xdx，边界e减去积分e−1，得1。"),
("研究参数a使x²+ax+4在全体实数上严格为正的范围，并说明端点。",[],"配方(x+a/2)²+4−a²/4，最小值须正，−4<a<4；端点有零值。"),
("解初值问题y′+y=2，y(0)=5，并检验所得解。",[],"乘积分因子e^x，积分得到y=2+Ce^(−x)，初值得C=3；代入微分方程及初值均成立。"),
("求二次型3x²+4xy+3y²的两个主轴系数并判断正定性。",[],"对称矩阵[[3,2],[2,3]]的特征方程(3−λ)²−4=0，系数1、5均正故正定。"),
("解线性方程组2x+y=5、x−y=1，说明解的唯一性并代回检验。",[],"两式相加3x=6，所以x=2、y=1；系数行列式−3非零；原式5与1均满足。")]


def make_exam(base):
    def put(rel,value):
        p=base/rel;p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    catalog=[];usage=[];questions=[];preps=[];slots=[]
    for index,(stem,choices,solution) in enumerate(SIM_EXAM,1):
        year=2097 if index%2 else 2098
        pid=f"M2-{year}-Q{index:02d}";rid=pid+"-WHOLE";kind,score=combo.STANDARD[index-1]
        opts=[{"label":chr(65+i),"text":v} for i,v in enumerate(choices)]
        catalog.append(dict(id=pid,year=year,kind=kind,score=score,questionNumber=index,ranges=[rid],
                            sourceRecordAliases=["SIM-"+pid],legacyKey="SIM:"+str(index),verifiedStem=stem,options=opts,
                            sources=[{"kind":"paper","sha256":("a" if year==2097 else "b")*64}]))
        usage.append(dict(parentId=pid,rangeIds=[rid],initialExposure={"status":"隔离模拟未见","evidence":"隔离模拟初始未阅"},exposureEvents=[],testResults=[]))
        qrel=f"资料/课堂题面/按当课释放/{pid}.md";krel=f"资料/教学备课母本/逐题备课/{pid}.md"
        questions.append(dict(parentId=pid,kind=kind,protected=False,stem=stem,options=opts,path=qrel))
        preps.append(dict(parentId=pid,kind=kind,score=score,protected=False,ranges=[{"id":rid,"steps":[solution],"sourceGapIsolated":False}]))
        bindings={}
        for field,rel,text in (("净题",qrel,stem+"\n"+"\n".join(o["label"]+". "+o["text"] for o in opts)),("核答",krel,solution)):
            dst=base/"系统原件"/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_text("# 隔离同型材料\n\n"+text+"\n",encoding="utf8")
            accompanying=f"{index:02d}-{field}.md";shutil.copyfile(dst,base/accompanying)
            bindings[field]={"路径":accompanying,"sha256":digest(dst)}
        slots.append({"卷内题号":index,"母题":pid,"题型":kind,"分值":score,**bindings})
    # 参照卷只有公开卷型、题号和分值，隔离样本没有收录任何保护题面或答案。
    for index,(kind,score) in enumerate(combo.STANDARD,1):
        catalog.append(dict(id=f"M2-2026-Q{index:02d}",year=2026,kind=kind,score=score,questionNumber=index))
    put(combo.CATALOG,{"parents":catalog});put(combo.USES,{"parents":usage});put(combo.QUESTIONS,{"parents":questions})
    put(combo.KEYS,{"parents":preps});put(combo.S2,{"tasks":{}});put(combo.EVENTS,{"events":[]})
    put(combo.STATE,{"protection":{"specificIndependentParents":[],"reservedWholePapers":[2026]},"formalEvidence":[]})
    return {"编卷会话":"隔离编卷会话-20261204","连续独做分钟":180,"题目":slots}


def exercise_packet():
    with tempfile.TemporaryDirectory(prefix="math2-simulated-exam-") as tmp:
        base=Path(tmp).resolve()
        git=["git","-c","user.name=隔离验收","-c","user.email=isolated@example.invalid","-c","core.autocrlf=false","-C",str(base)]
        def g(*args):
            env={**os.environ,"GIT_AUTHOR_DATE":"2026-12-18T08:00:00+08:00","GIT_COMMITTER_DATE":"2026-12-18T08:00:00+08:00"}
            return subprocess.check_output([*git,*args],stderr=subprocess.DEVNULL,env=env)
        paper=make_exam(base)
        g("init","--quiet");g("add",".");g("commit","-qm","隔离规格基准")
        authority=combo.load_sources(base)
        day=date(2026,12,18)
        proof={"核清日期":day.isoformat(),"编卷会话":paper["编卷会话"],"复核人":"隔离独立核题人","复核会话":"隔离独立会话2",
               "结论":"通过","正式来源SHA256":authority["hashes"],"题单SHA256":combo.object_hash(paper),"逐题":{}}
        for slot in paper["题目"]:
            proof["逐题"][slot["母题"]]={"当日未见":True,"同源未暴露":True,"原题核全":True,"核答核全":True,
                  "逐源说明":"隔离验收逐题对照题面、四选项或所求、解答和模拟历史曝光来源。",
                  "净题SHA256":slot["净题"]["sha256"],"核答SHA256":slot["核答"]["sha256"]}
        formal=base/combo.PROOF;formal.parent.mkdir(parents=True);formal.write_text(json.dumps(proof,ensure_ascii=False),encoding="utf8")
        prev=g("rev-parse","HEAD").decode().strip()
        dx=combo.object_hash({"隔离演练":True,"复核":proof})
        log=base/("发送闸门/会话/流程审查/"+dx+".json");log.parent.mkdir(parents=True)
        log.write_text(json.dumps({"隔离演练":True,"任务摘要":dx,"审查材料":f"流程/{prev}/保存","写稿会话":paper["编卷会话"],
             "审查会话":proof["复核会话"],"审查者稳定号":"隔离测试审查人","逐项":{k:{"结论":"过"} for k in ("流程·T052","流程·R068")}},ensure_ascii=False),encoding="utf8")
        g("add",".");g("commit","-qm","仅在临时仓库的独立验收模拟")
        good=combo.check_packet(day,paper,formal,base,base)
        failed={}
        def trial(name,reason,edit):
            packet,record,src=deepcopy(paper),deepcopy(proof),deepcopy(authority)
            edit(packet,record,src)
            record["题单SHA256"]=combo.object_hash(packet)
            failed[name]=refuse(lambda:combo.check_verified(day,packet,record,src,base),reason)
        first=paper["题目"][0]["母题"];second=paper["题目"][1]["母题"]
        trial("一道150分","题数",lambda p,r,s:p.update(题目=[dict(p["题目"][0],分值=150)]))
        trial("误换题型","题型、顺序或逐题分值",lambda p,r,s:p["题目"][0].update(题型="solution"))
        trial("题分被改","题型、顺序或逐题分值",lambda p,r,s:p["题目"][-1].update(分值=13))
        trial("连续时间被缩短","180分钟",lambda p,r,s:p.update(连续独做分钟=170))
        trial("自审","可区分",lambda p,r,s:r.update(复核会话=p["编卷会话"]))
        trial("母题重复","母题重复",lambda p,r,s:p["题目"][1].update(母题=first))
        trial("无同源重号但同一出处","同源母题重复",lambda p,r,s:s["families"].update({second:s["families"][first]}))
        trial("当日未见证据不全","缺当日逐源",lambda p,r,s:r["逐题"][first].update(当日未见=False))
        trial("初始曝光身份未知","缺当日逐源",lambda p,r,s:s["usage"][first]["initialExposure"].update(status="未知"))
        trial("正式曝光覆盖自报未见","正式接触",lambda p,r,s:s["observed"].add(first))
        trial("冻结材料调包","正式题源字节",lambda p,r,s:p["题目"][0].update(净题=p["题目"][1]["净题"]))
        trial("独立名单母题","同源受保护",lambda p,r,s:s["reserved"].add(first))
        trial("已保护母题的同源副本","同源受保护",lambda p,r,s:s["families"].update({"M2-2026-Q01":s["families"][first]}))
        # 只改变权威整卷年份，不删除候选的曝光证据，也不改变题单内任何一题。
        policy=read(base/combo.STATE);policy["protection"]["reservedWholePapers"].append(2097)
        (base/combo.STATE).write_text(json.dumps(policy),encoding="utf8")
        source_with_reserved_year=combo.load_sources(base)
        signed_reserved=dict(proof,正式来源SHA256=source_with_reserved_year["hashes"])
        failed["整卷年份独立反例"]=refuse(lambda:combo.check_verified(day,paper,signed_reserved,source_with_reserved_year,base),"同源受保护")
        g("restore","--",combo.STATE)
        # 只给第二个父题挂第一题的真实来源别名，通过正式取源函数识别同源。
        cat=read(base/combo.CATALOG);cat["parents"][1]["sourceRecordAliases"].append(cat["parents"][0]["sourceRecordAliases"][0])
        (base/combo.CATALOG).write_text(json.dumps(cat),encoding="utf8")
        aliases=combo.load_sources(base);signed_alias=dict(proof,正式来源SHA256=aliases["hashes"])
        failed["可信题源别名"]=refuse(lambda:combo.check_verified(day,paper,signed_alias,aliases,base),"同源母题重复")
        g("restore","--",combo.CATALOG)
        # 只改变正式用途表，已签题单的“未见”四项仍全部为真。
        use=read(base/combo.USES);use["parents"][0]["exposureEvents"]=[{"event":"模拟已向学生提供"}]
        (base/combo.USES).write_text(json.dumps(use),encoding="utf8")
        exposed=combo.load_sources(base);signed_exposed=dict(proof,正式来源SHA256=exposed["hashes"])
        failed["可信用途记载曝光"]=refuse(lambda:combo.check_verified(day,paper,signed_exposed,exposed,base),"正式接触")
        g("restore","--",combo.USES)
        student=read(base/combo.STATE)
        student["formalEvidence"]=[{"id":"SIM-已做","event":"SIM-已教","task":"仅在隔离目录的原题作答"}]
        (base/combo.STATE).write_text(json.dumps(student),encoding="utf8")
        (base/combo.EVENTS).write_text(json.dumps({"events":[{"id":"SIM-已教","rangeIds":[first+"-WHOLE"]}]}),encoding="utf8")
        from_class=combo.load_sources(base);sig=dict(proof,正式来源SHA256=from_class["hashes"])
        failed["由正式作答事件定位原题曝光"]=refuse(lambda:combo.check_verified(day,paper,sig,from_class,base),"正式接触")
        g("restore","--",combo.STATE,combo.EVENTS)
        failed["提前核卷"]=refuse(lambda:combo.check_packet(date(2026,12,4),paper,formal,base,base),"仅在12月18日")
        failed["外来曝光表"]=refuse(lambda:combo.check_packet(day,paper,base/"未签台账.json",base,base),"当日单独保存")
        formal.write_text(json.dumps(dict(proof,复核人="后来改名")),encoding="utf8")
        failed["签后改表"]=refuse(lambda:combo.check_packet(day,paper,formal,base,base),"单独保存")
        g("restore","--",combo.PROOF)
        # 同一批仍保留冻结来源表，仅撤去独立流程回执；其余输入全部齐备。
        g("rm","--quiet",log.relative_to(base).as_posix());g("commit","-q","--amend","--no-edit")
        failed["缺正式独立回执"]=refuse(lambda:combo.check_packet(day,paper,formal,base,base),"独立流程回执")
        return {"隔离完整试卷":good,"独立反例":failed,"真实12月18日题单":"未组卷、未发卷；到当日按实际曝光和保存独审记录核实"}


def test_output(repo):
    cases=[repo/combo.STATE,repo/"系统原件/学习记录/测试输出.json",repo/"作答照片/测试输出.json",
           repo/"授课权.json",repo/"发送闸门/会话/测试输出.json",repo/".git/测试输出.json",repo/"教学程序误投.json"]
    for target in cases:
        refuse(lambda p=target:safe_output(p,repo),"正式" if ".git" not in target.parts else "版本记录")
    refuse(lambda:safe_output(repo/"系统原件/学习记录/截图",repo,directory=True),"正式")
    with tempfile.TemporaryDirectory() as tmp:
        outside=Path(tmp)/"回执.json";write_report(outside,{"隔离":True},repo)
        refuse(lambda:write_report(outside,{"改写":True},repo),"尚未存在")
        assert read(outside)=={"隔离":True}
        fake=Path(tmp)/"带正式标志的隔离项目"
        original=fake/combo.STATE;original.parent.mkdir(parents=True)
        original.write_bytes(b'{"test-sentinel":true}')
        (fake/"发送闸门.py").write_bytes(b"# isolated\n")
        cases_cli={
            "总验报告":("验收运行.py","--repo",fake,"--out",original),
            "行为实测报告":("行为实测.py","--repo",fake,"--out",original),
            "冷启动报告":("恢复/冷启动实测.py","--repo",fake,"--receipt",original),
            "数学报告":("首讲/数学复算.py","--报告",original),
            "手机报告":("首讲/手机核验.py","--仓库",fake,"--截图目录",Path(tmp)/"新截图","--报告",original),
            "手机截图":("首讲/手机核验.py","--仓库",fake,"--截图目录",fake/"作答照片/新截图","--报告",Path(tmp)/"新手机.json")}
        for name,(script,*args) in cases_cli.items():
            proc=subprocess.run([sys.executable,"-X","utf8","-B",str(HERE/script),*map(str,args)],capture_output=True)
            if proc.returncode==0 or "正式仓库" not in proc.stderr.decode("utf8","replace"):
                raise AssertionError(f"{name}没有在计算或写入之前以正确理由拒绝：{proc.stderr[-300:]!r}")
        assert original.read_bytes()==b'{"test-sentinel":true}' and not (fake/"作答照片").exists()
    return {"拒绝正式文件及新路径":len(cases),"拒绝截图目录":True,"拒绝覆盖旧回执":True,
            "六项真实命令误投隔离哨兵":list(cases_cli)}


def remaining_capacity(plan,timing,first):
    """用正式调度准入查每个槽还可承诺几分钟。未知占窗的槽按不可承诺计。"""
    ledger=[]
    for row in plan["逐日"]:
        day=row["日期"]
        if day<first:
            continue
        for slot,cap in plan["窗口"][row["窗口"]].items():
            lo,hi=0,cap
            while lo<hi:
                mid=(lo+hi+1)//2
                try:
                    available_slots(plan,timing,[{"日期":day,"容量槽":slot,"分钟":mid}])
                    lo=mid
                except ValueError:
                    hi=mid-1
            ledger.append({"日期":day,"槽":slot,"原窗":cap,"已核可分配":lo})
    return {"口径":"逐槽核真实占窗和未结预约；未知占窗所在槽不承诺分钟。",
            "截至查询日含当日的原窗":sum(x["原窗"] for x in ledger),
            "截至查询日含当日的可承诺分钟":sum(x["已核可分配"] for x in ledger),"逐槽":ledger}


def run(root):
    from 行为实测 import suite
    from 整卷调度实测 import test_exam
    before=live_fingerprint(root)
    output=test_output(root)
    math=subprocess.run([sys.executable,"-B",str(HERE/"首讲/数学复算.py")],check=True,capture_output=True)
    mobile=read(HERE/"首讲/验收/手机实测.json")
    assert mobile["文件数"]==mobile["通过数"]==30 and mobile["视口像素"]==[320,360,390,430]
    rows=[checked_lesson(f"A{i:02}",HERE,root) for i in range(1,11)]
    first_cli=subprocess.run([sys.executable,"-X","utf8","-B",str(HERE/"首讲取用反例.py"),"--repo",str(root)],
                             check=True,capture_output=True)
    first_results=json.loads(first_cli.stdout)
    assert first_results["正例数"]>=14 and first_results["反例数"]>=39
    with tempfile.TemporaryDirectory() as tmp:
        box=Path(tmp)
        shutil.copytree(HERE/"首讲",box/"首讲")
        shutil.copytree(HERE/"验收",box/"验收")
        receipt=box/"验收/首讲独立审查.json"
        target=box/rows[7]["path"];old=target.read_bytes();target.write_bytes(old+"\n故任意一点均有 f′=0。".encode())
        refuse(lambda:checked_lesson("A08",box,root));target.write_bytes(old)
        original=receipt.read_bytes();rv=read(receipt)
        rv["files"][0]["checks"]["前置与条件"]["status"]="退回";receipt.write_text(json.dumps(rv),encoding="utf8")
        refuse(lambda:checked_lesson("A01",box,root));receipt.write_bytes(original)
        rv=read(receipt);rv["files"][0]["assets"]=rv["files"][1]["assets"];rv["files"][0]["net_question"]=rv["files"][1]["net_question"]
        receipt.write_text(json.dumps(rv),encoding="utf8");refuse(lambda:checked_lesson("A01",box,root))
        receipt.unlink();refuse(lambda:checked_lesson("A01",box,root))
    result=suite(root)
    plan=read(root/"进度/方法体系工作/首讲试行/17天应试日表.json")
    timing=read(root/"系统原件/学习记录/每日实际用时.json")
    stamp=lambda n:{"日期":"2026-12-05","容量槽":"提取","分钟":n}
    # 常规日按槽核；用户2026-12-05给的一次性容量授权另测，不让它改变常规日的反例。
    usual={k:v for k,v in timing.items() if k!="一次性容量授权"}
    assert available_slots(plan,usual,[stamp(8)])[("2026-12-05","提取")]==8
    refuse(lambda:available_slots(plan,usual,[stamp(21)]))
    refuse(lambda:available_slots(plan,usual,[dict(stamp(1),日期="2026-12-03")]))
    grant=timing.get("一次性容量授权",{}).get("2026-12-05")
    if grant:
        assert available_slots(plan,timing,[stamp(21)])[("2026-12-05","提取")]==21
        refuse(lambda:available_slots(plan,timing,[stamp(grant["上限分钟"]+1)]),"一次性授权")
        refuse(lambda:available_slots(plan,timing,[dict(stamp(1),日期="2026-12-03")]))
    caps=[sum(plan["窗口"][d["窗口"]].values()) for d in plan["逐日"] if d["日期"]>="2026-12-04"]
    assert len(caps)==16 and sum(caps)==4620 and caps[0]==300 and sum(caps[1:])==4320
    protection=scan_protection(root)
    combo_evidence=exercise_packet()
    exam_evidence=test_exam(root)
    remaining=remaining_capacity(plan,timing,"2026-12-04")
    isolated={"天":{"3":{"应试片段":[{"日期":"2026-12-04","容量槽":"提取","占窗分钟":10,
                 "复验安排":[{"编号":"隔离未来预约","到期":"2026-12-05","容量槽":"提取","预约分钟":14}]}]}}}
    reduced=remaining_capacity(plan,isolated,"2026-12-04")
    assert reduced["截至查询日含当日的可承诺分钟"]==sum(caps)-24
    remaining["隔离对照"]={"原窗":sum(caps),"实际占窗":10,"未结预约":14,"扣后可承诺":sum(caps)-24}
    with tempfile.TemporaryDirectory() as tmp:
        receipt=Path(tmp)/"D.json"
        subprocess.run([sys.executable,"-B",str(HERE/"恢复/冷启动实测.py"),"--repo",str(root),"--receipt",str(receipt)],check=True)
        recovery=read(receipt)
    if before!=live_fingerprint(root):
        raise RuntimeError("测试前后正式原件、学习、课堂或权限的字节发生变化")
    return dict(result,A={"通过":len(rows),"材料":[r["path"] for r in rows],"手机实测":30,"视口":mobile["视口像素"],
                         "符号复算程序退出码":math.returncode,"负例":["改坏证明","漏条件","错挂另一净题与核答","缺独审"]},
                D=recovery,保护=protection,组合卷=combo_evidence,三年整卷调度=exam_evidence,测试输出隔离=output,
                首讲原生取用正反例=first_results,实耗与预约扣减后=remaining,
                日历计划上限={"含查询日":sum(caps),"查询日":caps[0],"之后":sum(caps[1:]),"口径":"原日表计划上限，实际与预约见当日用时及容量账"},
                测试前后正式原件指纹=before,正式学习证据污染=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    root=args.repo.resolve()
    try:
        output=safe_output(args.out,root) if args.out else None
        summary=run(root)
        if output:
            write_report(output,summary,root)
        if live_fingerprint(root)!=summary["测试前后正式原件指纹"]:
            raise RuntimeError("回执输出后正式原件字节变化，不能签收。")
        print("通过。首讲、适配、补救、恢复、教学链、保护、独立整卷及输出后正式原件均已复核。")
    except (OSError, ValueError, RuntimeError, AssertionError, subprocess.CalledProcessError) as exc:
        parser.exit(1,"教师实测未通过："+str(exc)+"\n")
