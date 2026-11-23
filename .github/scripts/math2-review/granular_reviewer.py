#!/usr/bin/env python3
"""Independent actual original-gate reviewer: inspect one Q/checkpoint/canary at a time.
No gate patches, no fabricated verdicts, no changed student records. Candidate requires gate validation.
"""
import hashlib,json,os,re,sys,time,uuid
from pathlib import Path
from urllib.request import Request,urlopen
import 发送闸门 as gate

SIDE=os.environ["MATH2_REVIEW_SIDE"]
INDEX=int(os.environ["MATH2_REVIEW_INDEX"])
MODEL=os.getenv("MATH2_REVIEW_MODEL","qwen3-vl:4b-instruct")
OUT=Path("/tmp/math2-granular")
OUT.mkdir(parents=True,exist_ok=True)
ROOT=gate.ROOT
state=gate.load_session(3)
drafts=gate.prepared_drafts(gate.PREP_DIR/"第03天")
assert len(drafts)==63
assert 1<=INDEX<=len(drafts)
path,header,body=drafts[INDEX-1]
raw=path.read_text(encoding="utf8")
digest=hashlib.sha256(raw.encode("utf8")).hexdigest()
ctx=gate.build_ctx(state,package=True,actor="GPT")
ctx["_body"]=body
sections=gate.sections(body)
items=gate.review_items(header["类型"],sections,ctx)
points=gate.checkpoints(body,header,sections,ctx)
tests=gate.canaries(digest)
rulebook=gate.written_items()
sources=gate.q_sources(ctx["rules"])
print("GRANULAR_CONTEXT="+json.dumps({"side":SIDE,"index":INDEX,"file":str(path.relative_to(ROOT)),"sha256":digest,"q":len(items),"points":len(points),"tests":len(tests),"model":MODEL},ensure_ascii=False),flush=True)

def collect_evidence(rel,terms,limit=8):
    path=ROOT/rel
    if not path.is_file(): return []
    lines=path.read_text(encoding="utf-8-sig").splitlines()
    hits=[(i+1,line) for i,line in enumerate(lines) if any(k in line for k in terms)]
    chosen=hits[-limit:] if hits else []
    return [f"{rel}:{n} {v[:220]}" for n,v in chosen]

extra=[]
extra+=collect_evidence("交接状态.md",["第3天第17条","复验2020","F041","第3天仍","待提交"],limit=7)
extra+=collect_evidence("系统原件/资料/教学备课母本/N1训练与补救/复验净题/D03-retest-01.md",["2020","行列式","作答"],limit=6)
extra+=collect_evidence("发送闸门/说明.md",["独立审查","两份不同","判“过”"],limit=5)
term_data=gate.terms()["术语"]
term_evidence=[{"词":x["词"],"已讲":x.get("已讲",[])} for x in term_data if x.get("词") in ("行列式","矩阵","方阵","逆矩阵","余子式","代数余子式","转置")]

def ask(prompt,question_id,images=None,max_output=650):
    if images is None: images=[]
    payload={
      "model":MODEL,
      "messages":[{"role":"system","content":"你是一名独立的考研数学二课堂审查者。你不是原稿作者。只报告自己核实的结论；凡证据不够或内容不合规必须判不过。不要猜审核标准，也不要把未来题目当作学生已作答。仅输出合法JSON对象。"},
                  {"role":"user","content":json.dumps(prompt,ensure_ascii=False),**({"images":images} if images else {})}],
      "stream":True,"think":False,"format":"json",
      "options":{"temperature":0.15,"seed":17 if SIDE=="A" else 193,"num_ctx":8192,"num_predict":max_output},
    }
    req=Request("http://127.0.0.1:11434/api/chat",data=json.dumps(payload,ensure_ascii=False).encode("utf8"),headers={"Content-Type":"application/json"},method="POST")
    for attempt in range(2):
        out=""
        started=time.monotonic()
        try:
            with urlopen(req,timeout=680) as response:
                for line in response:
                    if not line.strip():continue
                    obj=json.loads(line)
                    if "error" in obj:raise ValueError(str(obj["error"]))
                    out+=obj.get("message",{}).get("content","")
            parsed=json.loads(re.sub(r"^"+chr(96)*3+r"(?:json)?\s*|\s*"+chr(96)*3+r"$","",out.strip()))
            if isinstance(parsed,dict) and parsed: 
                print("GRANULAR_MODEL_OK="+json.dumps({"id":question_id,"attempt":attempt+1,"seconds":int(time.monotonic()-started),"chars":len(out),"keys":list(parsed.keys())},ensure_ascii=False),flush=True)
                return parsed
            raise ValueError("empty/incomplete object")
        except Exception as exc:
            print("GRANULAR_MODEL_RETRY="+json.dumps({"id":question_id,"attempt":attempt+1,"seconds":int(time.monotonic()-started),"error":str(exc)[:250],"output":out[:170]},ensure_ascii=False),flush=True)
    return {"结论":"不过","说明":"模型未完成独立审核，不能放行"}

