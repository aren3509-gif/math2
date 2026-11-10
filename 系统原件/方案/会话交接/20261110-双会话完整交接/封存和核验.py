"""Verify this handoff against full read_thread snapshots without changing teaching files."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def current_files():
    manifest = read(ROOT / "方案/系统维护/当前版本清单.json")
    paths = set(manifest["preparationFiles"])
    paths.update([
        "方案/系统维护/当前版本清单.json", "学习记录/系统状态.json",
        "学习记录/个人学习档案.md", "学习记录/教学问题与改进记录.md",
        "学习记录/学习事件记录.md", "学习记录/阶段学习小结.md",
        "资料/教学备课母本/N1训练与补救/S2实际占用账.json",
    ])
    active = read(ROOT / "学习记录/系统状态.json")["activeMaintenance"]
    for key in ["executionEntry", "verificationReceipt", "finalAcceptanceReceipt"]:
        paths.add(active[key])
    return {p: sha(ROOT / p) for p in sorted(paths)}


def verify():
    errors = []
    facts = {}
    for name in ["原会话", "本会话"]:
        folder = BASE / "原始会话" / name
        thread = read(folder / "thread-read.json")["thread"]
        receipt = read(folder / "读取回执.json")
        if thread["id"] != receipt["threadId"] or not receipt["readSucceeded"]:
            errors.append(name + " identity/read mismatch")
        rows, users = [], []
        count = 0
        item_types = {}
        for number, turn in enumerate(thread["turns"], 1):
            pieces = [f'# {name} 第{number:03d}轮\n\nturnId {turn["id"]}\n']
            j = 0
            for item in turn.get("items", []):
                item_types[item["type"]] = item_types.get(item["type"], 0) + 1
                if item["type"] not in ["userMessage", "agentMessage"]:
                    continue
                j += 1
                ref = f"{name}-T{number:03d}-M{j:03d}"
                if item["type"] == "userMessage":
                    content = "\n".join(c.get("text", "") if c.get("type") == "text" else "[附件元数据] " + json.dumps(c, ensure_ascii=False) for c in item.get("content", []))
                    role = "用户"
                    users.append({"ref": ref, "turn": number, "itemId": item.get("id"), "text": content})
                else:
                    content = item.get("text", "")
                    role = "助手 " + str(item.get("phase"))
                pieces.append(f"## {ref} {role}\n\n{content}\n")
                rows.append(ref)
                count += 1
            actual = (BASE / "逐轮原文" / name / f"T{number:03d}.md").read_text(encoding="utf-8")
            if actual != "\n".join(pieces):
                errors.append(name + f" turn {number}: transcript differs")
        if users != read(folder / "用户消息.json"):
            errors.append(name + " user export differs")
        if rows != [r["ref"] for r in read(folder / "消息索引.json")]:
            errors.append(name + " message index differs")
        classifications_path = BASE / (name + "逐条承接核对.json")
        if not classifications_path.exists():
            errors.append(name + " classifications missing")
            classified = []
        else:
            classified = read(classifications_path)["entries"]
            if sorted(r["ref"] for r in classified) != sorted(u["ref"] for u in users):
                errors.append(name + " user classification missing/duplicated")
            source_users = {u["ref"]: u["text"] for u in users}
            for entry in classified:
                if entry.get("originalText") != source_users.get(entry["ref"]):
                    errors.append(name + " classified original text changed " + entry["ref"])
        facts[name] = {"threadId": thread["id"], "turns": len(thread["turns"]), "humanMessages": count,
                       "userMessages": len(users), "classifiedUserMessages": len(classified),
                       "allReturnedItemTypes": item_types, "rawSha256": sha(folder / "thread-read.json")}
    if read(BASE / "系统未改基线.json")["files"] != current_files():
        errors.append("accepted system or learning bytes changed")
    attachment_manifest = read(BASE / "附件留存清单.json")
    for item in attachment_manifest["entries"]:
        if sha(BASE / item["preservedCopy"]) != item["sha256"]:
            errors.append("attachment copy changed " + item["ref"])
    if attachment_manifest["count"] != 8 or len(attachment_manifest["entries"]) != 8:
        errors.append("attachment count mismatch")
    supplement = read(BASE / "本会话快照后补充指令.json")
    if supplement["ref"] != "本会话-补充-U001" or supplement["originalText"] != "你给的指令要保证新会话能严格按照最新的系统教我":
        errors.append("latest live instruction mismatch")
    for p in ["开始接续.md", "两会话当前有效信息.md", "原会话有效要求与经历.md", "出处与冲突处理.md", "检索原文.py"]:
        if not (BASE / p).is_file():
            errors.append("missing handoff file " + p)
    active = read(ROOT / "学习记录/系统状态.json")["activeMaintenance"]
    final = read(ROOT / active["finalAcceptanceReceipt"])
    manifest = read(ROOT / "方案/系统维护/当前版本清单.json")
    if not active["overallAccepted"] or not final["passed"] or active["batch"] != final["batch"] or active["batch"] != manifest["currentBatch"]:
        errors.append("current acceptance mismatch")
    learning = read(ROOT / "学习记录/系统状态.json")
    if learning["formalTeachingStarted"] or learning["formalTeachingStartDate"] is not None or learning["currentTask"]["lastEvidence"] != "E017":
        errors.append("learning checkpoint changed")
    return {"checkedAt": datetime.now().astimezone().isoformat(), "passed": not errors, "errors": errors,
            "snapshotBoundary": "本会话取回时第10轮正在进行，包含该轮用户请求及取回前的助手说明；不含随后产生的交接工作输出。",
            "scope": "完整返回快照的身份、师生正文等值、全部用户消息逐条承接、现行已验系统及学习记录未改；不把机械覆盖当语义无遗漏证明。",
            "threads": facts, "currentBatch": active["batch"], "currentReceipt": active["finalAcceptanceReceipt"],
            "snapshotUserMessages": sum(v["userMessages"] for v in facts.values()),
            "additionalLiveUserMessages": 1, "registeredUserMessages": sum(v["userMessages"] for v in facts.values()) + 1,
            "preservedUserImageAttachments": attachment_manifest["count"],
            "teachingFilesUnchanged": not any("bytes changed" in e for e in errors),
            "formalStarted": learning["formalTeachingStarted"], "lastEvidence": learning["currentTask"]["lastEvidence"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    if args.baseline:
        path = BASE / "系统未改基线.json"
        if path.exists():
            raise SystemExit("Baseline already exists; refusing to replace it")
        write(path, {"capturedAt": datetime.now().astimezone().isoformat(), "files": current_files()})
        print("Baseline captured")
    else:
        result = verify()
        write(BASE / "交接覆盖核验.json", result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(0 if result["passed"] else 1)
