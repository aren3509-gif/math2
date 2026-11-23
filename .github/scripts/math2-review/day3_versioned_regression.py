#!/usr/bin/env python3
"""第3天新旧备课字节隔离与正式取用回归。只读、无模拟学生作答。"""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import 发送闸门 as gate

folder=gate.PREP_DIR/"第03天"
actual=gate.prepared_drafts(folder)
assert len(actual)==63, "备课件数量或旧日表顺序改变"
picks={p.name:p for p,_,_ in actual}
for name in ("05-D03-concept-03-2-讲解.md","10-D03-concept-03-5-讲解.md"):
    old=folder/"修订"/name
    new=folder/"再版"/name
    assert old.is_file() and new.is_file(), "丢了已发原稿或现行再版"
    assert picks[name].resolve()==new.resolve(), "现行备课没选真实再版"
    assert old.read_bytes()!=new.read_bytes(), "两版应实改内容"
    assert subprocess.check_output(["git","show","HEAD:"+old.relative_to(ROOT).as_posix()],cwd=ROOT)==old.read_bytes(), "旧稿被改！"
state=gate.load_session(3)
releases=state.get("归档放行",[])+state.get("放行",[])
assert len(releases)==19, "历史放行数量变化需重核"
fail=[]
for record in releases:
    file=ROOT/record["文件"]
    actual_sha=hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else ""
    if actual_sha!=record["哈希"]:fail.append(record.get("序号"))
assert not fail,"历史课堂放行原文SHA失配："+str(fail)
for number,name in ((10,"05-D03-concept-03-2-讲解.md"),(19,"10-D03-concept-03-5-讲解.md")):
    entry=next(e for e in releases if e["序号"]==number)
    assert entry["文件"].endswith("/修订/"+name), "已发旧稿被错误改挂新版"
    assert picks[name].relative_to(ROOT).as_posix().endswith("/再版/"+name)
assert gate.validate_day_materials(gate.preparation_plan(3),actual)==[], "日表范围和全日固定成品结构失配"
raw=(folder/"再版"/"10-D03-concept-03-5-讲解.md").read_text(encoding="utf-8")
header,body=gate.parse_draft(raw)
assert header["类型"]=="讲解" and header["段"]=="5", "新版教材身份变了"
assert "第2天学过余子式和代数余子式" in body
assert "第2天学过转置" in body
assert body.rstrip().endswith("请把作答发给我。")
print("DAY3_VERSIONED_REGRESSION="+json.dumps({
    "all_pieces":63,"historical_release_hashes":len(releases),
    "old_bodies_unchanged":True,"new_current_05_10_selected":True,
    "student_answers_or_progress_added":False
},ensure_ascii=False))
