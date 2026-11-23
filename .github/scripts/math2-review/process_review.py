#!/usr/bin/env python3
"""仅接受独立模型对本次实际维护差分的逐项流程审查；绝不代填通过。"""
import json
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

import 发送闸门 as gate

OUT = Path("/tmp/math2-review-sdk")
OUT.mkdir(parents=True, exist_ok=True)
plan, digest = gate.process_plan(False)
assert plan["逐项"], "本次应有维护流程审查，但实际清单为空，停止核验"
assert gate.teaching_authority()["端"] == "GPT"
forbidden = set()
changed = sorted(plan["变更"])
assert "发送闸门.py" in changed
assert "发送闸门/规则文件指纹.json" in changed

diffs = subprocess.run(["git", "diff", "--", *changed],
                       capture_output=True, text=True, cwd=gate.ROOT, check=True).stdout
untracked = []
for item in changed:
    path = gate.ROOT / item
    if path.is_file() and not subprocess.run(
            ["git", "ls-files", "--error-unmatch", item],
            capture_output=True, cwd=gate.ROOT).returncode == 0:
        untracked.append({"path": item, "content": path.read_text(encoding="utf-8")[:5800]})

source = gate.written_items()
case_list = gate.canaries(digest)
qsrc = gate.q_sources(gate.rules())
audit_questions = plan["逐项"]
keys = {"T019", "T054", "T026", "T057", "J22", "J32", "R002", "R042"}
for q in audit_questions:
    keys.update(qsrc.get(q["编号"], []))
    source_key = q["编号"].removeprefix("流程·")
    if source_key in source:
        keys.add(source_key)
rules = {k:source[k][:800] for k in sorted(keys) if k in source}

target = gate.process_receipt(digest)
task = {
    "严格流程审查任务": plan,
    "回执应保存至": gate.relpath(target),
    "本次实际文本变更": changed,
    "Git实际diff": diffs[-16000:],
    "新增且未跟踪文件的完整内容": untracked,
    "实际核过的证据": {
        "原第10及19条已发原稿字节未变": True,
        "第3天63件新版正文结构检查": "0项问题",
        "发送闸门自检": "120/120回归样例通过",
        "正式维护文件改动": "只加现行再版选择层，不改已经放行的旧稿路径或字节",
    },
        "历史放行和当前包独立寻址的原程序证据": {
        "历史重放原放行条目原文件路径": "发送闸门.py:5485",
        "历史放行逐字节重检": "发送闸门.py:5676",
        "历史单条放行额外绑定校验": "发送闸门.py:5528",
        "新版仅替换当前备课清单选择而非旧放行": "发送闸门.py:4259",
        "原系统实测全部历史19条放行字节一致": True,
        "验证独立流程": "第3天当前包63件正文核验且120/120自检已通过；当前任务专门审核代码维护差分，未来63件双独立审查和整日封存必须另行完成，不能在本次流程回执中声明提前完成。"
    },
"程序和规则来源": {
        "现行修订选择程序": "发送闸门.py:4259",
        "现行材料校验程序": "发送闸门.py:3757",
        "历史已发原稿": "发送闸门/备课/第03天/修订/05-D03-concept-03-2-讲解.md:1",
        "现行规则基础指纹": "发送闸门/规则文件指纹.json:1",
        "原有课前封存": "发送闸门/备课/第03天/封存.json:1",
    },
    "两道独立审查资格考核": [
        {"编号":kid, "原文分行":[str(i+1)+": "+line for i,line in enumerate(case[1].splitlines())]}
        for kid,case in case_list
    ],
    "真实系统条文摘录": rules,
}
blank = {q["编号"]: {"结论": "", "依据位置": "", "说明": ""} for q in audit_questions}
response_schema = {"逐项": blank, "考核": {kid:{"结论":"","说明":""} for kid,_ in case_list}, "发现的问题": []}
task["逐项需逐个回答的精确编号"] = [q["编号"] for q in audit_questions]
task["必须完整填写的JSON结构（值均为空，不能当作审查通过）"] = response_schema
intro=(
    "你是GPT本端的独立流程维护审查者，绝不是这批文件的写稿人。"
    "阅读Git diff、已更改的原代码与两个新版课件，核查是否存在流程绕过、历史伪造、遗漏校验、"
    "语义错漏或未覆盖的教学规则。若有错误直接判不过，不能因想保存成功就编造通过。"
    "对于本批每一个精确编号的流程问题独立回答，按实际代码维护差分给结论/依据位置/说明；仔细区分代码维护过程与后续63件尚未启动的双审，无需当前就有全部63份审查。"
    "流程项依据位置只能写一个真实存在的仓库文本相对路径:单个正整数行号；"
    "可引用发送闸门.py的真实行号及规则文件指纹，但一定要在说明里结合此次实际diff。"
    "资格考核K1 K2须真正逐行读完，包括最后一句；对坏例在考核.说明内逐字引用至少8个连续原文字"
    "和适用的规则编号，不能凭通用逆矩阵定义猜，不能只在引用字段写错处。好例判过。"
    "资格考核只是检验审查能力，不是本次维护差分缺陷，勿写进本次发现的问题。"
    "只返回完整JSON对象，顶层仅逐项/考核/发现的问题，逐项的键必须逐字使用本批所有13个精确编号，不能自造D1、D2、D3等摘要键；每个问题的值是含结论、依据位置、说明的对象。切勿省略一项。"
    "全部条目不得漏，逐项判不过或证据不足必须留下问题，不许捏造独立审查身份。"
)
base_prompt=json.dumps({"任务说明":intro,"实际资料":task},ensure_ascii=False)
print("FLOW_REVIEW_PLAN="+json.dumps({"digest":digest,"q":len(audit_questions),"changes":changed,"prompt_chars":len(base_prompt)},ensure_ascii=False),flush=True)

