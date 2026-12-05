"""数学二教师端 v1.0。按正式证据备课，处理教师从原答核实的步骤。不会写入学习底账。"""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import argparse
import json


HERE = Path(__file__).resolve().parent


def read(p):
    return json.loads(p.read_bytes())


def repo_root():
    return next(p for p in HERE.parents if (p / "协作同步.py").is_file())


# 原答定位见系统状态 formalEvidence 的同号记录。只将证据用在对应能力。
PROFILES = {
    "复合函数": (["F010", "F017", "F018"], "先画输入链 x → 内层值 u → 外层输出；把 u 与 u′ 分在两栏，先让学生指认本题的 u。", "请独立写出本题每一层的输入。"),
    "极限条件": (["F004", "F011"], "对齐写两行极限式，把仍在取极限的量圈出；再写替换依据和邻域条件。", "请先写清趋近点附近有意义的表达式。"),
    "矩阵": (["F032", "F038", "F043", "F044"], "指着具体行列配对，只核有疑问的一格；将左右乘各写一行，先确认因子的次序再算数。", "请先标出所求元素的行与列。"),
    "推导依据": (["F007", "F031", "F033"], "在相邻两行之间留一个理由栏，请说明对任意输入、非零条件或定理前提中哪一条允许这一步。", "请指出从这一行到下一行用了哪条条件。"),
}


def teaching_route(topic, evidence, *, already_independent=False):
    ids, adapted, neutral = PROFILES[topic]
    known = {row["id"]:row for row in evidence}
    matched = [k for k in ids if k in known and known[k].get("result")]
    current=known[matched[-1]] if matched else {}
    help_text=current.get("support","")
    result=current.get("result","")
    independent=(help_text.startswith("无") or "无提示" in help_text) and not any(
        token in help_text for token in ("提示后","仍需","教师给"))
    interpretation=result.replace("无提示","").replace("没有提示","")
    incomplete=any(s in interpretation for s in ("缺","漏","误","错","提示","补交","未","不","仅","仍"))
    if already_independent or (independent and not incomplete and any(t in result for t in ("全对","正确","完整"))):
        action = "先给不同条件的无提示任务；按原答决定是否返回示范。"
    else:
        action = adapted if matched else neutral
    return {"领域":topic, "依据":matched, "首个动作":action,"最近原答":current.get("id"),"实际帮助":help_text}


def diagnose(case, observed):
    """observed 是教师逐行读出的原答文本，接受列明的等价写法；未识别时留待人工核。"""
    for i, step in enumerate(case["步骤"]):
        value = observed[i].strip() if i < len(observed) else ""
        if value in step["成立"]:
            continue
        diagnosis = step.get("常见原笔", {}).get(value)
        if diagnosis:
            kind, reason, repair = diagnosis
        else:
            kind, reason, repair = "待核", "现有原笔不足以确定原因", "请学生说明这一行的依据或补清难辨部分。"
        return {"最早断点":i+1,"原笔":value,"类别":kind,"可见原因":reason,"补救":repair,
                "返回":case["题号"],"返回位置":step["要求"],"动作":"补救后重做原步，再交原题"}
    return {"最早断点":None,"返回":case["题号"],"动作":"教师核对完整原答与多余步骤" if len(observed)>len(case["步骤"]) else "已核所列各步"}


def domain_mark(kind, a, b, submitted):
    """按学生提交的实数区间端点及开闭核答；适用于本演练的线性内层，其他结构另审。"""
    from sympy import symbols, Rational, Interval, oo, solve_univariate_inequality
    x=symbols("x",real=True)
    inside=a*x+b
    if kind=="对数":
        wanted=solve_univariate_inequality(inside>0,x,relational=False)
    elif kind=="反正弦":
        wanted=solve_univariate_inequality(inside>=-1,x,relational=False).intersect(
            solve_univariate_inequality(inside<=1,x,relational=False))
    else:
        raise ValueError("此题型须由教师另核")
    lo,hi,left_open,right_open=submitted
    if type(left_open) is not bool or type(right_open) is not bool:
        raise ValueError("须保留左右端点开闭")
    def bound(v):
        if v=="-∞":return -oo
        if v=="∞":return oo
        return Rational(v)
    return Interval(bound(lo),bound(hi),left_open,right_open)==wanted


