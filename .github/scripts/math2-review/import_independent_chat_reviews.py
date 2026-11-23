#!/usr/bin/env python3
"""Import only genuinely authored, independently validated chat review receipts.
Original math2 gate is never patched or bypassed. No student or gate files are staged.
"""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import 发送闸门 as gate

ROOT = gate.ROOT
DAY = 3
state = gate.load_session(DAY)
drafts = {p.relative_to(ROOT).as_posix(): (p, h, b)
          for p, h, b in gate.prepared_drafts(gate.PREP_DIR / "第03天")}
assert len(drafts) == 63

branches = os.environ.get("MATH2_INDEPENDENT_REVIEW_BRANCHES", "").split()
assert branches, "No explicitly authorized reviewer branches"
results = []
accepted = []
seen = set()

def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)

for branch in branches:
    if not re.fullmatch(r"review/[A-Za-z0-9_.\-/]+", branch):
        raise SystemExit("Invalid review branch name " + branch)
    rev = "origin/" + branch
    merge_base = git("merge-base", "origin/main", rev).strip()
    changed = git("-c", "core.quotePath=false", "diff", "--name-only", merge_base, rev).splitlines()
    files = [path for path in changed
             if path.startswith("发送闸门/备课/第03天/")
             and re.search(r"\.审查-GPT-.*\.json$", path)]
    for review_rel in files:
        draft_rel = review_rel.split(".审查-", 1)[0]
        if draft_rel not in drafts:
            results.append({"branch":branch, "file":review_rel, "status":"not-current-prepared"})
            continue
        if review_rel in seen:
            results.append({"branch":branch,"file":review_rel,"status":"duplicate-path"})
            continue
        seen.add(review_rel)
        dst = ROOT / review_rel
        if dst.exists():
            results.append({"branch":branch,"file":review_rel,"status":"already-in-main"})
            continue
        p,h,b = drafts[draft_rel]
        try:
            raw = subprocess.check_output(["git","show",rev+":"+review_rel],cwd=ROOT)
            r = json.loads(raw)
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            expected = gate.rules_version(state.get("新要求"),h["类型"])
            assert r.get("草稿哈希") == digest, "body hash mismatch"
            assert r.get("规则版本") == expected, "current rule version mismatch"
            assert r.get("审查版本") == 2, "wrong review format"
            assert r.get("写稿端") == r.get("审查端") == "GPT", "wrong actor"
            assert isinstance(r.get("审查者"),str) and "独立会话" in r["审查者"], "not an independent reviewer"
            ctx = gate.build_ctx(state,package=True,actor="GPT")
            ctx["_body"] = b
            ctx["本稿回执版本"] = expected
            errors = gate.validate_review(r,digest,b,h,gate.sections(b),h["类型"],ctx)
            assert not errors, "original gate review rejected: "+json.dumps(errors[:8],ensure_ascii=False)
            visual = gate.delivery_digest(gate.delivery_record(gate.prepare_delivery(b,state,render=False)))
            assert r.get("图文指纹") == visual, "actual phone delivery fingerprint mismatch"
            old_reviews = []
            for fp in gate.review_files(p,expected,"GPT"):
                old = gate.load_json(fp,{})
                problems = gate.validate_review(old,digest,b,h,gate.sections(b),h["类型"],ctx)
                if not problems:
                    old_reviews.append(old)
            assert len(old_reviews) < 2, "already has two valid independent reviews"
            for other in old_reviews:
                assert other.get("审查会话") != r["审查会话"], "same reviewer session"
                assert other.get("写稿会话") == r.get("写稿会话"), "writer identity mismatch"
                assert other.get("审查者") != r.get("审查者"), "same reviewer name"
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(raw if raw.endswith(b"\n") else raw+b"\n")
            accepted.append(review_rel)
            print("TRUE_CHAT_REVIEW_ACCEPTED="+json.dumps({
               "branch":branch,"path":review_rel,"source_sha256":digest,
               "rules_version":expected,"writer":r["写稿会话"],
               "reviewer":r["审查会话"],"existing_valid":len(old_reviews),
               "original_gate_errors":0
            },ensure_ascii=False),flush=True)
            results.append({"branch":branch,"file":review_rel,"status":"accepted"})
        except Exception as e:
            results.append({"branch":branch,"file":review_rel,"status":"rejected","reason":str(e)[:600]})
            print("TRUE_CHAT_REVIEW_REJECTED="+json.dumps(results[-1],ensure_ascii=False),flush=True)

Path("/tmp/math2-independent-reviews-imported.json").write_text(
    json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
Path("/tmp/math2-independent-reviews-staged.txt").write_text(
    "\n".join(accepted)+"\n",encoding="utf8")
print("TRUE_CHAT_REVIEW_IMPORT_SUMMARY="+json.dumps({
  "branches":branches, "new_valid":len(accepted),
  "rejected":len([r for r in results if r["status"]=="rejected"]),
  "all":results
},ensure_ascii=False),flush=True)
