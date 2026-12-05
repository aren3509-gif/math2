"""教师只读入口。在仓库检出中运行，读取正式课堂和用时底账。"""
import argparse
import hashlib
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RECORDS = ROOT / "系统原件" / "学习记录"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


CARRY_SLOT = "前日接续"


def segments(timing, dates, windows):
    """原课次可以跨多个自然日，同日也可分段。重复片段须回到原记录核清。"""
    by_date = defaultdict(list)
    seen = set()
    for lesson, record in timing["天"].items():
        for part in record.get("应试片段", []):
            day, label = part["日期"], part["片段号"]
            if day not in dates or not label or (day, label) in seen:
                raise ValueError(f"请核对第{lesson}课次应试片段的日期和唯一编号：{day} / {label}")
            if not part.get("记录位置") or not part.get("计时依据"):
                raise ValueError(f"{day} / {label} 缺正式记录位置或计时依据")
            carry = part.get("接续前日")
            if carry is not None:
                # 用户2026-12-05：前一天没学完的内容次日接着学，接续用时不计入当天正式学习时间（不占当日容量槽和上限）。
                if (not isinstance(carry, str) or carry not in dates or carry >= day
                        or part.get("容量槽") != CARRY_SLOT or not str(part.get("接续内容", "")).strip()):
                    raise ValueError(f"{day} / {label} 的前日接续须写早于当天的“接续前日”日期、容量槽“{CARRY_SLOT}”和“接续内容”")
            elif part.get("容量槽") not in windows[dates[day]["窗口"]]:
                raise ValueError(f"{day} / {label} 须绑定该日的一个容量槽")
            window, effective = part["占窗分钟"], part["有效分钟"]
            for value in (window, effective):
                if value is not None and (type(value) is not int or value < 0):
                    raise ValueError(f"{day} / {label} 的分钟须为非负整数，未知留空")
            if effective is not None and window is not None and effective > window:
                raise ValueError(f"{day} / {label} 的有效分钟超过占窗分钟")
            seen.add((day, label))
            by_date[day].append(part)
    return by_date


def day_caps(timing, budget):
    """各日上限：日表原窗；用户一次性授权只对写明的那一天有效，不结转、不延续到别日。"""
    caps = dict(budget)
    for stamp, grant in timing.get("一次性容量授权", {}).items():
        if (stamp not in budget or grant.get("适用日期") != stamp or type(grant.get("上限分钟")) is not int
                or not budget[stamp] < grant["上限分钟"] <= 900 or not str(grant.get("授权人", "")).strip()
                or not str(grant.get("原话", "")).strip() or not str(grant.get("原因", "")).strip()
                or stamp in timing.get("应试未开课结清", {})):
            raise ValueError(f"{stamp} 的一次性容量授权须写适用日期、授权人、原话、原因，上限在原窗与900分钟之间")
        caps[stamp] = grant["上限分钟"]
    return caps


def formal(rows):
    """计入当天正式学习时间的片段；前日接续不计（用户2026-12-05）。"""
    return [p for p in rows if p.get("接续前日") is None]


def check_caps(parts, caps):
    for stamp, rows in parts.items():
        known = sum(p["占窗分钟"] for p in formal(rows) if p["占窗分钟"] is not None)
        if stamp in caps and known > caps[stamp]:
            raise ValueError(f"{stamp} 已登记占窗 {known} 分钟，超过当日上限 {caps[stamp]} 分钟")


def gate_schedule(history):
    """闸门会话里的17天调度：已开启的事件、搁置段与原课次身份。"""
    ys = history.get("应试调度")
    if not ys:
        return
    done = history.get("事件已完成", {})
    where = history.get("位置") or {}
    marks = []
    for row in ys.get("事件", []):
        parked = any(e.get("事件") == row["id"] and e.get("状态") == "搁置未完" for e in history.get("搁置", []))
        flag = ("已讲完" if done.get(row["id"]) else "进行中" if where.get("事件") == row["id"] and history.get("阶段") != "搁置"
                else "搁置未完" if parked else "未开始")
        marks.append(f"{row['id']}（原第{row['原课次']}课次，{row['应试日期']}，{flag}）")
    print(f"17天调度（{ys['日期']}开启）　" + "、".join(marks))
    for item in history.get("搁置", []):
        print(f"搁置　{item['事件']} 第{item['段']}段　{item['状态']}　原阶段{item['阶段']}　{item['时间']}　原话：{item['原话']}")
    print(f"闸门停点　{where.get('事件')} 第{where.get('段')}段　阶段 {history.get('阶段')}")


