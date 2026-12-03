"""v1.0，完全隔离的卷后核分—排课回归。只借用官方题号分值和原卷字节指纹。"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from 教学判断 import read, verify_exam, exam_next


def test_exam(root):
    base=Path("进度/方法体系工作/首讲试行")
    catalog=read(root/"系统原件/资料/数据/原题与小问总表.json")["parents"]
    manifest=read(root/"原件清单.json")["files"]
    receipts=[]
    with TemporaryDirectory(prefix="math2-sim-exam-") as tmp:
        fake=Path(tmp)
        def put(p,data):
            path=fake/p;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(json.dumps(data,ensure_ascii=False).encode())
        def clone(p):
            (fake/p).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(root/p,fake/p)
        for name in ("17天执行台.py","17天应试日表.json"):
            clone(base/name)
        metadata=[{k:p[k] for k in ("year","questionNumber","score")} for p in catalog]
        put("系统原件/资料/数据/原题与小问总表.json",{"parents":metadata})
        submit="作答照片/SIM-非学生原答.txt"
        put(submit,{"性质":"隔离测试样本，所有分数仅用于检验读回"})
        for year,day in [(2021,"2026-12-09"),(2022,"2026-12-12"),(2026,"2026-12-15")]:
            source=f"资料/真题原卷/{year}年考研数学（二）真题.pdf"
            clone(Path("系统原件")/source)
            put("原件清单.json",{"files":{source:manifest[source]}})
            marks=[{"题号":p["questionNumber"],"满分":p["score"],"得分":p["score"]} for p in metadata if p["year"]==year]
            marks[0]["得分"]-=5;marks[1]["得分"]-=5
            report={"年份":year,"日期":day,"独立无辅助":True,"提前暴露":False,"真实提交":True,"评分依据":"隔离标尺逐题核实",
                    "开考":day+"T08:30:00+08:00","交卷":day+"T11:30:00+08:00","卷源":source,
                    "作答原件":[{"路径":submit,"sha256":hashlib.sha256((fake/submit).read_bytes()).hexdigest()}],"逐题评分":marks}
            part={"日期":day,"片段号":"SIM-卷","容量槽":"连续独立整卷","有效分钟":180,"占窗分钟":180,
                  "记录位置":submit,"计时依据":"隔离固定时钟","整卷年份":year,"整卷证据号":"SIM-exam"}
            put("系统原件/学习记录/每日实际用时.json",{"天":{"3":{"应试片段":[part]}}})
            def check(exam):
                put("系统原件/学习记录/系统状态.json",{"formalEvidence":[{"id":"SIM-exam","应试整卷":exam}]})
                return verify_exam(fake,year,day)
            score=check(report)
            assert score==140
            choices=[{"任务":"条件补救","失分项":"条件","分钟":12,"先修就绪":True,"已独立保持":False},
                     {"任务":"位置补救","失分项":"位置","分钟":8,"先修就绪":True,"已独立保持":False}]
            results=[exam_next(score,loss,choices,12)["任务"] for loss in [{"条件":8,"位置":2},{"条件":2,"位置":8}]]
            assert results==[["条件补救"],["位置补救"]]
            rejected=[]
            for key,value in [("提前暴露",True),("独立无辅助",False),("作答原件",[]),("年份",year-1),
                              ("交卷",day+"T11:29:00+08:00"),("卷源","非本年卷"),("逐题评分",marks[:-1])]:
                assert check(dict(report,**{key:value})) is None
                rejected.append(key)
            wrong=deepcopy(report)
            first,last=wrong["逐题评分"][0],wrong["逐题评分"][-1]
            first["满分"],last["满分"]=last["满分"],first["满分"]
            first["得分"]=last["得分"]=0
            assert check(wrong) is None
            receipts.append({"年份":year,"模拟核分":score,"正例不同失分取材":results,"拦截":rejected+["错置逐题满分"]})
    return receipts


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--repo",type=Path,required=True)
    print(json.dumps(test_exam(p.parse_args().repo.resolve()),ensure_ascii=False))