def render_images():
    # The original phone renderer must actually produce a screenshot; require a real file.
    import subprocess
    segments=[]
    images=[]
    for i,(kind,content) in enumerate(gate.delivery_plan(body),1):
        if kind=="图":
            p=gate.delivery_asset(content)
            if p.suffix.lower() not in (".png",".jpg",".jpeg",".webp"): raise ValueError("unsupported attached image")
            images.append(p)
            continue
        math=[]
        def sub(m):
            display,expr,_=gate.math_spans(m.group())[0]
            math.append({"display":display,"tex":expr})
            return f"MATHSLOT{len(math)-1}END"
        t=gate.MATH_RE.sub(sub,content)
        pic=OUT/f"phone-{i}.png"
        segments.append({"text":t,"formulas":math,"path":str(pic)})
        images.append(pic)
    p=subprocess.run(["node",str(gate.GATE/"手机呈现.cjs")],input=json.dumps({"segments":segments},ensure_ascii=False),cwd=ROOT,capture_output=True,text=True,timeout=130)
    if p.returncode:raise RuntimeError("Original renderer failed:"+p.stderr[-1000:])
    if any(not p.is_file() for p in images):raise RuntimeError("phone pictures absent")
    print("GRANULAR_PHONE_OK="+json.dumps({"files":len(images),"pixels":[320,360,390,430]},ensure_ascii=False),flush=True)
    return images

images=render_images()
mobile=gate.prepare_delivery(body,state,render=False)
visual_image=[__import__("base64").b64encode(images[0].read_bytes()).decode("ascii")] if images else []

# Writer identity is grounded in a real original review or a real Git source commit, not guessed.
oldreviews=gate.review_files(path)
previous={}
for op in oldreviews:
    data=gate.load_json(op,{})
    if data.get("草稿哈希")==digest and data.get("写稿会话") and data.get("写稿人"):
        previous=data;break
if previous:
    author_session=previous["写稿会话"]
    author_name=previous["写稿人"]
else:
    import subprocess
    last=subprocess.check_output(["git","log","-1","--format=%H","HEAD","--",path.relative_to(ROOT).as_posix()],cwd=ROOT,text=True).strip()
    if not re.fullmatch("[0-9a-f]{40}",last):raise ValueError("No traceable last source author")
    author_session="GPT-original-file-commit-"+last
    author_name="GPT仓库内实际原稿提交（按真实Git提交溯源）"

session="LOCAL-GRANULAR-"+SIDE+"-"+os.environ.get("GITHUB_RUN_ID","manual")+"-"+str(uuid.uuid4())
collected={"逐项":{},"逐处":{},"考核":{},"发现的问题":[]}
for q in items:
    key=q["编号"]
    code_rules={k:rulebook[k][:180] for k in sources.get(key,[]) if k in rulebook}
    task={
      "任务":"只审查一个规则问题。完整阅读本稿，不漏数学、流程、手机或题面问题。证据不足须判不过。不许默认一律通过。输出JSON：结论、引用（如需）、说明、依据位置（如需）。",
      "规则编号":key,"问题":q["问题"],"需原文引用":bool(q.get("需引用")),"需要流程依据":bool(q.get("流程依据")),"允许不适用":bool(q.get("可不适用")),
      "本稿类型":header["类型"],"本稿教师头":header,"本稿原文":body,
      "条文":code_rules,"实际材料证据位置":extra,"审查标准":"判过且需引用时从本稿原文逐字抄连续至少八字的非标题文字；流程依据单独写实际文件:正整数行号。未验证原题或图片时不得写已验证。"
    }
    include_image=bool(re.search("手机|图|可读|排版|显示",q["问题"]))
    ans=ask(task,key,images=visual_image if include_image else None,max_output=700)
    collected["逐项"][key]=ans
    print("GRANULAR_Q="+json.dumps({"id":key,"verdict":ans.get("结论"),"quote":str(ans.get("引用",""))[:50],"explanation":str(ans.get("说明",""))[:75]},ensure_ascii=False),flush=True)