def reserve_reviews(stamp, schedule, slots, cost=8, earliest=None):
    """按真实学习日计间隔；一次调用处理同一知识点，各次预约在未来空余槽内付费。"""
    result = []
    for gap in (1,3,7):
        target = (date.fromisoformat(stamp)+timedelta(days=gap)).isoformat()
        last_gap={1:2,3:6,7:13}[gap]
        latest=(date.fromisoformat(stamp)+timedelta(days=last_gap)).isoformat()
        choice = None
        use=target
        for row in schedule["逐日"]:
            d=row["日期"]
            if d<max(target,earliest or target) or d>latest:
                continue
            for name in ("提取","间隔提取","无提示重建","异题或混合复验","交错与修复","已学代表题的第一笔"):
                if name not in schedule["窗口"][row["窗口"]]:
                    continue
                free = slots.get((d,name),0)
                if cost <= free <= schedule["窗口"][row["窗口"]][name]:
                    choice,use = name,d
                    slots[d,name] -= cost
                    break
            if choice:
                break
        result.append({"原候选日":target,"到期":use,"容量槽":choice or "未获容量","已预约分钟":cost if choice else 0})
    return result


def available_slots(schedule,timing,offers,evidence=()):
    """把教师拟腾出的分钟与正式实耗、未完成的预约和日上限逐项交叉检查。"""
    rows={r["日期"]:r for r in schedule["逐日"]}
    used={}
    held={}
    parts=[p for r in timing["天"].values() for p in r.get("应试片段",[])]
    ids={e["id"]:(n,e) for n,e in enumerate(evidence)}
    def verified_close(receipt,v):
        number=receipt.get("证据号")
        if receipt.get("编号")!=v["编号"] or number not in ids or v.get("来源证据") not in ids:
            return False
        order,fact=ids[number]
        return (order>ids[v["来源证据"]][0] and fact.get("应试复验编号")==v["编号"]
                and fact.get("应试日期")==v["到期"])
    for part in parts:
        key=part["日期"],part["容量槽"]
        carry=part.get("接续前日")
        if not (isinstance(carry,str) and carry<part["日期"] and part["容量槽"]=="前日接续" and str(part.get("接续内容","")).strip()):  # 只有合法的前日接续不占当日容量槽（用户2026-12-05）
            used[key]=used.get(key,0)+(part["占窗分钟"] if part["占窗分钟"] is not None else float("inf"))
        for v in part.get("复验安排",[]):
            key=v["到期"],v["容量槽"]
            # 只有同槽同日的可核支出才能替代此预约。错日收口不能腾出原槽。
            paid=any(p["日期"]==v["到期"] and p["容量槽"]==v["容量槽"]
                     and p.get("占窗分钟") is not None and p["占窗分钟"]>=v.get("预约分钟",float("inf"))
                     and len(p.get("复验收口",[]))==1 and verified_close(p["复验收口"][0],v)
                     for p in parts)
            if not paid:
                held[key]=held.get(key,0)+v.get("预约分钟",float("inf"))
    result={}
    for offer in offers:
        d,s,n=offer["日期"],offer["容量槽"],offer["分钟"]
        if d not in rows or s not in schedule["窗口"][rows[d]["窗口"]] or type(n) is not int or n<0 or (d,s) in result:
            raise ValueError("请核对容量槽、日期及唯一分配")
        key=d,s
        cap=schedule["窗口"][rows[d]["窗口"]][s]
        grant=timing.get("一次性容量授权",{}).get(d)
        if grant is not None and (grant.get("适用日期")!=d or type(grant.get("上限分钟")) is not int
                or not sum(schedule["窗口"][rows[d]["窗口"]].values())<grant["上限分钟"]<=900
                or not all(str(grant.get(k,"")).strip() for k in ("授权人","原话","原因"))):
            raise ValueError("一次性容量授权须写适用日期、授权人、原话、原因，上限在原窗与900分钟之间")
        if grant:   # 当日一次性授权：只核整日总量，槽位比例不再限死；不延及别日
            day_used=sum(v for (dd,_),v in used.items() if dd==d)+sum(v for (dd,_),v in held.items() if dd==d)
            day_used+=sum(v for (dd,_),v in result.items() if dd==d)
            if d in timing.get("应试未开课结清",{}) or n>grant["上限分钟"]-day_used:
                raise ValueError("拟排分钟超出当日一次性授权容量")
        elif d in timing.get("应试未开课结清",{}) or n>cap-used.get(key,0)-held.get(key,0):
            raise ValueError("拟排分钟超出真实可分配容量")
        result[key]=n
    return result


