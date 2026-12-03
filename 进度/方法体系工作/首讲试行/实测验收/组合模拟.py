"""教师按12月18日当时保存的曝光与独审记录，核实一张22题、150分、180分钟的数二组合卷。"""
import argparse
import hashlib
import json
import re
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

CATALOG = "系统原件/资料/数据/原题与小问总表.json"
USES = "系统原件/资料/数据/题目用途表.json"
QUESTIONS = "系统原件/资料/课堂题面/题面索引.json"
KEYS = "系统原件/资料/教学备课母本/逐题教师备课.json"
STATE = "系统原件/学习记录/系统状态.json"
EVENTS = "系统原件/方案/覆盖与容量/逐日执行事件.json"
S2 = "系统原件/资料/教学备课母本/N1训练与补救/S2训练实证.json"
STANDARD = [("choice", 5)] * 10 + [("fill", 5)] * 6 + [("solution", 10)] + [("solution", 12)] * 5
PROOF = "进度/方法体系工作/首讲试行/组合模拟逐源复核/2026-12-18.json"
FIND_IDS = re.compile(r"M2-(\d{4})-Q(\d{2})|(?<!\d)(20\d{2})\s*(?:年(?:第)?\s*|[Qq])\s*(\d{1,2})(?:题|问)?")
KINDS = {"开场","讲解","重讲","答疑","核答","净题","收口"}


