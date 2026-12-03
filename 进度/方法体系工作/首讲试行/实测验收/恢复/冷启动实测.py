"""从同构只读快照启动全新解释器，重放2026-12-04教师课前状态及真实历史流水。"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from 恢复交接 import find_root, STATE, EVENTS
from 报告输出 import safe_output, write_report

JOURNAL = Path("发送闸门/会话/第03天.json")
POINTER = Path("发送闸门/会话/当前.json")
BLOBS = {STATE: "9a662dabd9f6a3ab0931c8b0602534ec1e352a85",
         JOURNAL: "bee9c81055d049dcdd4cacdf8d1bfdf95b6278b8",
         EVENTS: "39c22f15ff8ee4b5d5d5f20a8f26dd1921add1a9"}
READERS = ["开课简报.py", "发送闸门.py"]
POISON = "仅属隔离试验的密封答案标记不应出现"


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def blob_id(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def frozen(root, path, oid):
    real = root / path
    if real.is_file():
        data = real.read_bytes()
        if blob_id(data) == oid:
            return data
    data = subprocess.check_output(["git", "-C", str(root), "cat-file", "blob", oid])
    if blob_id(data) != oid:
        raise ValueError(f"找不到已封存的演练基准：{path}")
    return data


def original_draft(root, release):
    rel = Path(release["文件"])
    data = frozen(root, rel, subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "8cb142437879ca151a418630d441e122cac1a84d:" + rel.as_posix()],
        text=True).strip())
    return rel, data


def build_snapshot(root, target, state, lesson, events, cutoff, last_id):
    target.mkdir()
    for reader in READERS:
        shutil.copyfile(root / reader, target / reader)
    output = deepcopy(state)
    if cutoff is None:
        classroom = deepcopy(lesson)
        cutoff = len(classroom["放行"])
    else:
        # 第n+1次放行前态完整保留第n次后的教学位置、阶段及开课记录。
        next_release = lesson["放行"][cutoff]
        assert next_release["序号"] == cutoff + 1
        classroom = deepcopy(next_release["前态"])
        classroom["放行"] = deepcopy(lesson["放行"][:cutoff])
        classroom["归档放行"] = []
        eid = classroom["位置"]["事件"]
        # 仅构建当时已经存在的正式证据前缀，F040属于本轮开场以前。
        index = next(i for i, row in enumerate(state["formalEvidence"]) if row["id"] == last_id)
        output["formalEvidence"] = deepcopy(state["formalEvidence"][:index + 1])
        if last_id != "F040":
            last = output["formalEvidence"][-1]
            assert last["sourceGateRelease"] <= cutoff
        output["currentTask"] = {"contentDay": "3", "naturalDay": 3, "currentEventId": eid,
                                 "lastEvidence": last_id}
    dump(target / STATE, output)
    dump(target / EVENTS, events)
    dump(target / JOURNAL, classroom)
    dump(target / POINTER, {"天": 3})
    eid = classroom["位置"]["事件"]
    seg = classroom["位置"]["段"]
    active = next(r for r in reversed(classroom["放行"]) if r.get("事件") == eid and str(r.get("段")) == str(seg))
    path, data = original_draft(root, active)
    (target / path.parent).mkdir(parents=True, exist_ok=True)
    (target / path).write_bytes(data)
    return output, classroom


def start(target, expect_error=False):
    assets = [STATE, EVENTS, POINTER, JOURNAL]
    prior = {p: hashlib.sha256((target / p).read_bytes()).hexdigest() for p in assets if (target / p).exists()}
    env = {k:v for k,v in os.environ.items() if k in ("SystemRoot","WINDIR","PATH","Path","PATHEXT","TEMP","TMP","LANG","LC_ALL")}
    env["PYTHONIOENCODING"] = "utf-8"
    # stdin 关闭、-I 隔离环境和用户模块；子进程只收到检出路径。
    proc = subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-B", str(HERE / "恢复交接.py"), "--repo", str(target)],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=target, env=env)
    out, err = proc.communicate(timeout=50)
    assert all(hashlib.sha256((target / p).read_bytes()).hexdigest() == digest for p,digest in prior.items())
    if expect_error:
        assert proc.returncode != 0 and "现行课堂与正式课次不同" in err.decode("utf8"),err
        return proc.pid
    if proc.returncode:
        raise ValueError(err.decode("utf8","replace"))
    assert POISON not in out.decode("utf8")
    return proc.pid, json.loads(out)


def exercise(root):
    names = ("正常新会话", "历史上下文截断", "知识点切换", "原题中断后恢复", "受助待订正")
    cases = ((None,"F044",5,"待提交","构造伴随并求逆","等待本人明确开课。","接手A"),
             (None,"F044",5,"待提交","构造伴随并求逆","等待本人明确开课。","接手A"),
             (6,"F041",1,"段完","双侧验逆与同侧乘法","下一教学段为本事件第2段。","第2段"),
             (4,"F040",1,"待提交","复验2020年第14题的一段","当前第1段，等待作答提交。","等待作答提交"),
             (16,"F043",4,"待重做","增广求逆并乘回","当前第4段，等待重新作答。","等待重新作答"))
    inputs = {p:json.loads(frozen(root,p,oid)) for p,oid in BLOBS.items()}
    state,lesson,events = inputs[STATE], inputs[JOURNAL], inputs[EVENTS]
    raw_by_id = {r["id"]:r for r in state["formalEvidence"]}
    status, pids = [], []
    with tempfile.TemporaryDirectory(prefix="math2-cold-start-") as tmp:
        temp = Path(tmp)
        for name,(cut,expected_id,seg,phase,title,action,pending) in zip(names,cases):
            target=temp/name
            simulated, archive = build_snapshot(root,target,state,lesson,events,cut,expected_id)
            if cut is None:
                external = target / simulated["currentTask"]["sourceTranscript"]
                external.parent.mkdir(parents=True,exist_ok=True)
                if name == names[0]:
                    external.write_text("隔离演练中的旧聊天预览；课次以权威记录为准。",encoding="utf8")
                else:
                    external.write_bytes(b'{"old_chat":')
                    assert not (target/"交接状态.md").exists()
            pid, got=start(target)
            pids.append(pid)
            expected_event="D03-retest-01" if cut==4 else "D03-concept-03"
            answer=got["最后真实作答"]
            assert (got["课次"],got["事件"],got["第几段"],got["阶段"])==(3,expected_event,seg,phase),got
            assert got["题目或段名"]==title and got["唯一下一动作"]==action,got
            assert answer["编号"]==expected_id and answer["所属事件"]==raw_by_id[expected_id]["event"]
            assert answer["已存答卷结果"]==raw_by_id[expected_id]["result"] and answer["已存帮助"]==raw_by_id[expected_id]["support"]
            assert got["同事件帮助史"][-1] == {"编号":expected_id,"帮助":raw_by_id[expected_id]["support"]}
            assert pending in "".join(got["未完成事项"]) and not got["保护"] and got["本次新增掌握认证"] == 0
            if cut==4:
                assert got["原题范围"]==["M2-2020-Q14-WHOLE"]
            if cut==6:
                assert answer["所属事件"] != got["事件"]
            if cut==16:
                assert "提示" in answer["已存帮助"] and got["阶段"]=="待重做"
            status.append({"场景":name, "子进程":pid,"独立检查":True,"来源流水前缀":len(archive["放行"]),
                           "快照类型":"12月4日课前正式状态，只替换临时聊天预览" if cut is None else f"第{cut+1}条已存前态与前{cut}条放行；按已存在F号截取原答前缀",
                           "恢复":got})
        assert status[0]["恢复"]==status[1]["恢复"]
        target=temp/"保护门"
        modified, archive=build_snapshot(root,target,state,lesson,events,None,"F044")
        modified["currentTask"]={"contentDay":"25","naturalDay":25,"currentEventId":"D25-paper-01",
                                  "lastEvidence":"F044","currentTopic":POISON,"nextAction":POISON,"unfinishedContent":POISON}
        dump(target/STATE,modified)
        dump(target/POINTER,{"天":25})
        fake={"天":25,"已开课":True,"位置":{"事件":"D25-paper-01","段":1},"阶段":"待提交","放行":[
              {"序号":1,"类型":"净题","事件":"D25-paper-01","段":"1","文件":"不存在的教师答案/"+POISON}]}
        dump(target/"发送闸门/会话/第25天.json",fake)
        protected_pid, protected_result=start(target)
        assert protected_result["保护"] and protected_result["题目或段名"]=="保护范围"
        assert protected_result["同事件帮助史"]==[] and protected_result["原题范围"]==[]
        assert "已存答卷结果" not in protected_result["最后真实作答"]
        # 检查真实课次冲突时停止读回，不能由读者自行猜授课进度。
        dump(target/POINTER,{"天":3})
        mismatch_pid=start(target,expect_error=True)
        assert len(set([*pids,protected_pid,mismatch_pid]))==7
    return {"版本":"2026-12-04","五场通过":len(status),"原始数据Git对象":{str(p.as_posix()):v for p,v in BLOBS.items()},
            "旧题稿取自基线":"8cb142437879ca151a418630d441e122cac1a84d",
            "正式读取程序SHA256":{p: hashlib.sha256((root/p).read_bytes()).hexdigest() for p in READERS},
            "演练":status,"附加保护哨兵":{"通过":True,"子进程":protected_pid,"交接":protected_result},
            "冲突拒绝":{"通过":True,"子进程":mismatch_pid},"正式课堂写入":0,
            "范围":"五个独立解释器从临时同构数据恢复。两个附加解释器验证保护答案不会进入交接、冲突会阻止接续。证据号来自仓库存量，演练没有新增真实答卷、放行或掌握判断。"}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo")
    parser.add_argument("--receipt",type=Path,help="可选，写入本次演练结果。")
    args=parser.parse_args()
    root=find_root(args.repo)
    destination=safe_output(args.receipt,root) if args.receipt else None
    result=exercise(root)
    if args.receipt:
        write_report(destination,result,root)
    print(json.dumps({"五场通过":result["五场通过"],"保护哨兵":True,"冲突拒绝":True,"正式课堂写入":0},ensure_ascii=False))