def knowledge(events):
    """证据并列保留；同题受助重做不升级。证据编号须由调用者与原库或隔离账逐条绑定。"""
    labels, seen, passed, first, attempts = set(), {}, set(), None, set()
    last_date = None
    for e in events:
        if not e.get("证据") or e["证据"] in seen:
            raise ValueError("缺证据或重复证据")
        source=seen.get(e.get("复验原证"),{})
        due=e.get("复验到期日")
        returned=(e.get("到期复验") is True and bool(due) and bool(e.get("复验编号"))
                  and source.get("行为")=="作答" and bool(source.get("原答"))
                  and source.get("正确") is True and source.get("有帮助") is False
                  and source.get("看过答案") is False and source.get("知识点")==e.get("知识点")
                  and date.fromisoformat(source["日期"])<date.fromisoformat(due)<=date.fromisoformat(e["日期"])
                  and any(r.get("编号")==e["复验编号"] and r.get("到期")==due
                          and r.get("已预约分钟",0)>0 and r.get("容量槽")!="未获容量"
                          for r in source.get("复验预约",[])))
        seen[e["证据"]]=e
        day = date.fromisoformat(e["日期"])
        if last_date and day < last_date:
            raise ValueError("证据日期逆序")
        last_date = day
        if e["行为"]=="讲解":
            labels.add("正在学习")
            continue
        if e["行为"]!="作答" or not e.get("原答") or not e.get("母题"):
            raise ValueError("作答须有原笔与母题身份")
        parent = e["母题"]
        novel = (e.get("此前未见") is True and parent not in attempts)
        attempts.add(parent)
        labels.add("正在学习")
        if e.get("正确") is not True:
            continue
        if e.get("有帮助") is True:
            labels.add("受助完成")
            continue
        if e.get("有帮助") is not False or e.get("看过答案") is not False:
            continue
        if parent not in passed and not novel:
            # 旧题无提示重做保留原答，只能验证已有能力的保持。
            if first and day>first and returned:
                labels.add("延迟保持")
            continue
        if first and day>first and returned:
            labels.add("延迟保持")
        if passed and novel and e.get("不同母题核实") is True:
            labels.add("陌生题迁移")
        if e.get("混合无标签") is True and e.get("自主选法") is True and novel:
            labels.add("混合选法")
        if novel and type(e.get("实测秒")) is int and type(e.get("限时秒")) is int and e.get("开始时间") and e.get("提交时间"):
            start,end=(datetime.fromisoformat(e[k]) for k in ("开始时间","提交时间"))
            if (start.utcoffset() is not None and end.utcoffset() is not None
                    and start.astimezone(timezone(timedelta(hours=8))).date()==day
                    and (end-start).total_seconds()==e["实测秒"] and 0<e["实测秒"]<=e["限时秒"]):
                labels.add("限时完成")
        labels.add("即时独立完成")
        first = first or day
        passed.add(parent)
    return sorted(labels or {"未测试"})


def exam_next(score, losses, candidates, minutes):
    """score 由原执行台 paper_score 核定；教师核清失分原因与先修后，将任务放入已有修复槽。"""
    if score is None:
        return {"动作":"尚无合格整卷成绩，按当前原答排课","任务":[]}
    if not 0 <= score <= 150 or sum(losses.values()) != 150-score or any(v<0 for v in losses.values()):
        raise ValueError("失分分析与逐题核分不符")
    chosen = []
    for task in sorted(candidates,key=lambda t:-losses.get(t["失分项"],0)):
        if (losses.get(task["失分项"],0)>0 and task["先修就绪"] and not task["已独立保持"]
                and 0<task["分钟"]<=minutes):
            chosen.append(task["任务"])
            minutes -= task["分钟"]
    return {"动作":"按已核失分与槽内余量安排补救","距140":max(0,140-score),"任务":chosen,"余量分钟":minutes}


def formal_events(evidence, skill):
    result = []
    for e in evidence:
        fact=e.get("应试能力观察")
        if fact and fact.get("知识点")==skill:
            if fact.get("原答") != e.get("path") or not e.get("path"):
                raise ValueError("能力观察未绑定本条正式原答")
            result.append(dict(fact,证据=e["id"]))
    return result


def next_action(events, *, repair=None, returned=False):
    """课堂中的下一动作依据当前这一步给出；分支用最近原答与此前证据共同判断。"""
    levels=knowledge(events)
    if not events:
        return "检查必要前置，首次完整讲解并示范"
    last=events[-1]
    if last["行为"]=="讲解":
        return "从示范撤去最后一步，请学生接手"
    if last.get("正确") is not True:
        if not repair or repair.get("类别")=="待核":
            return "查看学生最初原答，询问未能判明的最早一步"
        return "修复后回原题" if not returned else "核对返回原题后的新答"
    if last.get("有帮助") is not False or last.get("看过答案") is not False or "即时独立完成" not in levels:
        return "撤去提示，换未见的独立题"
    if "陌生题迁移" not in levels:
        return "换不同母题，检验方法迁移"
    return "预约延迟保持及混合选法，记录真实作答条件"