def read(path):
    return json.loads(Path(path).read_bytes().decode("utf-8-sig"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def object_hash(obj):
    return digest(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def within(root, label):
    raw = Path(label)
    result = (root / raw).resolve()
    require(not raw.is_absolute() and ".." not in raw.parts and result.is_relative_to(root) and result.is_file(),
            "指定的题面、核答或复核材料不在核准目录内")
    return result


def mentioned(value):
    found=set()
    if isinstance(value, str):
        for m in FIND_IDS.finditer(value):
            a,b,c,d=m.groups()
            found.add(f"M2-{a or c}-Q{int(b or d):02d}")
    elif isinstance(value,list):
        for item in value:
            found.update(mentioned(item))
    elif isinstance(value,dict):
        for key,item in value.items():
            found.update(mentioned(key));found.update(mentioned(item))
    return found


def load_sources(repo):
    """程序自己打开固定权威材料。一份随卷填写的“未见”不能抹去历史。"""
    root=Path(repo).resolve()
    hashes={}
    def read_fixed(path):
        data=within(root,path).read_bytes()
        hashes[path]=digest(data)
        return json.loads(data.decode("utf-8-sig"))
    parents={r["id"]:r for r in read_fixed(CATALOG)["parents"]}
    reference=sorted((r for r in parents.values() if r["year"]==2026),key=lambda row:row["questionNumber"])
    require([(r["kind"],r["score"]) for r in reference]==STANDARD and
            [r["questionNumber"] for r in reference]==list(range(1,23)),"仓库当届卷型元数据与22题分值结构不符")
    usage={r["parentId"]:r for r in read_fixed(USES)["parents"]}
    questions={r["parentId"]:r for r in read_fixed(QUESTIONS)["parents"]}
    prep={r["parentId"]:r for r in read_fixed(KEYS)["parents"]}
    state=read_fixed(STATE)
    policy=state["protection"]
    events={r["id"]:r for r in read_fixed(EVENTS)["events"]}
    observed=mentioned(read_fixed(S2).get("tasks",{}))
    def add_event(eid):
        observed.update(mentioned(events.get(eid,{}).get("rangeIds",[])))
    for key in ("formalEvidence","sessionEvidence","teachingInteractionEvents"):
        for row in state.get(key, []):
            observed.update(mentioned(row))
            add_event(row.get("event"))
    # 已放行但尚待实收的题面也不能从“无学习结论”推作未曝光。
    for path in sorted((root/"发送闸门/会话").glob("第*天.json")):
        saved=read_fixed(path.relative_to(root).as_posix())
        for row in saved.get("归档放行",[])+saved.get("放行",[]):
            if row.get("类型") in KINDS:
                add_event(row.get("事件"))
                for key in ("原题","学生原答","学生提问","学生原话"):
                    observed.update(mentioned(row.get(key)))
    for pid,row in usage.items():
        if row.get("exposureEvents") or row.get("testResults"):
            observed.add(pid)
    pool={pid:pid for pid in parents}
    def group(pid):
        while pool[pid]!=pid:
            pool[pid]=pool[pool[pid]]
            pid=pool[pid]
        return pid
    previous={}
    for pid,row in parents.items():
        # 同一原题的小问、别名、同一原卷同题号码和完全相同的核准题干共用身份。
        tokens={("parent",pid)}
        tokens.update(("alias",str(v)) for v in row.get("sourceRecordAliases",[]))
        if row.get("legacyKey"):
            tokens.add(("legacy",row["legacyKey"]))
        tokens.update(("range",str(v)) for v in row.get("ranges",[]))
        for item in row.get("sources",[]):
            if item.get("kind")=="paper" and item.get("sha256"):
                tokens.add(("paper",item["sha256"],row["questionNumber"]))
        stem="".join((row.get("verifiedStem") or "").split())
        if stem:
            tokens.add(("stem",digest(stem.encode())))
        for token in sorted(tokens):
            other=previous.setdefault(token,pid)
            pool[group(pid)]=group(other)
    families={pid:group(pid) for pid in parents}
    reserved=set(policy["specificIndependentParents"])
    reserved.update(pid for pid,row in parents.items() if row["year"] in policy["reservedWholePapers"])
    return dict(root=root,parents=parents,usage=usage,questions=questions,prep=prep,observed=observed,
                reserved=reserved,families=families,hashes=hashes)


def check_verified(day,paper,proof,source,base):
    require(day==date(2026,12,18),"仅在12月18日按届时台账核卷")
    require(type(paper.get("连续独做分钟")) is int and paper["连续独做分钟"]==180,"整卷需连续独做180分钟")
    slots=paper.get("题目",[])
    require(len(slots)==22,"卷型题数须为22")
    require(all(type(i.get("卷内题号")) is int for i in slots) and
            [i.get("卷内题号") for i in slots]==list(range(1,23)),"卷内题号须从1至22且不重复")
    require(proof.get("核清日期")==day.isoformat() and proof.get("结论")=="通过",
            "缺当日逐源独审结论")
    author=paper.get("编卷会话"); reviewer=proof.get("复核会话")
    require(isinstance(author,str) and author.strip() and isinstance(reviewer,str) and reviewer.strip()
            and author.strip().casefold()!=reviewer.strip().casefold() and proof.get("复核人")
            and proof.get("编卷会话")==author,"编卷人与独立复核会话须可区分")
    require(proof.get("题单SHA256")==object_hash(paper) and proof.get("正式来源SHA256")==source["hashes"],
            "独审未绑定本题单或当时的全部正式来源")
    forms=set()
    families=source["families"]
    guarded={families.get(k) for k in source["reserved"]}
    seen={families.get(k) for k in source["observed"]}
    ids=[slot["母题"] for slot in slots]
    require(len(set(ids))==22,"母题重复")
    require(set(proof.get("逐题",{}))==set(ids),"逐题独审的母题范围不全")
    total=0
    root=source["root"]
    for index,slot in enumerate(slots):
        pid=slot["母题"]
        require(pid in source["parents"] and pid in source["usage"] and pid in source["questions"] and pid in source["prep"],
                "缺少正式父题、用途、净题或教师核答身份")
        parent=source["parents"][pid]; use=source["usage"][pid]; q=source["questions"][pid]; key=source["prep"][pid]
        require((parent["kind"],parent["score"])==STANDARD[index] and slot.get("分值")==parent["score"]
                and slot.get("题型")==parent["kind"],"题型、顺序或逐题分值与现行22题卷型不符")
        require(q.get("kind")==parent["kind"]==key.get("kind") and key.get("score")==parent["score"],
                "题面及教师核答的题型分值身份不符")
        family=families[pid]
        require(family not in guarded and q.get("protected") is False and key.get("protected") is False,"整卷或指定独立题同源受保护")
        require(family not in forms,"同源母题重复")
        require(family not in seen,"正式接触或待核放行记录已涉及本题或其同源")
        review=proof["逐题"][pid]
        initial=use.get("initialExposure",{})
        require(initial.get("evidence") and any(word in str(initial.get("status","")) for word in ("未接触","未阅","未见")) and
                all(review.get(k) is True for k in ("当日未见","同源未暴露","原题核全","核答核全"))
                and isinstance(review.get("逐源说明"),str) and len(review["逐源说明"].strip())>=12,
                "缺当日逐源复核及独立实读依据")
        require(q.get("stem") and parent.get("verifiedStem") and set(use.get("rangeIds",[]))==set(parent["ranges"])
                and {r["id"] for r in key.get("ranges",[])}==set(parent["ranges"])
                and all(r.get("steps") and r.get("sourceGapIsolated") is False for r in key["ranges"]),
                "正式净题、原问或完整解答未能互证")
        if parent["kind"]=="choice":
            require(len(q.get("options",[]))==len(parent.get("options",[]))==4,"选择题须有四个完整原选项")
        require(q["path"].startswith("资料/课堂题面/"),"净题未绑定正式课堂题面目录")
        originals={"净题":within(root,"系统原件/"+q["path"]),
                   "核答":within(root,"系统原件/资料/教学备课母本/逐题备课/"+pid+".md")}
        bound=[]
        for name,path in originals.items():
            data=within(Path(base).resolve(),slot[name]["路径"]).read_bytes()
            official=digest(path.read_bytes())
            require(slot[name].get("sha256")==official==digest(data) and review.get(name+"SHA256")==official,
                    "随卷净题或核答与正式题源字节及独审回执不符")
            bound.append(official)
        require(len(set(bound))==2,"净题与核答混用")
        forms.add(family);total+=parent["score"]
    require(total==150,"总分须等于150")
    return {"题数":22,"选择题":10,"填空题":6,"解答题":6,"满分":total,"连续独做分钟":180,
            "用途":"教师核卷通过；真实发卷须按持权课堂入口办理"}


def check_packet(day,paper,exposure_path,repo,base):
    root=Path(repo).resolve()
    require(day==date(2026,12,18),"仅在12月18日按届时台账核卷")
    expected=within(root,PROOF)
    require(Path(exposure_path).resolve()==expected,"须读取当日单独保存的逐源复核记录")
    saved=subprocess.run(["git","-C",str(root),"show","HEAD:"+PROOF],capture_output=True)
    require(saved.returncode==0 and saved.stdout==expected.read_bytes(),"当日独审须先在仓库单独保存，候选卷不能自证")
    proof=read(expected)
    git=["git","-C",str(root)]
    commit=subprocess.check_output([*git,"log","-1","--format=%H","--",PROOF],text=True).strip()
    committed=datetime.fromisoformat(subprocess.check_output([*git,"show","-s","--format=%cI",commit],text=True).strip())
    require(committed.astimezone(timezone(timedelta(hours=8))).date()==day,"逐源独审须在核卷当日实际保存")
    parent=subprocess.check_output([*git,"rev-parse",commit+"^"],text=True).strip()
    changed=subprocess.check_output([*git,"diff","--name-only","-z",parent,commit]).decode("utf8").split("\0")
    trusted=False
    for name in changed:
        if not re.fullmatch(r"发送闸门/会话/流程审查/[0-9a-f]{64}\.json",name):
            continue
        result=subprocess.run([*git,"show",commit+":"+name],capture_output=True)
        if result.returncode:
            continue
        rv=json.loads(result.stdout)
        rows=rv.get("逐项",{})
        if (rv.get("任务摘要")==Path(name).stem and rv.get("审查材料")==f"流程/{parent}/保存"
                and rv.get("写稿会话")==paper.get("编卷会话") and rv.get("审查会话")==proof.get("复核会话")
                and rv.get("审查者稳定号") and not rv.get("仅回归") and rv.get("结论")!="不过"
                and {"流程·T052","流程·R068"}<=rows.keys()
                and all(rows[k].get("结论")=="过" for k in ("流程·T052","流程·R068"))
                and all(v.get("结论") in ("过","不适用") for v in rows.values())):
            trusted=True
            break
    require(trusted,"当日来源表没有同批正式保存的独立流程回执")
    return check_verified(day,paper,proof,load_sources(root),base)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("卷单",type=Path)
    parser.add_argument("曝光台账",type=Path)
    parser.add_argument("--repo",type=Path,required=True)
    args=parser.parse_args()
    today=datetime.now(timezone(timedelta(hours=8))).date()
    try:
        result=check_packet(today,read(args.卷单),args.曝光台账,args.repo,args.卷单.parent)
        print(json.dumps(result,ensure_ascii=False))
    except (OSError,ValueError,KeyError,TypeError) as exc:
        parser.exit(1,"组合卷待核："+str(exc)+"\n")
