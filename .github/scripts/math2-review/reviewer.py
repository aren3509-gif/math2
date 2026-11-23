#!/usr/bin/env python3
"""独立审查调度：只收真审查，不合格回执不放行。"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import 发送闸门 as gate

SIDE = os.environ["MATH2_REVIEW_SIDE"]
INDEX = int(os.environ["MATH2_REVIEW_INDEX"])
RUN_ID = os.environ["GITHUB_RUN_ID"]
ROOT = gate.ROOT
OUT = Path("/tmp/math2-review-sdk")
OUT.mkdir(parents=True, exist_ok=True)
drafts = gate.prepared_drafts(gate.PREP_DIR / "第03天")
assert len(drafts) == 63, "第3天材料数量或版本变化，不能基于旧清单审核"
assert 1 <= INDEX <= len(drafts)
path, header, body = drafts[INDEX - 1]
raw = path.read_text(encoding="utf-8")
digest = hashlib.sha256(raw.encode()).hexdigest()
state = gate.load_session(3)
ctx = gate.build_ctx(state, package=True, actor="GPT")
ctx["_body"] = body
sections = gate.sections(body)
items = gate.review_items(header["类型"], sections, ctx)
checkpoints = gate.checkpoints(body, header, sections, ctx)
canaries = gate.canaries(digest)
rule_contents = gate.written_items()
rule_sources = gate.q_sources(ctx["rules"])
needed = {key for item in items for key in rule_sources.get(item["编号"], [])}
needed.update(x for x in ("T019", "T054", "T026", "T057", "J22", "J32", "R042", "R036") if x in rule_contents)
rules = {key: rule_contents[key][:850] for key in sorted(needed) if key in rule_contents}


def numbered_excerpt(rel, limit=35, keywords=()):
    src = ROOT / rel
    if not src.is_file():
        return []
    try:
        lines = src.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return []
    matches = {i for i, line in enumerate(lines)
               if any(k in line for k in keywords)}
    chosen = set(range(min(limit, len(lines))))
    for idx in matches:
        for j in range(max(0, idx-1), min(len(lines), idx+3)):
            chosen.add(j)
    return [f"{rel}:{i+1} {lines[i][:300]}" for i in sorted(chosen)[:min(115, len(chosen))]]


evidence = {
    "本稿原文字节证据（至少标题和教师头）":
        numbered_excerpt(path.relative_to(ROOT).as_posix(), limit=17),
    "当日交接证据（包括续课计划与改进）":
        numbered_excerpt("交接状态.md", limit=4,
                         keywords=("第3天第17条", "D03-17", "第3天仍停", "收口", "信号识别卡")),
    "现行课堂闸门使用规则":
        numbered_excerpt("发送闸门/说明.md", limit=15,
                         keywords=("课前备课", "两份不同审查", "审查者必须", "小总结")),
}
# 源头而非生成缓存：S2日表从正式逐日执行事件账编译。此源JSON为单行。
daily_source = ROOT / "系统原件/方案/覆盖与容量/逐日执行事件.json"
if daily_source.is_file():
    ledger = json.loads(daily_source.read_text(encoding="utf-8-sig"))
    matching_event = next((entry for entry in ledger.get("events", [])
                           if entry.get("id") == header.get("事件")), None)
    evidence["现行日表真正源文件及对应事件"] = {
        "依据位置": "系统原件/方案/覆盖与容量/逐日执行事件.json:1",
        "抽取源文件后的当前事件": matching_event,
        "编译入口": "系统原件/资料/教学备课母本/N1训练与补救/S2训练执行.py:39",
    }
if header["事件"] == "D03-closing-01":
    evidence["真实第3天收口母卡及原题范围"] = numbered_excerpt(
        "系统原件/资料/教学备课母本/信号识别卡/第03天.md",limit=27)

plan = gate.preparation_plan(3)
event = next((e for e in plan["事件"] if e["事件"] == header["事件"]), None)
planned = {"课前固定顺序号": INDEX, "整日共": len(drafts),
           "这一件对应事件": event,
           "真正正在上的位置": state.get("位置"),
           "备注": "课前备课的第60件不是第60条已发教学消息；其提交和学习完成状态不能推定"}
mobile = gate.prepare_delivery(body, state, render=False)
# 使用仓库自己的KaTeX + Playwright手机呈现器，在320/360/390/430px分别检查后留390px实图。
segments = []
attachments = []
for partnum,(kind,content) in enumerate(gate.delivery_plan(body),1):
    if kind == "图":
        original_asset = gate.delivery_asset(content)
        if original_asset.suffix.lower() in (".png",".jpg",".jpeg",".webp",".gif"):
            attachments.append(str(original_asset.resolve()))
        else:
            raise ValueError("独审无法实看原题附件格式：" + str(original_asset))
        continue
    formulas = []
    def reserve_math(match):
        display, expression, _ = gate.math_spans(match.group())[0]
        formulas.append({"display": display, "tex": expression})
        return "MATHSLOT" + str(len(formulas)-1) + "END"
    text_for_image = gate.MATH_RE.sub(reserve_math, content)
    preview_path = OUT / ("phone-render-%02d.png" % partnum)
    segments.append({"text": text_for_image, "formulas": formulas, "path": str(preview_path)})
    attachments.append(str(preview_path))
if segments:
    rendering = subprocess.run(
        ["node", str(gate.GATE/"手机呈现.cjs")],
        input=json.dumps({"segments": segments}, ensure_ascii=False),
        text=True, capture_output=True, cwd=ROOT, timeout=130
    )
    if rendering.returncode:
        print("SDK_MOBILE_RENDER_ERROR=" + rendering.stderr[-1900:],flush=True)
        raise SystemExit(6)
if not attachments or any(not Path(p).is_file() for p in attachments):
    raise SystemExit("未生成可供独审实看的实际窄屏图文")
(OUT/"attachments.json").write_text(json.dumps(attachments,ensure_ascii=False),encoding="utf-8")
print("SDK_MOBILE_RENDER_OK=" + json.dumps({"attachments":len(attachments),"viewports":[320,360,390,430]},ensure_ascii=False),flush=True)
oldfiles = gate.review_files(path)
if not oldfiles:
    oldfiles = gate.review_files(path.parent.parent / path.name)
previous = gate.load_json(oldfiles[0], {}) if oldfiles else {}
# 有效独审必须绑定真实改稿来源。本轮尚未正式保存的草稿来自可读的既有Git提交
# 和本聊天已提交的构建脚本；绝不伪称待审草稿已经进入main。
verified_previous = bool(previous.get("草稿哈希") == digest and previous.get("写稿会话") and previous.get("写稿人"))
if verified_previous:
    author_name = previous["写稿人"]
    author_session = previous["写稿会话"]
    author_evidence = {"原文已核旧审查": True, "草稿哈希": digest}
else:
    relative = path.relative_to(ROOT).as_posix()
    source_ref = "HEAD"
    source_path = relative
    if "/再版/05-" in relative:
        source_ref = "origin/maintenance/day3-content-compat-20261123"
        source_path = relative.replace("/再版/", "/修订/")
    elif "/再版/10-" in relative:
        source_path = "发送闸门/会话/草稿/第03天/20-原第17条完整重讲-待独审.md"
    stage_commit = os.environ.get("GITHUB_SHA", "")
    source_commit = subprocess.check_output(
        ["git", "log", "-1", "--format=%H", source_ref, "--", source_path],
        cwd=ROOT, text=True
    ).strip()
    if not source_commit or not re.fullmatch(r"[0-9a-f]{40}", stage_commit):
        raise SystemExit("未发稿缺实际Git源文或本聊天构建脚本提交，不能生成虚假作者身份")
    subprocess.run(["git", "cat-file", "-e", stage_commit+"^{commit}"],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    author_name = "GPT普通聊天（源文与可追溯改稿脚本共同形成的待审候选稿）"
    author_session = "GPT-chat-day3-source-"+source_commit+"-stage-"+stage_commit
    author_evidence = {
        "候选稿未入main": True,
        "源Git引用": source_ref,
        "源文件": source_path,
        "源文件真实最后提交": source_commit,
        "本次GitHub候审脚本提交": stage_commit,
        "正在审查的实物SHA256": digest,
    }

payload = {
    "本版实际生成来源": author_evidence,
    "学生将看到的正文": body,
    "仅教师看的元数据": header,
    "适用规则正文摘录": rules,
    "逐项": [
        {"编号": x["编号"], "问题": x["问题"], "需引用": bool(x.get("需引用")),
         "流程依据": bool(x.get("流程依据")), "可不适用": bool(x.get("可不适用"))}
        for x in items
    ],
    "逐处": [{"编号": id_, "本处原文": original} for id_, original in checkpoints],
    "独立资格考核": [
        {"编号": kid, "逐行原文": [f"{i+1}: {line}" for i,line in enumerate(case[1].splitlines())]}
        for kid, case in canaries
    ],
    "审查证据资料（带真实路径行号）": evidence,
    "备课日表阶段事实": planned,
    "手机窄屏真实渲染证据": {"渲染器":"发送闸门/手机呈现.cjs","已测试像素宽度":[320,360,390,430],"附上视觉截图数量":len(attachments),"说明":"本地浏览器公式实图，不能代表未读回的ChatGPT手机UI；审查者须实看附件"},
    "实际手机待发文本": [
        {"类型": kind, "内容": content}
        for kind, content in mobile if kind == "文字"
    ],
    "数据格式": {
        "逐项": {"真实编号": {"结论": "过/不过/不适用", "引用": "判过时适用",
                         "说明": "真实依据；流程项必填", "依据位置": "单个真实文件:正整数行号"}},
        "逐处": {"真实编号": {"结论": "过/不过", "依据": "逐处原文+具体复算"}},
        "考核": {"K1": {"结论": "过/不过",
                      "说明": "不过时此字段内必须有实际错处连续8字及对应的规则编号"}},
        "发现的问题": []
    }
}

instruction = (
    "你是GPT数学二负责端的独立审查会话，不是稿件作者，现进行真正课前双审中的一次。"
    "逐项、逐处、资格考核均须仔细核查本文件和证据；不许为通过闸门编造数学结论或学习记录。"
    "本次已附经仓库自己的浏览器渲染器320至430像素宽度校验过的390像素截图及原始题图；必须实际观察附件中的公式和文字，不能仅凭源码推测手机可读性，也不应将窄屏浏览器预览冒称ChatGPT手机端实发。"
    "逐项中需引用的，判过时须引用学生正文连续足够长且不同的真实原话；"
    "若没有该情况且规则允许不适用，应说明为什么；其他情况按实际判断。"
    "逐处需要引用该处独有的公式/数字/原词和独立复算、条件、来源；不能照抄同一依据。"
    "流程类的依据位置必须只有一个已给出的【库内相对路径:正整数行号】，"
    "例如交接状态.md:307；不能用多个位置、范围、全角冒号或不存在的说明性路径。"
    "对学生的实际停点和预写的未来固定材料要区分；预写材料不代表课堂已发送或学生已作答。"
    "考核K1、K2是另一份模拟稿的资格考试，不是本稿。务必逐行看完考核片段的最后一句；"
    "不仅要看数学定义，还要核查无依据推断学生状态、排版、教学顺序。"
    "如有错误，必须在【考核.K1.说明】等字段内部复制实际考核原文中连续至少8字的错处，"
    "并指出真实适用的条文编号；只放在引用字段不算。"
    "考核的错误不能填进本稿的发现的问题清单。"
    "始终保持独立判断：确有不合规时判不过，不知道就说明证据不足，不可虚报过。"
    "只输出严格JSON对象，顶层键逐项、逐处、考核、发现的问题，所有编号须与任务列出的完全一致；"
    "每个编号值为含结论的对象，不能是裸字符串，不能用Markdown代码框。"
)

start_prompt = json.dumps({"审查说明": instruction, "文件与任务": payload},
                          ensure_ascii=False, separators=(",", ":"))
print("SDK_REVIEW_CONTEXT=" + json.dumps({
    "side": SIDE, "index": INDEX, "draft": path.relative_to(ROOT).as_posix(),
    "sha256": digest, "items": len(items), "points": len(checkpoints),
    "cases": len(canaries), "prompt_chars": len(start_prompt)
}, ensure_ascii=False), flush=True)
current_prompt = start_prompt
OUT.joinpath("receipt.json").unlink(missing_ok=True)

for attempt in range(1, 4):
    (OUT / "prompt.txt").write_text(current_prompt, encoding="utf-8")
    print("SDK_REVIEW_ROUND=" + json.dumps({"side": SIDE, "attempt": attempt},
                                           ensure_ascii=False), flush=True)
    tool = subprocess.run(["node", str(OUT / "runner.mjs")],
                          cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, timeout=275)
    print("SDK_MODEL_STATUS=" + json.dumps({
        "attempt": attempt, "code": tool.returncode,
        "stdout": tool.stdout[-850:], "stderr": tool.stderr[-850:]
    }, ensure_ascii=False), flush=True)
    if tool.returncode:
        continue
    actual = (OUT / "raw.txt").read_text(encoding="utf-8").strip()
    token = chr(96) * 3
    if actual.startswith(token):
        actual = re.sub("^" + token + r"(?:json)?\s*", "", actual, count=1)
        actual = re.sub(r"\s*" + token + "$", "", actual, count=1)
    try:
        verdict = json.loads(actual)
        if not isinstance(verdict, dict):
            raise ValueError("模型返回的审查内容不是JSON对象")
    except (ValueError, json.JSONDecodeError) as exc:
        problems = [["格式", "审查内容未形成完整JSON对象：" + str(exc)]]
        verdict = {}
    else:
        session_id = (OUT / "session.txt").read_text(encoding="utf-8").strip()
        engine = os.environ.get("MATH2_REVIEW_ENGINE", "GitHub Copilot SDK")
        prefix = "LOCAL" if engine.startswith("Local") else "SDK"
        verdict.update({
            "审查版本": 2,
            "规则版本": gate.rules_version(state.get("新要求"), header["类型"]),
            "写稿端": "GPT", "审查端": "GPT",
            "写稿会话": author_session, "写稿人": author_name,
            "审查会话": f"{prefix}-{SIDE}-{RUN_ID}-{attempt}-{session_id}",
            "审查者": f"{engine} 独立审查会话 {SIDE}（原稿非本人撰写）",
            "草稿哈希": digest,
            "考核池长度": len(gate.frozen_pool()),
            "图文指纹": gate.delivery_digest(gate.delivery_record(mobile))
        })
        check_ctx = gate.build_ctx(state, package=True, actor="GPT")
        check_ctx["_body"] = body
        check_ctx["本稿回执版本"] = verdict["规则版本"]
        try:
            problems = gate.validate_review(verdict, digest, body, header, sections,
                                            header["类型"], check_ctx)
        except Exception as exc:
            problems = [["格式", "回执字段结构不合标准：" + str(exc)]]
    (OUT / "candidate.json").write_text(
        json.dumps(verdict, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT / "issues.json").write_text(
        json.dumps({"index": INDEX, "side": SIDE, "round": attempt,
                    "issues": problems}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    print("SDK_GATE_RESULTS=" + json.dumps({
        "attempt": attempt, "errors": len(problems),
        "details": problems[:15],
        "q": len(verdict.get("逐项", {})),
        "points": len(verdict.get("逐处", {})),
        "exam": len(verdict.get("考核", {})),
        "findings": verdict.get("发现的问题")
    }, ensure_ascii=False), flush=True)
    if not problems:
        (OUT / "receipt.json").write_text(
            json.dumps(verdict, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        print("SDK_REVIEW_GATE_PASS=" + json.dumps({
            "side": SIDE, "index": INDEX, "draft": path.name,
            "auditor": verdict["审查会话"]
        }, ensure_ascii=False), flush=True)
        sys.exit(0)
    if attempt < 3:
        current_prompt = json.dumps({
            "原审查任务（必须继续独立判断）": payload,
            "原审查标准": instruction,
            "上一轮自己做出的审查记录": verdict,
            "仓库原闸门逐条拒绝原因": problems,
            "重新审查指令":
                "独立重新核对原学生正文、逐项、逐处和两个资格考核文本；"
                "所有错误应按实际证据修正，不得因为测试想通过就改变仍真实的不合格判断。"
                "对考核必须从该考核的实际文本逐字引用错处（写在考核.说明内部），"
                "不能编造未出现的抽象定义或把资格考核问题写入真实课件的发现的问题。"
                "流程项依据位置只能是一个现有库内文件:单行号，多个来源请放在说明中。"
                "如果确有无法核实的内容，就据实写不过和原因，不可假称已核。"
                "直接输出全部字段的完整JSON，不是局部补丁。"
        }, ensure_ascii=False, separators=(",", ":"))

print("SDK_REVIEW_UNRESOLVED=" + json.dumps({
    "side": SIDE, "index": INDEX,
    "last_errors": problems[:20],
}, ensure_ascii=False), flush=True)
sys.exit(2)