def minutes(parts, field):
    if not parts:
        return "未登记"
    known = [p[field] for p in parts if p[field] is not None]
    if len(known) < len(parts):
        return f"已核小计{sum(known)}，另有未知"
    return str(sum(known))


def due_retests(recorded, day, evidence, days, windows):
    queued, finished = {}, set()
    evidence_order = {number: i for i, number in enumerate(evidence)}
    for part in recorded:
        for task in part.get("复验安排", []):
            key = task["编号"]
            if key in queued or task["来源证据"] not in evidence:
                raise ValueError(f"复验 {key} 重复或缺原始证据")
            date.fromisoformat(task["到期"])
            target_day = days.get(task["到期"])
            if task["到期"] <= part["日期"] or not task["任务"].strip():
                raise ValueError(f"复验 {key} 须注明任务及安排之后的实际日期")
            if task["容量槽"] != "未获容量" and (not target_day or task["容量槽"] not in windows[target_day["窗口"]]):
                raise ValueError(f"复验 {key} 未绑定到期日的容量槽")
            queued[key] = task
    for part in recorded:
        for receipt in part.get("复验收口", []):
            key, number = receipt["编号"], receipt["证据号"]
            task, answer = queued.get(key), evidence.get(number)
            if (not task or not answer or key in finished or part["日期"] < task["到期"]
                    or answer.get("应试复验编号") != key or answer.get("应试日期") != part["日期"]
                    or evidence_order[number] <= evidence_order[task["来源证据"]]):
                raise ValueError(f"复验 {key} 的收口缺少到期后、对应本预约的新作答")
            finished.add(key)
    return sorted((task for key, task in queued.items() if key not in finished and task["到期"] <= day),
                  key=lambda task: (task["到期"], task["编号"]))


def paper_score(year, earliest, part, item):
    """评分来自正式学习证据，时间、试卷版本、交卷原件和逐题分数都要可对账。"""
    exam = item.get("应试整卷", {})
    if (exam.get("年份") != year or part["日期"] < earliest or exam.get("日期") != part["日期"]
            or exam.get("独立无辅助") is not True or exam.get("提前暴露") is not False
            or exam.get("真实提交") is not True or not exam.get("评分依据")
            or part.get("容量槽") != "连续独立整卷"
            or part.get("有效分钟") != 180 or (part.get("占窗分钟") or 0) < 180):
        return None
    try:
        start, end = (datetime.fromisoformat(exam[k]) for k in ("开考", "交卷"))
    except (KeyError, TypeError, ValueError):
        return None
    bj = timezone(timedelta(hours=8))
    if (start.tzinfo is None or end.tzinfo is None or end - start != timedelta(minutes=180)
            or start.astimezone(bj).date().isoformat() != part["日期"]):
        return None
    source = f"资料/真题原卷/{year}年考研数学（二）真题.pdf"
    manifest = read(ROOT / "原件清单.json")["files"]
    paper_path = ROOT / "系统原件" / source
    if (exam.get("卷源") != source or source not in manifest or not paper_path.is_file()
            or hashlib.sha256(paper_path.read_bytes()).hexdigest() != manifest[source]["sha256"]):
        return None
    originals = exam.get("作答原件", [])
    if not isinstance(originals, list) or not originals:
        return None
    allowed = (ROOT / "作答照片", RECORDS / "作答附件")
    for record in originals:
        if not isinstance(record, dict) or not isinstance(record.get("路径"), str):
            return None
        p = (ROOT / record["路径"]).resolve()
        if (not any(p.is_relative_to(folder) for folder in allowed) or not p.is_file()
                or hashlib.sha256(p.read_bytes()).hexdigest() != record.get("sha256")):
            return None
    marks = exam.get("逐题评分", [])
    if not isinstance(marks, list) or len(marks) != 22:
        return None
    parents = read(ROOT / "系统原件/资料/数据/原题与小问总表.json")["parents"]
    ceilings = {p["questionNumber"]: p["score"] for p in parents if str(p["year"]) == str(year)}
    if set(ceilings) != set(range(1, 23)) or sum(ceilings.values()) != 150:
        return None
    covered = set()
    for mark in marks:
        if not isinstance(mark, dict):
            return None
        number, score, maximum = (mark.get(k) for k in ("题号", "得分", "满分"))
        if (type(number) is not int or number not in ceilings or number in covered
                or type(maximum) not in (float, int) or maximum != ceilings[number]
                or type(score) not in (float, int) or not 0 <= score <= maximum):
            return None
        covered.add(number)
    return sum(m["得分"] for m in marks)


