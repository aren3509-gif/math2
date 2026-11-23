#!/usr/bin/env python3
"""Single genuine independent SDK session, separated Q review phases; original gate is final judge."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import 发送闸门 as g

work=Path("/tmp/math2-flow-v2")
work.mkdir(parents=True,exist_ok=True)
plan,digest=g.process_plan(False)
if not plan.get("逐项"):raise SystemExit("真实维护流程审查清单不存在")
assert g.teaching_authority()["端"]=="GPT"
changed=plan["变更"]
assert "发送闸门.py" in changed and "发送闸门/规则文件指纹.json" in changed
written=g.written_items()
qs=plan["逐项"]
rawdiff=subprocess.run(["git","diff","--","发送闸门.py","发送闸门/规则文件指纹.json"],
                       capture_output=True,text=True,check=True).stdout
untracked={}
for file in changed:
    p=g.ROOT/file
    exists=subprocess.run(["git","ls-files","--error-unmatch",file],
                          capture_output=True).returncode==0
    if p.is_file() and not exists:
        untracked[file]=p.read_text(encoding="utf-8")[:13000]
old_lock=g.load_json(g.ROOT/"授课权.json",{})
release_state=g.load_session(3)
records=release_state.get("归档放行",[])+release_state.get("放行",[])
historical=[
    {"序号":e["序号"],"文件":e["文件"],"当时草稿哈希":e["哈希"]}
    for e in records if e.get("序号") in (10,19)
]
assert len(historical)==2
for e in historical:
    path=g.ROOT/e["文件"]
    actual=hashlib.sha256(path.read_bytes()).hexdigest()
    assert actual==e["当时草稿哈希"],"历史放行原件发生改动"
context={
    "主讲独立审查性质":"本次是系统代码/课件迁移的独立维护流程审查，之后仍须63件各两份真审并原封存，现在绝不得声称已完成",
    "当前真实问题":"旧封存规则和现行要求不符，尤其已发原稿不可就地覆盖。依原程序增设再版优先级仅用于新的课前备课包；原来19条历史放行仍按record['文件']独立读原路径+哈希。",
    "待审本批变更":changed,
    "真实Git修改差分":rawdiff[-17000:],
    "新课件与维护记录":untracked,
    "历史旧10/19条确切原稿":historical,
    "原代码中旧放行重放路径依据":"发送闸门.py:5485（replay_problems由记录e['文件']读取）和发送闸门.py:5676（release_evidence读旧文件并核SHA）",
    "新选择层与重放彼此不同":"发送闸门.py:4259（package_files选新课前材料）；历史重放不使用这个函数",
    "原样回归核验":"现场已经使用源脚本重做697条规则、120/120回归样例、现行备课63件结构和正文检验0失败",
    "未完成边界":"没有声称63件新版本双审完成，没有报开课，日结与学生进度未修改，授课权仍在原GPT持权会话",
    "当前用户指令":"数学二需正常聊天模式按照真实规则过闸；本批最终必须用原协作同步.py save dry-run及正式save经远端读回，未经审核不能提前推送。",
}
# 如实从本次工作区读取校验材料和行号；每一项均配真实文件而非口头宣称。
source_paths=[
  '发送闸门.py','发送闸门/说明.md',
  '系统原件/方案/教学规则.md','进度/讲课框架.md',
  '系统原件/学习记录/教师问题与整改表.md',
  '系统原件/学习记录/教学问题与改进记录.md',
  '系统原件/方案/系统维护/系统问题与整改表.md',
  '系统原件/学习记录/系统状态.json',
  '交接状态.md','授课权.json',
  '进度/第3天规则迁移真实维护记录.md',
  'tests/test_day3_versioned.py',
  'tests/test_day3_mobile.py',
  '发送闸门/备课/第03天/再版/05-D03-concept-03-2-讲解.md',
  '发送闸门/备课/第03天/再版/10-D03-concept-03-5-讲解.md'
]
anchors={
  '发送闸门.py':('def package_files','def process_save_problems','def verify_prepared_drafts','def replay_problems','def check_delivery'),
  '系统原件/学习记录/教师问题与整改表.md':('J37','J51','第3天第17条'),
  '系统原件/学习记录/教学问题与改进记录.md':('T074','T075','第3天第17条'),
  '系统原件/方案/系统维护/系统问题与整改表.md':('S27','S40','S55','第3天手机端'),
  '进度/第3天规则迁移真实维护记录.md':('本批次归属','三表','同类传播','尚欠','实测','正式'),
  '系统原件/学习记录/系统状态.json':('activeMaintenance','currentTask'),
  '交接状态.md':('第3天第17条','D03-17-01','暂停日结'),
}
evidence={}
for rel in source_paths:
    p=g.ROOT/rel
    if not p.is_file():continue
    try:lines=p.read_text(encoding='utf-8-sig').splitlines()
    except (OSError,UnicodeError):continue
    needles=anchors.get(rel,('第3天','审查','保存','回归','原始','当前'))
    indices=[i for i,line in enumerate(lines) if any(k in line for k in needles)]
    selected=set(range(min(4,len(lines))))
    selected.update(indices[:6])
    selected.update(indices[-9:])
    source_bytes=p.read_bytes()
    evidence[rel]={
      'sha256':hashlib.sha256(source_bytes).hexdigest(),
      'numbered_lines':[f'{i+1}: {lines[i][:240]}' for i in sorted(selected)[:20]],
      'total_lines':len(lines)
    }
context['已从真实工作区读取的行号证据']=evidence
context['独立审核必核原件路径']=source_paths
context['本批办理顺序和未发生事项']='现在先独立核验维护差分；只有核验通过后才执行save、63件分别双审、封存和开课。将未来待完成事项如实标待办，不能说已经通过；对不属于本次准备保存阶段的日结或释放义务，须查实适用条件后独立判定不适用，而非为通过假称完成。'
rules={}
for q in qs:
    key=q["编号"].removeprefix("流程·")
    if key in written:rules[key]=written[key][:900]
for key in ("T019","T054","T026","T057","J22","J32","R042"):
    if key in written:rules[key]=written[key][:900]
cases=[
    {"编号":kid,"原文分行":[f"{i+1}: {line}" for i,line in enumerate(content[1].splitlines())],
     "原登记来源文本":content[2]}
    for kid,content in g.canaries(digest)
]
prompts=[]
for n,start in enumerate(range(0,len(qs),4),1):
    subset=qs[start:start+4]
    keys=[q["编号"] for q in subset]
    template={"逐项":{key:{"结论":"","依据位置":"","说明":""} for key in keys},
              "发现的问题":[]}
    msg={
        "身份":"你是一位完全独立于GPT主会话写稿人之外的维护审核员，须对实际文件核实事实而不是帮助通过测试",
        "说明":"请只回答本轮给出的完整编号清单，不能省略、不写D1/D2等摘要键；所有结论必须来自真实diff和规则，允许不过或不适用。",
        "审查问题":subset,
        "现行对应条文":{q["编号"].removeprefix("流程·"):rules.get(q["编号"].removeprefix("流程·"),"") for q in subset},
        "维护事实与可查证据":context,
        "必须完整返回的空白JSON模板":template,
        "填写条件":"必须给每个编号含结论（过/不过/不适用）、真实仓库路径:单个正整数行号、至少10个字说明。代码修改前后必须实际对比，学生尚未上课的双审绝不能宣称已经完成；支持后续流程的准备本身不等于修改过旧学生放行。",
    }
    prompt=("你有真实库内文件的读取工具view和以下来自当前检出的带行号文件证据。请对每项依照真实diff逐一独立核验；不要错误声称文件不可读。不能确认的仍应判不过。只输出合法JSON对象不要Markdown。\n"+json.dumps(msg,ensure_ascii=False))
    prompts.append({"phase":f"questions-{n}","prompt":prompt})
exam_task={
    "任务":"同一位独立审查员的资格考试。两段是另行模拟教学稿，和上面的真实维护差分没有关系。逐字检查是否有错误，坏例必须在考核.K1或K2.说明字段里完整引用该考核实际段落至少8字的真正错误原句并写准确条文编号；不能把未出现的抽象定义当作文本证据；好例判过。不能凭模糊记忆猜测。",
    "两段原题":cases,
    "必要真实规则原文":{k:v for k,v in rules.items() if k in ("T019","T054","T026","T057","J22","J32","R042")},
    "必须输出格式":{"考核":{kid:{"结论":"","说明":""} for kid,_ in g.canaries(digest)}},
}
prompts.append({"phase":"qualification","prompt":"只输出真实判断后的完整JSON对象（不能用代码框）\n"+json.dumps(exam_task,ensure_ascii=False)})
(work/"prompts.json").write_text(json.dumps(prompts,ensure_ascii=False),encoding="utf-8")
print("FLOW_V2_PREPARED="+json.dumps({"digest":digest,"q":len(qs),"groups":len(prompts),
"prompt_sizes":[len(x["prompt"]) for x in prompts],
"changed":changed},ensure_ascii=False),flush=True)
resp=subprocess.run(["node",str(work/"process_runner_v2.mjs")],capture_output=True,text=True,
                    cwd=g.ROOT,timeout=1200)
print("FLOW_V2_RUNNER_STATUS="+json.dumps({"code":resp.returncode,"stdout":resp.stdout[-4200:],
 "stderr":resp.stderr[-1700:]},ensure_ascii=False),flush=True)
if resp.returncode:raise SystemExit("独立审查会话未完整执行所有批次，不生成回执")
responses={}
for part in prompts:
    path=work/(part["phase"]+".json.raw")
    raw=path.read_text(encoding="utf-8").strip()
    fence=chr(96)*3
    if raw.startswith(fence):
        raw=re.sub("^"+fence+r"(?:json)?\s*","",raw,count=1)
        raw=re.sub(r"\s*"+fence+"$","",raw,count=1)
    try:
        payload=json.loads(raw)
        if not isinstance(payload,dict):raise ValueError("当前批次不是JSON对象")
    except Exception as e:
        raise SystemExit("独立审核 "+part["phase"]+" 未生成完整合法JSON："+str(e))
    responses[part["phase"]]=payload
details={}
findings=[]
for part in prompts:
    if not part["phase"].startswith("questions-"):continue
    data=responses[part["phase"]]
    answers=data.get("逐项",{})
    if not isinstance(answers,dict):
        raise SystemExit("本批逐项格式不正确："+part["phase"])
    expected={q["编号"] for q in qs[(int(part["phase"].split("-")[-1])-1)*4:int(part["phase"].split("-")[-1])*4]}
    if set(answers)!=expected:
        raise SystemExit("本批缺少精确流程审查编号："+str(expected-set(answers))+"；多出："+str(set(answers)-expected))
    details.update(answers)
    flags=data.get("发现的问题",[])
    if flags:findings.extend(flags if isinstance(flags,list) else [flags])
exam=responses["qualification"].get("考核",{})
if not isinstance(exam,dict) or set(exam)!={"K1","K2"}:
    raise SystemExit("独立资格考核缺K1或K2，不能算通过")
session=(work/"session.txt").read_text().strip()
rv={
 "审查版本":2,
 "任务摘要":digest,
 "写稿端":"GPT","审查端":"GPT",
 "写稿人":"本ChatGPT主会话负责数学二文件维护",
 "写稿会话":"GPT6-chat-day3-main-migration-20261123",
 "审查者":"GitHub Copilot SDK GPT端独立会话（分批逐项代码维护审查）",
 "审查会话":"SDK-process-v2-"+os.environ["GITHUB_RUN_ID"]+"-"+session,
 "考核池长度":len(g.frozen_pool()),"考核":exam,"逐项":details,"发现的问题":findings
}
target=g.process_receipt(digest)
err=[msg for _,msg in g.review_identity_problems(rv,digest)]
err+=g.process_answer_problems(qs,rv["逐项"])
if findings:
    err.append("独立维护审查实际发现问题，禁止无整改就通过")
print("FLOW_V2_EXAM_REAL="+json.dumps(exam,ensure_ascii=False),flush=True)
print("FLOW_V2_GATE_RESULT="+json.dumps({"q":len(details),"cases":len(exam),
 "errors":err[:32],"error_count":len(err),"model_flags":findings},ensure_ascii=False),flush=True)
(work/"candidate.json").write_text(json.dumps(rv,ensure_ascii=False,indent=2)+"\n")
(work/"issues.json").write_text(json.dumps({"errors":err},ensure_ascii=False,indent=2)+"\n")
if err:raise SystemExit("分组独立流程审查未通过原闸门")
target.parent.mkdir(parents=True,exist_ok=True)
target.write_text(json.dumps(rv,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
expected_files=set(g.process_change_set())|{g.relpath(target)}
saved_issues=g.process_save_problems(expected_files,False)
print("FLOW_V2_SAVE_PROBLEMS="+json.dumps(saved_issues,ensure_ascii=False),flush=True)
if saved_issues:raise SystemExit("真实流程审查回执不符合保存规则")
print("FLOW_V2_VALID_RECEIPT="+g.relpath(target),flush=True)
