"""教师只读交接。无须旧聊天，读取权威任务、正式原答及已保存课堂流水。"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

STATE = Path("系统原件/学习记录/系统状态.json")
EVENTS = Path("系统原件/方案/覆盖与容量/逐日执行事件.json")


def find_root(given=None):
    if given:
        candidates = [Path(given).resolve()]
    else:
        here = Path(__file__).resolve().parent
        cwd = Path.cwd().resolve()
        candidates = [here, *here.parents, cwd, *cwd.parents]
    for candidate in candidates:
        if (candidate / STATE).is_file() and (candidate / "发送闸门.py").is_file():
            return candidate
    raise ValueError("未找到正式仓库。请用 --repo 指定教师检出目录。")


def read_json(path):
    return json.loads(path.read_bytes().decode("utf-8-sig"))


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def protected(event, guards):
    if event.get("kind") in ("paper", "paper_review"):
        return True
    years = {str(n) for n in guards["reservedWholePapers"]}
    parents = set(guards["specificIndependentParents"])
    for rid in event.get("rangeIds", []):
        bits = rid.split("-")
        if len(bits) >= 3 and (bits[1] in years or "-".join(bits[:3]) in parents):
            return True
    return False


def lesson_title(root, release):
    """只读同段已放行材料头中的段名，开卷保护在调用前判断。"""
    if not release or not release.get("文件"):
        return None
    rel = Path(release["文件"])
    path = (root / rel).resolve()
    if rel.is_absolute() or not path.is_relative_to(root):
        raise ValueError("放行材料路径越界")
    if len(rel.parts) < 3 or rel.parts[0] != "发送闸门" or rel.parts[1] not in ("会话", "备课"):
        raise ValueError("课堂原稿超出放行材料目录，教师先核来源。")
    if not path.is_file():
        return None
    header = {}
    with path.open(encoding="utf-8-sig") as source:
        if source.readline().strip() != "---":
            return None
        for line in source:
            if line.strip() == "---":
                break
            key, _, value = line.partition("：")
            if key in ("事件", "段", "段名"):
                header[key] = value.strip()
    if (header.get("事件"), header.get("段")) != (release["事件"], str(release["段"])):
        raise ValueError("正式原稿头与本段放行记录不符，教师先对账。")
    return header.get("段名")


def recover(root):
    brief = module(root / "开课简报.py", "math2_intake_readonly")
    gate = module(root / "发送闸门.py", "math2_gate_readonly")
    state, task, eid, day = brief.context()
    rows = read_json(root / EVENTS)["events"]
    events = {e["id"]: e for e in rows}
    event = events.get(eid)
    if not event or str(task.get("contentDay")) != str(day):
        raise ValueError("正式任务、课次或事件表不一致，教师先对账。")
    session = gate.current_session()
    if session and session.get("天") != day:
        raise ValueError("现行课堂与正式课次不同，教师先对账。")
    course = session or {}
    where = course.get("位置") or {}
    schedule = course.get("应试调度") or {}
    scheduled = [r["id"] for r in schedule.get("事件", [])]
    lesson_event = eid
    if where and where.get("事件") != eid:
        # 17天调度可跨原课次取事件；原30课次停点仍以正式任务为准，两层分别报告。
        if where.get("事件") not in scheduled:
            raise ValueError("本段实际课堂事件与正式任务不同，教师先对账。")
        eid = where["事件"]
        event = events.get(eid)
        if not event:
            raise ValueError("17天调度事件不在原事件底账，教师先对账。")
    evidence = state.get("formalEvidence", [])
    key = task.get("lastEvidence")
    found = [e for e in evidence if e["id"] == key]
    if key and (len(found) != 1 or evidence[-1]["id"] != key):
        raise ValueError("最后正式证据号与原答序列不符，教师先对账。")
    last = found[0] if found else {}
    guards = state["protection"]
    if not isinstance(guards.get("reservedWholePapers"), list) or not isinstance(guards.get("specificIndependentParents"), list):
        raise ValueError("缺少保护范围，暂缓读取教学细节。")
    restricted = protected(event, guards)
    last_event = events.get(last.get("event"))
    restricted_last = bool(last) and (not last_event or protected(last_event, guards))
    public_evidence = not restricted and not restricted_last
    segment = where.get("段")
    phase = course.get("阶段")
    releases = course.get("放行", [])
    scoped = [r for r in releases if r.get("事件") == eid and str(r.get("段")) == str(segment)]
    accepted = scoped[-1] if scoped else None
    same_day = sorted((e for e in rows if e["day"] == day), key=lambda e: e["order"])
    _, next_note = gate.intake_progress(session, day, eid, same_day)

    if restricted:
        title = "保护范围"
        remaining = ["登记整卷或独立原题的实际开卷、交卷状态。"]
        action = "教师先核保护范围和真实开卷授权。"
    else:
        title = lesson_title(root, accepted) or task.get("currentTopic") or eid
        remaining = list(task.get("currentTopicPendingValidation") or task.get("pendingValidation") or [])
        if task.get("unfinishedContent") and task["unfinishedContent"] not in remaining:
            remaining.append(task["unfinishedContent"])
        if not remaining and phase:
            remaining = [next_note.split("。", 1)[-1] or phase]
        invitation = str(task.get("nextAction") or "")
        if scheduled and session and course.get("已开课"):
            action = next_note.split("。", 1)[-1] or next_note
        elif invitation.startswith(("等待本人明确开课", "等本人明确开课", "等用户明确开课")):
            action = invitation.split("。", 1)[0] + "。"
        elif session and course.get("已开课") and scoped:
            action = next_note.split("。", 1)[-1] or next_note
        else:
            action = invitation.split("。", 1)[0] or next_note

    relevant_help = []
    if last and public_evidence:
        for entry in evidence:
            if entry.get("event") == last.get("event") and entry.get("support"):
                relevant_help.append({"编号": entry["id"], "帮助": entry["support"]})
    answer = {"编号": last.get("id"), "所属事件": last.get("event")}
    if public_evidence and last:
        for dest, src in (("原任务", "task"), ("已存答卷结果", "result"), ("已存帮助", "support"), ("原答位置", "path")):
            answer[dest] = last.get(src)
    elif last:
        answer["说明"] = "已保留证据号，保护范围的原答和材料另按权限核对。"
    return {"课次": day, "事件": eid, "第几段": segment, "阶段": phase, "题目或段名": title,
            "原题范围": [] if restricted else event.get("rangeIds", []),
            "最后真实作答": answer, "同事件帮助史": relevant_help, "未完成事项": remaining,
            "唯一下一动作": action, "保护": restricted or restricted_last,
            "本次新增掌握认证": 0, "当前流水数": len(releases),
            "原30课次停点": {"课次": day, "事件": lesson_event},
            "17天调度": [{"事件": r["id"], "原课次": r["原课次"], "应试日期": r["应试日期"],
                        "已讲完": bool(course.get("事件已完成", {}).get(r["id"]))} for r in schedule.get("事件", [])],
            "搁置": [{k: s.get(k) for k in ("事件", "段", "阶段", "状态", "时间", "原话")} for s in course.get("搁置", [])],
            "来源": [STATE.as_posix(), "发送闸门/会话/当前.json",
            f"发送闸门/会话/第{day:02d}天.json", EVENTS.as_posix()]}


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo")
    args = parser.parse_args()
    try:
        print(json.dumps(recover(find_root(args.repo)), ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.exit(1, f"恢复停止：{exc}\n")