def verify_exam(root, year, query_date):
    # 共用原整卷的开窗、实测时间、逐题评分、答卷和试卷指纹要求。
    import importlib.util
    launch=root/"进度/方法体系工作/首讲试行/17天执行台.py"
    spec=importlib.util.spec_from_file_location("math2_clock",launch)
    clock=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(clock)
    plan=read(launch.parent/"17天应试日表.json")
    days={r["日期"]:r for r in plan["逐日"]}
    field=next((r for r in days.values() if r.get("保留卷")==year),None)
    if not field:
        return None
    ev={e["id"]:e for e in read(root/"系统原件/学习记录/系统状态.json")["formalEvidence"]}
    parts=clock.segments(read(root/"系统原件/学习记录/每日实际用时.json"),days,plan["窗口"])
    attempts=[p for day in sorted(parts) if day<=query_date for p in parts[day] if p.get("整卷年份")==year]
    if not attempts:
        return None
    part=attempts[0]
    return clock.paper_score(year,field["日期"],part,ev.get(part.get("整卷证据号"),{}))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path)
    p.add_argument("--领域",choices=PROFILES,required=True)
    p.add_argument("--原题步骤",type=Path,help="教师转录JSON，含题号和原笔列表，只读")
    p.add_argument("--卷后",type=Path,help="本班逐项失分归因及可调修复任务JSON；成绩从正式答卷另算")
    p.add_argument("--复验",type=Path,help="已授日期、来源正式F号、可分配的日期/槽/分钟，输出预约草案")
    args=p.parse_args()
    root=args.repo or repo_root()
    state=read(root/"系统原件/学习记录/系统状态.json")
    records=state["formalEvidence"]
    facts=formal_events(records,args.领域)
    levels=knowledge(facts)
    route=teaching_route(args.领域,records,already_independent="延迟保持" in levels)
    history=[{k:r[k] for k in ("id","task","result","support")} for r in records if r["id"] in route["依据"]]
    print(json.dumps({"本课唯一接续":state["currentTask"]["nextAction"],"针对本领域的教学":route,"历史任务与帮助":history,
                      "新格式能力证据":levels if facts else [],"下一教学策略":next_action(facts) if facts else route["首个动作"],
                      "说明":"旧档按分题原文显示；没有新格式观察时保留历史表现和帮助等级。"},ensure_ascii=False,indent=2))
    if args.原题步骤:
        observed=read(args.原题步骤)
        case=next(c for c in read(HERE/"补救任务.json")["任务"] if c["题号"]==observed["题号"])
        verdict=diagnose(case,observed["原笔"])
        if verdict.get("最早断点"):
            actual=dict(证据="本次只读转录",行为="作答",日期=observed["日期"],母题=case["题号"],
                        原答=observed["原笔"],正确=False,有帮助=observed.get("有帮助"))
            action=next_action([*facts,actual],repair=verdict)
        else:
            action="教师确认完整原答、帮助与暴露后，按独做或撤助分支继续"
        print(json.dumps({"诊断":verdict,"下一动作":action},ensure_ascii=False,indent=2))
    if args.卷后:
        record=read(args.卷后)
        from datetime import datetime,timezone
        today=datetime.now(timezone(timedelta(hours=8))).date().isoformat()
        plan=read(root/"进度/方法体系工作/首讲试行/17天应试日表.json")
        timing=read(root/"系统原件/学习记录/每日实际用时.json")
        offer=record["修复槽"]
        if offer["日期"]<today or offer["容量槽"]=="连续独立整卷":
            raise ValueError("修复不能占用过期窗口或独做整卷")
        room=available_slots(plan,timing,[offer],records)[offer["日期"],offer["容量槽"]]
        print(json.dumps(exam_next(verify_exam(root,record["年份"],today),record["失分"],record["候选"],room),ensure_ascii=False,indent=2))
    if args.复验:
        item=read(args.复验)
        source=next((r for r in records if r["id"]==item["来源证据"]),{})
        fact=source.get("应试能力观察",{})
        if (fact.get("行为")!="作答" or not source.get("path") or fact.get("知识点")!=args.领域
                or fact.get("日期")!=item["实际学习日期"]):
            raise ValueError("复验须绑定同知识点及同一实际学习日期的正式原答")
        plan=read(root/"进度/方法体系工作/首讲试行/17天应试日表.json")
        free=available_slots(plan,read(root/"系统原件/学习记录/每日实际用时.json"),item["可分配"],records)
        from datetime import datetime,timezone
        now=datetime.now(timezone(timedelta(hours=8))).date().isoformat()
        print(json.dumps(reserve_reviews(item["实际学习日期"],plan,free,earliest=now),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
