#!/usr/bin/env python3
"""Verify actual Day 3 prepared messages on original KaTeX/Playwright 320-430px phone renderer."""
import json
from pathlib import Path
import subprocess
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import 发送闸门 as gate

files = gate.prepared_drafts(gate.PREP_DIR / "第03天")
assert len(files) == 63
issues = gate.validate_day_materials(gate.preparation_plan(3), files)
assert not issues, issues
passed = 0
errors = []
with tempfile.TemporaryDirectory(prefix="math2-phone-day3-") as folder:
    for index, (path, header, body) in enumerate(files, 1):
        try:
            segments = []
            for j, (kind, content) in enumerate(gate.delivery_plan(body), 1):
                if kind == "图":
                    assert gate.delivery_asset(content).is_file(), "引用图片缺失：" + content
                    continue
                formulas = []
                def reserve(match):
                    display, expression, _ = gate.math_spans(match.group())[0]
                    formulas.append({"display": display, "tex": expression})
                    return "MATHSLOT" + str(len(formulas)-1) + "END"
                rendered_text = gate.MATH_RE.sub(reserve, content)
                segments.append({
                    "text": rendered_text,
                    "formulas": formulas,
                    "path": folder + "/d3-%02d-p%02d.png" % (index, j)
                })
            if segments:
                proc = subprocess.run(
                    ["node", str(gate.GATE / "手机呈现.cjs")],
                    input=json.dumps({"segments": segments}, ensure_ascii=False),
                    text=True, capture_output=True, cwd=gate.ROOT, timeout=95
                )
                if proc.returncode:
                    raise ValueError(proc.stderr.strip()[-700:])
            passed += 1
        except Exception as exc:
            errors.append({"index": index, "file": path.name, "cause": str(exc)[:700]})
        if index % 10 == 0 or index == len(files):
            print("MATH2_PHONE_PROGRESS=" + json.dumps(
                {"index": index, "passed": passed, "failed": len(errors)}, ensure_ascii=False
            ), flush=True)
print("MATH2_PHONE_63_REPORT=" + json.dumps({
    "items": len(files), "passed": passed, "problems": errors,
    "viewports": [320, 360, 390, 430]
}, ensure_ascii=False), flush=True)
if errors:
    raise SystemExit(2)
