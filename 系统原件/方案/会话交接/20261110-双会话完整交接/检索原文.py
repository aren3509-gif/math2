"""Search preserved conversations and return exact messages or one whole turn."""
import argparse
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("query", nargs="?", default="")
parser.add_argument("--thread", choices=["原会话", "本会话"])
parser.add_argument("--role", choices=["user", "assistant", "all"], default="user")
parser.add_argument("--turn", type=int)
parser.add_argument("--limit", type=int, default=8)
parser.add_argument("--full", action="store_true")
args = parser.parse_args()
if not args.query and args.turn is None:
    parser.error("Give a query or --turn")
found = 0
for name in ([args.thread] if args.thread else ["原会话", "本会话"]):
    thread = json.loads((BASE / "原始会话" / name / "thread-read.json").read_text(encoding="utf-8"))["thread"]
    for number, turn in enumerate(thread["turns"], 1):
        if args.turn is not None and number != args.turn:
            continue
        path = BASE / "逐轮原文" / name / f"T{number:03d}.md"
        if args.turn is not None:
            print(path.read_text(encoding="utf-8"))
            found += 1
            continue
        j = 0
        for item in turn.get("items", []):
            if item["type"] not in ["userMessage", "agentMessage"]:
                continue
            j += 1
            role = "user" if item["type"] == "userMessage" else "assistant"
            if args.role != "all" and args.role != role:
                continue
            if role == "user":
                body = "\n".join(c.get("text", "") if c.get("type") == "text" else "[附件元数据] " + json.dumps(c, ensure_ascii=False) for c in item.get("content", []))
            else:
                body = item.get("text", "")
            title = f"{name}-T{number:03d}-M{j:03d} " + ("用户" if role == "user" else "助手 " + str(item.get("phase")))
            pos = body.casefold().find(args.query.casefold())
            if pos < 0:
                continue
            shown = body if args.full else body[max(0, pos-100):pos+500]
            print(json.dumps({"ref": title, "path": str(path), "text": shown,
                              "fullMessageShown": shown == body}, ensure_ascii=False))
            found += 1
            if found >= args.limit:
                raise SystemExit(0)
if not found:
    print("No matching message")
