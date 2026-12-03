"""独立重放12月4日首讲取用的正常路径与隔离反例；结果仅写标准输出。"""
import argparse
from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import 首讲放行 as gate


def encode(value):
    return (json.dumps(value,ensure_ascii=False,indent=2)+"\n").encode("utf-8")


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def reject(results, label, fn, reason):
    try:
        fn()
    except (ValueError, OSError) as exc:
        check(reason in str(exc),f"{label} 因意外原因被拦：{exc}")
        results.append(label)
        return
    raise AssertionError(f"本应退回却可取用：{label}")


def cli(script, number, source, *args):
    return subprocess.run([sys.executable, "-B", str(script), number, "--资料库", str(source), *args],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)


def protected_fingerprint(repo, package, photos):
    files = [repo / row["path"] for row in photos]
    files += [repo / name for name in ("授课权.json","发送闸门/会话/第03天.json",
                                       "系统原件/学习记录/系统状态.json","系统原件/学习记录/每日实际用时.json")]
    files += [file for directory in ("首讲",gate.SCREEN,gate.DEVICE) for file in (package/directory).rglob("*")
              if file.is_file()]
    files += [package/gate.SOURCE, package/gate.REVIEW]
    return {str(path): gate.digest(path) for path in files}


def sample(repo):
    package = gate.ROOT
    report = gate.signed_json(package, gate.REVIEW)
    photos = json.loads((package/gate.SOURCE).read_bytes())["directly_viewed_student_photos"]
    before = protected_fingerprint(repo, package, photos)
    table = gate.index_paths((package/gate.INDEX).read_text(encoding="utf-8"))
    frozen = {"首讲/"+name:h for name,h in gate.signed_json(package,gate.MANIFEST)["活动文件"].items()}
    mobile = json.loads((package/gate.MOBILE).read_bytes())
    rendered = {"首讲/"+item["文件"]:item for item in mobile["各件"]}
    positive, negative = [], []
    for number, (paper, paths) in table.items():
        row, stages = gate.read_lesson(number, package, repo)
        check((row["id"],row["net_question"]) == (number,paper),f"{number}取错任务")
        for stage, rel in zip(gate.STAGES,paths):
            check(stages[stage] == (package/rel).read_bytes(),f"{number}的{stage}与文件不同")
        result = cli(package/"首讲放行.py",number,repo,"--独立净题")
        check(result.returncode == 0 and result.stdout == stages["独立净题"],number+"净题输出含其他内容")
        positive.append(f"{number}→{paper}的三件原稿及净题命令行")
    _, first = gate.read_lesson("A01",package,repo)
    for flag, stage in (("--教师备课","首讲"),("--教师核答","教师核答")):
        result=cli(package/"首讲放行.py","A01",repo,flag)
        check(result.returncode == 0 and (result.stdout.endswith(first[stage]) if stage=="首讲"
                                          else result.stdout==first[stage]),flag+"未输出已核原字节")
        positive.append(flag+"独立取件")
    mixed=cli(package/"首讲放行.py","A01",repo,"--独立净题","--教师核答")
    check(mixed.returncode and not mixed.stdout,"混选教师核答竟输出学生净题或教师答案")
    negative.append("净题与核答不能在一次调用中混出")

    temp_base=Path(tempfile.gettempdir()).resolve()
    check(not any(temp_base.is_relative_to(root.resolve()) for root in (package,repo)),"临时目录位于正式资料内")
    with tempfile.TemporaryDirectory(prefix="math2-a-",dir=temp_base) as folder:
        scratch=Path(folder).resolve()
        test=scratch/"package"
        source=scratch/"source"
        for sub in ["首讲",gate.SCREEN,gate.DEVICE]:
            shutil.copytree(package/sub,test/sub)
        for rel in [gate.REVIEW,gate.SOURCE]:
            target=test/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(package/rel,target)
        for photo in photos:
            target=source/photo["path"]
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(repo/photo["path"],target)

        @contextmanager
        def changed(path, raw):
            check(path.resolve().is_relative_to(scratch), "测试准备误指向正式原件")
            old=path.read_bytes()
            try:
                if raw is None:
                    path.unlink()
                else:
                    path.write_bytes(raw)
                yield
            finally:
                path.write_bytes(old)

        checked=lambda number: gate.checked_lesson(number,test,source)
        check(checked("A06")["id"]=="A06","隔离副本一开始就无法取用，不能归因反例")
        positive.append("隔离副本原封可取")
        by_number={row["id"]:row for row in report["files"]}
        a01,a02,a06,a09=[by_number[j] for j in ("A01","A02","A06","A09")]

        def semantic(label, number, row, expected):
            paper, paths=table[number]
            reject(negative,label,lambda:gate.validate_materials(test,row,number,paper,paths,frozen,rendered),expected)

        # 这些外题自身皆有正确哈希与手机签收；检验实际A↔P配对，不能只靠字节变化告警。
        semantic("A01错挂A02整对已审净题及核答","A01",dict(a01,assets=a02["assets"]),"与该题签收不一致")
        for kind in ("独立净题","教师核答"):
            original_assets={p:h for p,h in a01["assets"].items() if "/"+kind+"/" not in p}
            original_assets.update({p:h for p,h in a02["assets"].items() if "/"+kind+"/" in p})
            semantic("只错挂别题"+kind,"A01",dict(a01,assets=original_assets),"与该题签收不一致")
        semantic("漏签A09实际区域图","A09",dict(a09,assets={p:h for p,h in a09["assets"].items()
                                                  if "/图/" not in p}),"与该题签收不一致")
        extra=dict(a01["assets"])
        extra.update({p:h for p,h in a09["assets"].items() if "/图/" in p})
        semantic("A01混入无关已审图","A01",dict(a01,assets=extra),"与该题签收不一致")

        def ref(label,num,transform,reason):
            altered=deepcopy(report)
            entry=next(r for r in altered["files"] if r["id"]==num)
            transform(altered,entry)
            paper,paths=table[num]
            reject(negative,label,lambda:gate.checked_row(altered,num,paper,paths),reason)

        ref("回执P号自改为别题","A01",lambda d,r:r.update(net_question="P84"),"P号或正文不一致")
        ref("A06审查人换成此前退回的主审","A06",lambda d,r:r.update(reviewer=gate.PRIMARY),"独立审查身份")
        ref("删除A06联合来源数学签收","A06",lambda d,r:r.pop("joint_source_and_math_reviewer"),"独立审查身份")
        ref("沿用审查人姓名却置换为撰稿会话","A01",lambda d,r:r["reviewer"].update(thread=gate.WRITER[1]),"独立审查身份")
        ref("以任意非空文字代替审查人","A01",lambda d,r:r.update(reviewer="已审"),"独立审查身份")
        ref("只换审查人稳定号","A01",lambda d,r:r["reviewer"].update(stable_id="另一人"),"独立审查身份")
        ref("篡改总签收人为撰稿人","A01",lambda d,r:d.update(stable_reviewer=gate.WRITER[0]),"独立身份无效")
        ref("同一份审查重复编号","A01",lambda d,r:d["files"].append(r.copy()),"缺件或重号")
        ref("审查仍有待改问题","A01",lambda d,r:r.update(findings=["未改"]), "存在未结问题")
        ref("正稿缺少独立保护结论","A01",lambda d,r:r["checks"].pop("保护与暴露"),"独审未通过")
        ref("正稿数学判为返修","A01",lambda d,r:r["checks"]["独立复算"].update(status="退回"),"独审未通过")
        forged=deepcopy(report)
        forged["files"][0].update(assets=a02["assets"],net_question=a02["net_question"])
        with changed(test/gate.REVIEW,encode(forged)):
            reject(negative,"完整程序拒伪造对应题号及签收",lambda:checked("A01"),"字节与签收版本不同")
        with changed(test/gate.REVIEW,None):
            reject(negative,"独审原件缺失",lambda:checked("A01"),"签收文件缺失")
        manifest_obj=json.loads((test/gate.MANIFEST).read_bytes())
        manifest_obj["活动文件"]["独立净题/P31.md"]=a02["assets"][table["A02"][1][1]]
        with changed(test/gate.MANIFEST,encode(manifest_obj)):
            reject(negative,"重算自报材料指纹仍不放行",lambda:checked("A01"),"字节与签收版本不同")
        with changed(test/gate.INDEX,(test/gate.INDEX).read_bytes().replace(b"P31",b"P84")):
            reject(negative,"索引篡改不能指定别题",lambda:checked("A01"),"字节与签收版本不同")
        altered_mobile=deepcopy(mobile)
        altered_mobile["各件"][0]["材料SHA256"]=a02["sha256"]
        with changed(test/gate.MOBILE,encode(altered_mobile)):
            reject(negative,"篡改手机签收与挂靠材料",lambda:checked("A01"),"字节与签收版本不同")
        with changed(test/gate.SOURCE,encode({"无": "真实原照签收"})):
            reject(negative,"替换历史照片来源回执",lambda:checked("A01"),"字节与签收版本不同")
        lesson,net,answer=table["A01"][1]
        with changed(test/net,(test/answer).read_bytes()):
            reject(negative,"用教师答案覆盖学生净题",lambda:checked("A01"),"字节与签收版本不同")
        with changed(test/answer,None):
            reject(negative,"教师核答缺失",lambda:checked("A01"),"签收文件缺失")
        with changed(test/lesson,(test/lesson).read_bytes()+b"\n"):
            reject(negative,"教师首讲已改一字节",lambda:checked("A01"),"字节与签收版本不同")
        with changed(source/photos[0]["path"],(source/photos[1]["path"]).read_bytes()):
            reject(negative,"用其他学生原照冒充签收图",lambda:checked("A01"),"字节与签收版本不同")
        svg=next(p for p in a09["assets"] if p.endswith(".svg"))
        with changed(test/svg,None):
            reject(negative,"A09真实区域图缺失",lambda:checked("A09"),"签收文件缺失")
        rel=table["A01"][1][1].removeprefix("首讲/").replace("/","-")+".png"
        with changed(test/gate.SCREEN/rel,(test/gate.DEVICE/"1-320.png").read_bytes()):
            reject(negative,"学生净题390像素截图被320像素图替换",lambda:checked("A01"),"字节与签收版本不同")
        with changed(test/gate.SCREEN/"A09图定位.png",None):
            reject(negative,"教师图实看截图缺失",lambda:checked("A09"),"签收文件缺失")
        with changed(test/gate.DEVICE/"0-320.png",(test/gate.DEVICE/"2-320.png").read_bytes()):
            reject(negative,"A06独审320图次序对换",lambda:checked("A06"),"字节与签收版本不同")
        with changed(test/gate.DEVICE/"真实320记录.json",b"{}"):
            reject(negative,"虚构A06独立窄屏签收",lambda:checked("A06"),"字节与签收版本不同")
        listed=deepcopy(rendered)
        listed[a09["path"]]["配图"]=[]
        paper,paths=table["A09"]
        reject(negative,"手机回执漏列实际图片",lambda:gate.validate_materials(
            test,a09,"A09",paper,paths,frozen,listed),"图引用与手机签收不一致")
        reject(negative,"越界题号",lambda:checked("../A01"),"请用已审")
        for path in ("首讲/../验收/首讲独立审查.json","首讲/./独立净题/P31.md","D:/原件/首讲.md",
                     "/根/首讲/教师答案.md",r"首讲\独立净题\P31.md"):
            reject(negative,"拒绝非规范路径 "+path,lambda p=path:gate.local(test,p),"引用")
        check(checked("A01")["sha256"]==a01["sha256"],"恢复原件后仍然受阻")
        positive.append("所有隔离反例恢复后再取原件")
    check(protected_fingerprint(repo,package,photos)==before,"被查验的正式资料发生改动")
    return {"正例":positive,"反例":negative,"正例数":len(positive),"反例数":len(negative),
            "源作答、课堂状态及正式首讲指纹前后相同":True,
            "本批签收SHA256":gate.SIGNED[gate.REVIEW],"脚本SHA256":gate.digest(Path(__file__))}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--资料库","--repo",type=Path)
    args=parser.parse_args()
    print(json.dumps(sample(gate.source_repository(gate.ROOT,args.资料库)),ensure_ascii=False,indent=2))