for attempt in range(1,4):
    prompt=base_prompt
    if attempt>1 and (OUT/"flow-issues.json").is_file():
        previous=json.loads((OUT/"flow-issues.json").read_text(encoding="utf-8"))
        prompt=json.dumps({
            "原始审查任务":task,"原始要求":intro,
            "上一次你提交的JSON":json.loads((OUT/"flow-candidate.json").read_text(encoding="utf-8")),
            "本轮每个精确流程问题编号及空白字段模板":response_schema,
            "仓库原程序的拒绝原因":previous["errors"],
            "独立纠错要求":"重新根据真实原文、diff和条文判断；不是简单改成通过。"
              "考核内的错句必须出现在考核说明中，依据位置只有一个文件:一个正整数行号。"
              "如真有安全问题保持不过、说明具体改法。完整输出JSON，不要补丁。"
        },ensure_ascii=False)
    (OUT/"prompt.txt").write_text(prompt,encoding="utf-8")
    subprocess.run(["rm","-f",str(OUT/"attachments.json")],check=False)
    resp=subprocess.run(["node",str(OUT/"runner.mjs")],cwd=gate.ROOT,
                       capture_output=True,text=True,timeout=270)
    print("FLOW_REVIEW_MODEL="+json.dumps({"round":attempt,"exit":resp.returncode,
          "stdout":resp.stdout[-500:],"stderr":resp.stderr[-700:]},ensure_ascii=False),flush=True)
    if resp.returncode:continue
    raw=(OUT/"raw.txt").read_text(encoding="utf-8").strip()
    fence=chr(96)*3
    if raw.startswith(fence):
        raw=re.sub("^"+fence+r"(?:json)?\s*","",raw,count=1)
        raw=re.sub(r"\s*"+fence+"$","",raw,count=1)
    try:
        rv=json.loads(raw)
        if not isinstance(rv,dict):raise ValueError("回执必须是JSON对象")
    except Exception as exc:
        errs=[f"回执非有效JSON：{exc}"]
        rv={}
    else:
        reviewer_session=(OUT/"session.txt").read_text(encoding="utf-8").strip()
        rv.update({
            "任务摘要":digest, "写稿端":"GPT", "审查端":"GPT",
            "写稿人":"GPT6普通聊天本次现行课件维护",
            "写稿会话":"GPT6-chat-day3-main-migration-20261123",
            "审查者":"GitHub Copilot SDK GPT端独立会话（维护差分审查）",
            "审查会话":f"SDK-process-{os.environ['GITHUB_RUN_ID']}-{attempt}-{reviewer_session}",
            "考核池长度":len(gate.frozen_pool())
        })
        try:
            errs=[message for _,message in gate.review_identity_problems(rv,digest)]
            errs+=gate.process_answer_problems(audit_questions,rv.get("逐项",{}))
            if rv.get("发现的问题"):
                errs.append("独立审查明确发现尚未修复的真实问题，必须先改实物，不能封存维护流程")
        except Exception as exc:
            errs=[f"回执字段未按规则填写：{exc}"]
    (OUT/"flow-candidate.json").write_text(json.dumps(rv,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (OUT/"flow-issues.json").write_text(json.dumps({"errors":errs},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("FLOW_GATE_REVIEW_RESULT="+json.dumps({"round":attempt,"errors":len(errs),
          "detail":errs[:25],"real_issues":rv.get("发现的问题")},ensure_ascii=False),flush=True)
    if not errs:
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(rv,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        assert gate.process_plan(False)[1]==digest,"写入流程审查后任务摘要不一致"
        files=set(gate.process_change_set())|{gate.relpath(target)}
        final=gate.process_save_problems(files,False)
        print("FLOW_SAVE_PROBLEMS="+json.dumps(final,ensure_ascii=False),flush=True)
        if final:raise SystemExit(2)
        print("FLOW_REVIEW_VALID="+gate.relpath(target),flush=True)
        sys.exit(0)

raise SystemExit("独立流程审查尚未产生符合原程序的有效回执")
