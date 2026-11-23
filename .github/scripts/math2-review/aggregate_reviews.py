#!/usr/bin/env python3
"""Consolidate true independent reviewer receipts. Never fill missing approvals."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import 发送闸门 as gate

artifacts=Path("/tmp/math2-review-artifacts")
if not artifacts.is_dir():
    raise SystemExit("未下载独立审查 artifacts，停止汇总")
day=3
directory=gate.PREP_DIR/f"第{day:02d}天"
drafts=gate.prepared_drafts(directory)
if len(drafts)!=63:
    raise SystemExit(f"现行第3天已不是63件（实际 {len(drafts)}），取消旧结果")
state=gate.load_session(day)
base_version=gate.rules_version()
print("AUDIT_AGGREGATOR_BASE="+json.dumps({
 "head":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
 "base_version":base_version,"count":len(drafts)
},ensure_ascii=False),flush=True)

written=[]
present=0
missing=[]
conflicts=[]
for idx,(p,h,b) in enumerate(drafts,1):
    raw=p.read_text(encoding="utf-8")
    digest=hashlib.sha256(raw.encode("utf-8")).hexdigest()
    checked=[]
    for side in ("A","B"):
        location=artifacts/f"math2-audit-{side}-{idx}"/"receipt.json"
        permanent=p.parent/(p.name+f".审查-GPT-SDK-{side}.json")
        if not location.is_file() and not permanent.is_file():
            missing.append({"index":idx,"side":side,"reason":"没有独立审核通过回执"})
            continue
        rv=json.loads((permanent if permanent.is_file() else location).read_text(encoding="utf-8"))
        if not isinstance(rv,dict) or rv.get("草稿哈希")!=digest:
            raise SystemExit(f"第{idx}件 {side} 已保存的审核字节身份不一致")
        if rv.get("审查端")!="GPT" or rv.get("写稿端")!="GPT":
            raise SystemExit(f"第{idx}件 {side} 审核负责端不一致")
        if not rv.get("审查会话","").startswith((f"SDK-{side}-", f"LOCAL-{side}-")):
            raise SystemExit(f"第{idx}件 {side} 独立会话身份不匹配")
        if rv.get("规则版本")!=gate.rules_version(state.get("新要求"),h["类型"]):
            raise SystemExit(f"第{idx}件 {side} 审核规则版本过时")
        author=rv.get("写稿会话");reviewer=rv.get("审查会话")
        if not author or not reviewer or author==reviewer:
            raise SystemExit(f"第{idx}件 {side} 写稿审查身份不独立")
        ctx=gate.build_ctx(state,package=True,actor="GPT")
        ctx["_body"]=b
        ctx["本稿回执版本"]=rv["规则版本"]
        problems=gate.validate_review(rv,digest,b,h,gate.sections(b),h["类型"],ctx)
        if problems:
            raise SystemExit(f"第{idx}件 {side} 原闸门重审失败：" + str(problems[:6]))
        checked.append(rv)
        present+=1
        if not permanent.is_file():
            permanent.write_text(json.dumps(rv,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
            written.append(permanent.relative_to(gate.ROOT).as_posix())
    if len(checked)==2:
        if checked[0]["审查会话"]==checked[1]["审查会话"]:
            raise SystemExit(f"第{idx}件两位审查者使用同一会话")
        if checked[0]["写稿会话"]!=checked[1]["写稿会话"]:
            raise SystemExit(f"第{idx}件两位审查者认定的真实写稿会话不一致")
    if idx%10==0 or idx==63:
        print("AUDIT_AGGREGATOR_PROGRESS="+json.dumps({"materials":idx,"valid_total":present,"new":len(written),"missing_so_far":len(missing)},ensure_ascii=False),flush=True)

status={
 "materials":63,"total_required":126,
 "valid_reviews":present,"new_receipts":len(written),
 "missing_count":len(missing),"missing":missing,
 "base_version":base_version
}
Path("/tmp/math2-63-review-status.json").write_text(json.dumps(status,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print("AUDIT_AGGREGATOR_RESULTS="+json.dumps(status,ensure_ascii=False),flush=True)
if not written and present==0:
    raise SystemExit("0份合法新旧双审回执，禁止保存")
if missing:
    print("AUDIT_AGGREGATOR_PARTIAL_ONLY=TRUE",flush=True)
    print("AUDIT_AGGREGATOR_CANNOT_SEAL=缺失真实独立审查，不能冒充全部完成",flush=True)
else:
    assert present==126
    print("AUDIT_AGGREGATOR_ALL_126_VALID=TRUE",flush=True)