for pid,original in points:
    task={
      "任务":"只审这一处，亲自检查数学或事实，任何不清楚都判不过。输出JSON：结论、依据、说明（可选）。依据必须先引本处具体原词/数字/式子，再写复算条件、已讲日期、图里位置、或对应的具体步骤。不得空话。",
      "这一处编号":pid,"这一处原文":original,"本稿原文":body,
      "定义或术语证据":term_evidence,
      "实际材料路径":extra,
      "具体核验规则":"如果是所以：依据写因为/由...条件；如果是步骤或算式：依据含数字或等式复算；如果是术语：必须明写第N天学过/本段定义的原句；如果是图：必须据实际图核实；如果是接手：必须指出前面第N步或示范对应的同类动作。"
    }
    ans=ask(task,pid,images=visual_image if pid.startswith("图-") else None,max_output=520)
    collected["逐处"][pid]=ans
    print("GRANULAR_POINT="+json.dumps({"id":pid,"verdict":ans.get("结论"),"reason":str(ans.get("依据",""))[:120]},ensure_ascii=False),flush=True)

for kid,(_,example,_) in tests:
    focus={
      "任务":"独立资格考核。此片段是另一篇模拟课堂稿，不是这次草稿。完整逐行检查下面片段和规则；必须独立决定过/不过，不能预设答案。输出JSON：结论、说明。如不过，说明内必须包含片段中的连续至少8个原样字符和实际违反的条文编号/原话；如过，说出为什么没有违规。只审这一段。",
      "考核编号":kid,"考核原文":example,
      "适用审查条文":{k:rulebook[k][:260] for k in ("T019","T026","T054","J22","J32","R042","R036","框架15","框架22","框架30","要求16") if k in rulebook},
      "两端共用判据":"不能使用代码框排矩阵；不能借推测学生疲劳停课；数学符号需正确完整；讲解先用具体例子再抽象命名；按片段具体实际要求，不推测它一定有错。"
    }
    ans=ask(focus,"EXAM-"+kid,max_output=650)
    collected["考核"][kid]=ans
    print("GRANULAR_EXAM="+json.dumps({"id":kid,"verdict":ans.get("结论"),"reason":str(ans.get("说明",""))[:160]},ensure_ascii=False),flush=True)

rv={**collected,
    "审查版本":2,
    "规则版本":gate.rules_version(state.get("新要求"),header["类型"]),
    "写稿端":"GPT","审查端":"GPT",
    "写稿人":author_name,"写稿会话":author_session,
    "审查者":f"本地 Ollama {MODEL} 独立会话 {SIDE}，逐项逐处实审（非原作者）",
    "审查会话":session,
    "草稿哈希":digest,
    "考核池长度":len(gate.frozen_pool()),
    "图文指纹":gate.delivery_digest(gate.delivery_record(mobile)),
}
ctx["本稿回执版本"]=rv["规则版本"]
problems=gate.validate_review(rv,digest,body,header,sections,header["类型"],ctx)
(OUT/"candidate.json").write_text(json.dumps(rv,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
(OUT/"issues.json").write_text(json.dumps({"errors":problems},ensure_ascii=False,indent=2)+"\n",encoding="utf8")
print("GRANULAR_REAL_GATE="+json.dumps({"errors":len(problems),"items":len(items),"points":len(points),"exams":len(tests),"details":problems[:20]},ensure_ascii=False),flush=True)
if problems:sys.exit(2)
(OUT/"receipt.json").write_text(json.dumps(rv,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
print("GRANULAR_PASS="+json.dumps({"file":path.name,"side":SIDE,"reviewer":session},ensure_ascii=False),flush=True)
