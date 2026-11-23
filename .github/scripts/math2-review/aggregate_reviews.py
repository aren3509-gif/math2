#!/usr/bin/env python3
"""Consolidate authentic independent review artifacts; never mint a review or a verdict."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

import 发送闸门 as gate

artifacts=Path("/tmp/math2-review-artifacts")
if not artifacts.is_dir():
    raise SystemExit("未下载独立审查 artifacts，停止封存")
day=3
directory=gate.PREP_DIR/f"第{day:02d}天"
drafts=gate.prepared_drafts(directory)
if len(drafts)!=63:
    raise SystemExit(f"现行第3天已不是63件（实际 {len(drafts)}），取消旧结果")
state=gate.load_session(day)
expected=gate.rules_version(state.get("新要求"))
print("AUDIT_AGGREGATOR_BASE="+json.dumps({
 "head":gate.subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
 "base_version":gate.rules_version(),"full_version":expected,"count":len(drafts)
},ensure_ascii=False),flush=True)
written=[]
for idx,(p,h,b) in enumerate(drafts,1):
    raw=p.read_text(encoding="utf-8")
    digest=hashlib.sha256(raw.encode("utf-8")).hexdigest()
    per=[]
    for side in ("A","B"):
        location=artifacts/f"math2-audit-{side}-{idx}"/"receipt.json"
        if not location.is_file():
            raise SystemExit(f"独立审查证据缺失：第{idx}件 {side} / {location}")
        rv=json.loads(location.read_text(encoding="utf-8"))
        if not isinstance(rv,dict):
            raise SystemExit(f"第{idx}件审查不是JSON对象")
        if rv.get("草稿哈希")!=digest:
            raise SystemExit(f"第{idx}件 {side} 审查草稿字节已变化")
        if rv.get("审查端")!="GPT" or rv.get("写稿端")!="GPT":
            raise SystemExit(f"第{idx}件 {side} 审查负责端不同")
        if not rv.get("审查会话","").startswith(f"SDK-{side}-"):
            raise SystemExit(f"第{idx}件 {side} 独立会话身份不匹配")
        if rv.get("规则版本") != gate.rules_version(state.get("新要求"),h["类型"]):
            raise SystemExit(f"第{idx}件 {side} 所审规则版本过时")
        author=rv.get("写稿会话")
        reviewer=rv.get("审查会话")
        if author==reviewer or not author or not reviewer:
            raise SystemExit(f"第{idx}件 {side} 作者与审查身份不独立")
        review_ctx=gate.build_ctx(state,package=True,actor="GPT")
        review_ctx["_body"]=b
        review_ctx["本稿回执版本"]=rv["规则版本"]
        problems=gate.validate_review(rv,digest,b,h,gate.sections(b),h["类型"],review_ctx)
        if problems:
            raise SystemExit(f"第{idx}件 {side} 原闸门复审失败：" + str(problems[:5]))
        per.append(rv)
        file=p.parent/(p.name+f".审查-GPT-SDK-{side}.json")
        if file.exists():
            existing=json.loads(file.read_text(encoding="utf-8"))
            if existing!=rv:
                raise SystemExit(f"第{idx}件 {side} 已有不同审查，禁止覆盖")
        else:
            file.write_text(json.dumps(rv,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        written.append(file.relative_to(gate.ROOT).as_posix())
    if per[0]["审查会话"]==per[1]["审查会话"]:
        raise SystemExit(f"第{idx}件 A、B 并非两个独立审查会话")
    if per[0]["写稿会话"]!=per[1]["写稿会话"]:
        raise SystemExit(f"第{idx}件 A、B 认定的原稿最后作者会话不一致")
    if idx%10==0 or idx==63:
        print("AUDIT_AGGREGATOR_PROGRESS="+json.dumps({"materials":idx,"valid_receipts":len(written)},ensure_ascii=False),flush=True)
if len(written)!=126:
    raise SystemExit("独立审查缺少126份有效回执")
print("AUDIT_AGGREGATOR_ALL_126_VALID="+json.dumps({"materials":63,"verified_receipts":len(written),"rules_base":gate.rules_version()},ensure_ascii=False),flush=True)