def report(day, show_all, evidence_id):
    plan = read(HERE / "17天应试日表.json")
    days = {d["日期"]: d for d in plan["逐日"]}
    windows = plan["窗口"]
    state = read(RECORDS / "系统状态.json")
    evidence = {e["id"]: e for e in state["formalEvidence"]}
    task = state["currentTask"]
    timing = read(RECORDS / "每日实际用时.json")
    parts = segments(timing, days, windows)
    lock = read(ROOT / "授课权.json")
    lesson = int(task["contentDay"])
    gate_file = ROOT / "发送闸门" / "会话" / f"第{lesson:02d}天.json"
    history = read(gate_file) if gate_file.is_file() else {"放行": []}
    releases = history.get("归档放行", []) + history["放行"]
    today = day.isoformat()

    print(f"数学二应试执行台 v{plan['版本']}　查询日期 {today}（北京时间）")
    print(f"最新正式记录　第{lesson}课次　{task['currentEventId']}　最后证据 {task['lastEvidence']}")
    print(f"当前任务　{task['status']}\n接续动作　{task['nextAction']}")
    print(f"本检出所载持有端　{lock['holder'] or '空闲'}（远端及本会话凭据另核）")
    gate_schedule(history)
    if releases:
        last = releases[-1]
        number = last.get("课堂条号", last["序号"])
        print(f"本课在库放行 {len(releases)} 笔，末笔流水 {last['序号']}，课堂第{number}条，类型 {last['类型']}")
    else:
        print("本课尚无在库放行。")
    if evidence_id:
        item = evidence.get(evidence_id.upper())
        if not item:
            raise ValueError("未找到该正式证据号")
        for key in ("id", "task", "result", "support", "path", "sourceDraft"):
            if key in item:
                print(f"{key}　{item[key]}")
        return

    budget = {k: sum(windows[v["窗口"]].values()) for k, v in days.items()}
    if len(days) != len(plan["逐日"]) or sum(budget.values()) != plan["总预算分钟"]:
        raise ValueError("日表日期重复或总预算不符")
    caps = day_caps(timing, budget)
    check_caps(parts, caps)
    future = sum(n for d, n in budget.items() if d > today)
    print(f"日历预算 {sum(budget.values())} 分钟　自查询日起含当日的计划上限 {future + budget.get(today, 0)} 分钟　查询日之后的计划窗 {future} 分钟")
    closed = {}
    for stamp, entry in timing.get("应试未开课结清", {}).items():
        if (stamp not in budget or entry["未用分钟"] != budget[stamp] or parts.get(stamp)
                or entry["占窗分钟"] != 0 or entry["有效分钟"] != 0 or not entry["依据"]
                or date.fromisoformat(entry["结清日"]) <= date.fromisoformat(stamp)):
            raise ValueError(f"{stamp} 的未开课结清与实际片段或原预算不符，请核原账")
        if entry["结清日"] <= today:
            closed[stamp] = entry
            print(f"{stamp} 已结清　原窗 {budget[stamp]} 分钟，全部未用，占窗及有效教学均为0分钟")
    selected = [d for d in days if d <= today]
    recorded = [p for d in selected for p in parts.get(d, [])]
    actual_total = minutes(formal(recorded), "有效分钟") if formal(recorded) or not closed else "0"
    carried_total = [p for p in recorded if p.get("接续前日") is not None]
    print(f"截至查询日已登记的正式有效分钟　{actual_total}；缺记录日不按计划补算。"
          + (f"另有前日接续有效分钟　{minutes(carried_total, '有效分钟')}（不计入各日正式学习时间）。" if carried_total else ""))
    print(f"原课次用时账的已核累计欠账 {timing['累计欠账分钟']} 分钟；未核时段另记。")
    print(f"正式作答证据 {len(evidence)} 条（含局部接手与订正）。近期卷面与帮助如下。")
    for item in state["formalEvidence"][-3:]:
        print(f"  {item['id']}　{item['task']}　{item['result']}　{item.get('support', '帮助待核')}")
    for pending in task.get("pendingValidation", []):
        print(f"  待办　{pending}")
    due = due_retests(recorded, today, evidence, days, windows)
    if not due:
        print("到期复验　尚无已登记且到期的应试预约；先按正式原答与当日窗口取材。")
    for review in due:
        print(f"到期复验　{review['编号']}　{review['来源证据']}　{review['到期']}　{review['任务']}　{review['容量槽']}")
    if show_all:
        for stamp, row in days.items():
            actual = minutes(formal(parts.get(stamp, [])), "有效分钟") if stamp <= today else "查询日之后"
            carry_day = [p for p in parts.get(stamp, []) if p.get("接续前日") is not None]
            if carry_day and stamp <= today:
                actual += f"（另前日接续 {minutes(carry_day, '有效分钟')}）"
            print(f"{stamp}　{budget[stamp]:3}分钟　{row['内容']}　有效分钟 {'0（未开课结清）' if stamp in closed else actual}")
    if today in days:
        row = days[today]
        instruction = timing.get("应试课前指令", {}).get(today)
        if instruction:
            print(f"本日课前交接（实际进度以最新原答为准）　{instruction}")
        print(f"当日安排　{row['内容']}\n教师动作　{row['教学动作']}\n收口证据　{row['当日核证']}")
        print("当日容量　" + " / ".join(f"{name} {value}" for name, value in windows[row["窗口"]].items()))
        print("原事件取材　" + ("、".join(row["原事件"]) or "按手册核材料清单"))
        all_parts = parts.get(today, [])
        day_parts = formal(all_parts)
        carried = [p for p in all_parts if p.get("接续前日") is not None]
        print(f"当日占窗分钟　{minutes(day_parts, '占窗分钟')}　有效分钟　{minutes(day_parts, '有效分钟')}")
        if carried:
            print(f"前日接续（不计入当天正式学习时间）　占窗 {minutes(carried, '占窗分钟')}　有效 {minutes(carried, '有效分钟')}　"
                  + "、".join(f"{p['接续前日']}：{p['接续内容']}" for p in carried))
        if caps[today] != budget[today]:
            grant = timing["一次性容量授权"][today]
            print(f"今日一次性授权　上限 {caps[today]} 分钟（常规 {budget[today]}），授权人 {grant['授权人']}，仅限 {today}，不结转；原因：{grant['原因']}")
        if day_parts and all(p["占窗分钟"] is not None for p in day_parts):
            balance = caps[today] - sum(p["占窗分钟"] for p in day_parts)
            print(f"当日已登记片段结余 {balance} 分钟（逾期不结转）")
        for part in all_parts:
            print(f"片段 {part['片段号']}　{part['容量槽']}　{part['记录位置']}　{part.get('未完及返回', '见所引正式记录')}")
    else:
        print("查询日期在17天窗口以外，当日没有应试排课。")

    for row in days.values():
        if "保留卷" not in row:
            continue
        year = row["保留卷"]
        attempts = [p for p in recorded if p.get("整卷年份") == year]
        if not attempts:
            print(f"{year}卷　未登记本轮整卷成绩")
            continue
        part = attempts[0]
        score = paper_score(year, row["日期"], part, evidence.get(part.get("整卷证据号"), {}))
        if score is not None:
            print(f"{year}卷　参考得分 {score}/150，距目标尚差 {max(0, plan['目标分']-score)} 分")
        else:
            print(f"{year}卷　已登记尝试，独立计分证据待核")
        if len(attempts) > 1:
            print(f"  此卷另有 {len(attempts)-1} 个作答片段，按接触史留存。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    beijing = timezone(timedelta(hours=8))
    parser.add_argument("--日期", type=date.fromisoformat, default=datetime.now(beijing).date())
    parser.add_argument("--全表", action="store_true")
    parser.add_argument("--证据", metavar="F编号")
    args = parser.parse_args()
    try:
        report(args.日期, args.全表, args.证据)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"执行台无法确认当前记录，请教师核对原件：{exc}\n")
