#!/usr/bin/env python3
"""Validate each independent maintenance-audit phase before accepting it; no fake approvals."""
import json
import re
import sys
from pathlib import Path
import 发送闸门 as g

phase, file = sys.argv[1:3]
raw = Path(file).read_text(encoding='utf-8').strip()
fence = chr(96)*3
if raw.startswith(fence):
    raw = re.sub("^"+fence+r"(?:json)?\s*", "", raw, count=1)
    raw = re.sub(r"\s*"+fence+"$", "", raw, count=1)
try:
    ans=json.loads(raw)
    if not isinstance(ans,dict):raise TypeError("not a dict")
except Exception as exc:
    print(json.dumps({'ok':False,'issues':['JSON对象无法解析：'+str(exc)]},ensure_ascii=False))
    sys.exit(2)

plan,digest=g.process_plan(False)
if phase.startswith('questions-'):
    number=int(phase.rsplit('-',1)[-1])
    questions=plan['逐项'][(number-1)*4:number*4]
    answers=ans.get('逐项',{})
    errors=[]
    if not isinstance(answers,dict):
        errors=['逐项必须是每个精确编号对应的JSON对象']
    else:
        expected={q['编号'] for q in questions}
        if set(answers)!=expected:
            errors.append('缺失或多余编号：缺'+repr(sorted(expected-set(answers)))+' 多'+repr(sorted(set(answers)-expected)))
        errors+=g.process_answer_problems(questions,answers)
    findings=ans.get('发现的问题',[])
    if findings and not isinstance(findings,list):
        errors.append('真实发现的问题必须是列表；不能为通过抹去真实问题')
    print(json.dumps({'ok':not errors,'issues':errors[:18],'findings':findings},ensure_ascii=False))
    sys.exit(2 if errors else 0)
if phase=='qualification':
    exam=ans.get('考核',{})
    examstub={'审查者':'SDK 独立审查会话A','写稿人':'本GPT负责作者',
              '考核池长度':len(g.frozen_pool()),'考核':exam}
    try:
        errors=[detail for _,detail in g.review_identity_problems(examstub,digest)]
    except Exception as exc:
        errors=['考核字段结构无效：'+repr(exc)]
    if set(exam) != {'K1','K2'} if isinstance(exam,dict) else True:
        errors.append('考核必须包含且仅包含K1、K2')
    print(json.dumps({'ok':not errors,'issues':errors[:16]},ensure_ascii=False))
    sys.exit(2 if errors else 0)
print(json.dumps({'ok':False,'issues':['未知审查阶段']} ,ensure_ascii=False))
sys.exit(2)
