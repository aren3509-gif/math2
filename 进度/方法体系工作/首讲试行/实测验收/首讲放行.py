"""12月4日教师首讲取件。验证签收的版本，只输出所选阶段的原字节。"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import struct
import sys


ROOT = Path(__file__).resolve().parent
REVIEW = "验收/首讲独立审查.json"
MANIFEST = "首讲/验收/材料指纹.json"
VISUAL = "首讲/验收/作者实看.json"
INDEX = "首讲/首讲索引.md"
SOURCE = "验收/来源核对.json"
MOBILE = "首讲/验收/手机实测.json"
SCREEN = "验收/手机截图390"
DEVICE = "验收/A06实图320"

# 新版材料须先经独立审查，再更新受审版本；不能从待取件的文件现算信任起点。
SIGNED = {
    REVIEW: "1c7a5e236db11609d6a6ca3d30b610bae2961ed2744f65dd0cf777c0b37983ea",
    MANIFEST: "355edd147dc421b05474eb0c0653f3053048184dd2e32bfe5a7a0c7f1c12ad57",
    VISUAL: "39ce31e120bdac713e6cbe9475b8e8466e832b37d754d49e39fbe78512b0ea16",
}
WRITER = ("计划复核乙（GPT Codex 独立撰稿会话）", "01a23af5-bdd4-7f90-a0f6-ca647d826c49")
PRIMARY = {"stable_id": "evidence_review", "thread": "01a23af4-eb91-7882-bed7-ae0058e770d5",
           "name": "证据复核甲（GPT Codex 实际独立子代理）"}
MATRIX_REVIEWER = {"stable_id": "运行复核-01a23b19-ef4a-7d60-9edf-fb84984a0c51",
                   "thread": "01a23b19-ef4a-7d60-9edf-fb84984a0c51",
                   "name": "运行复核丙（GPT Codex 独立子代理）"}
NUMBERS = {f"A{i:02}" for i in range(1, 11)}
DIMENSIONS = {"题目与来源","保护与暴露","个人适配","前置与条件","第一笔与理由","推导与证明",
              "独立复算","易错与修复","撤助与接手","独立净题与核答","课堂取用边界"}
STAGES = ("首讲", "独立净题", "教师核答")
LINK = re.compile(r"(?<!!)\[([^]\n]+)\]\(([^)\n]+)\)")
IMAGE = re.compile(r"!\[[^]\n]*\]\(([^)\n]+)\)")
PNG = b"\x89PNG\r\n\x1a\n"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inside(root, rel, directory):
    """按签收的规范仓库相对路径查找，不跟随重定向或目录别名。"""
    require(isinstance(rel, str) and "\\" not in rel and ":" not in rel, "引用不是规范相对路径")
    path = PurePosixPath(rel)
    require(not path.is_absolute() and ".." not in path.parts and path.as_posix() == rel
            and path.is_relative_to(directory), f"引用越出签收目录：{rel}")
    candidate = root.resolve() / Path(*path.parts)
    require(candidate.resolve() == candidate and candidate.is_file(), f"签收文件缺失或被重定向：{rel}")
    return candidate


def local(base, rel):
    return inside(base, rel, "首讲")


def bound(root, rel, expected, directory):
    require(isinstance(expected, str) and re.fullmatch(r"[0-9a-f]{64}", expected), f"缺版本指纹：{rel}")
    data = inside(root, rel, directory).read_bytes()
    require(hashlib.sha256(data).hexdigest() == expected, f"字节与签收版本不同：{rel}")
    return data


def signed_json(base, rel):
    return json.loads(bound(base, rel, SIGNED[rel], PurePosixPath(rel).parent.as_posix()))


def index_paths(text):
    """从给教师用的实际索引提取 A 号、P 号、净题和核答，不从回执自报反推。"""
    entries = {}
    used = set()
    for line in text.splitlines():
        if not line.startswith("|") or "](" not in line:
            continue
        links = LINK.findall(line)
        require(len(links) == 3, "首讲索引中同一行的三个入口不全")
        (label, lesson), (paper, net), (answer_label, answer) = links
        num = label.split(" ", 1)[0]
        require(num in NUMBERS and num not in entries and re.fullmatch(r"P[0-9]{2}", paper)
                and paper not in used, "索引中的A号或P号无效、重复")
        require(re.fullmatch(num + r"-[^/\\]+\.md", lesson) and answer_label == paper+" 核答"
                and net == f"独立净题/{paper}.md" and answer == f"教师核答/{paper}.md",
                f"{num} 的索引题号、正文或核答路径不一致")
        entries[num] = (paper, tuple("首讲/"+rel for rel in (lesson, net, answer)))
        used.add(paper)
    require(set(entries) == NUMBERS, "十份首讲的索引不完整")
    return entries


def checked_row(report, number, paper, paths):
    require(report.get("status") == "通过" and report.get("writer") == WRITER[0]
            and (report.get("stable_reviewer"), report.get("reviewer_thread")) ==
            (PRIMARY["stable_id"], PRIMARY["thread"]), "签收结论或独立身份无效")
    by_id = {r["id"]:r for r in report["files"]}
    require(len(report["files"]) == len(by_id) == 10 and set(by_id) == NUMBERS, "独审回执缺件或重号")
    row = by_id[number]
    person = MATRIX_REVIEWER if number == "A06" else PRIMARY
    require(row.get("reviewer") == person and person["thread"] != WRITER[1]
            and (number != "A06" or row.get("joint_source_and_math_reviewer") == PRIMARY),
            f"{number} 缺实际独立审查身份")
    require(row.get("status") == "通过" and row.get("findings") == []
            and set(row.get("checks", {})) == DIMENSIONS
            and all(c.get("status") == "通过" and str(c.get("证据") or "").strip()
                    for c in row["checks"].values()), f"{number} 独审未通过或存在未结问题")
    require(row.get("path") == paths[0] and row.get("net_question") == paper,
            f"{number} 的独审回执与首讲索引的P号或正文不一致")
    return row


def source_repository(base, repository=None):
    if repository is not None:
        return Path(repository).resolve()
    base = Path(base).resolve()
    # 正式发布沿祖先找仓库；仓外备课先用同一工作区的已检出主线。
    for candidate in (base, *base.parents, base.parent/"math2-main"):
        if (candidate/"系统原件/学习记录/系统状态.json").is_file() and (candidate/"作答照片").is_dir():
            return candidate
    raise ValueError("未找到原作答资料库，请用 --资料库 指定已有 math2 检出")


def verify_photos(base, report, repository):
    ref = report["source_evidence"]
    require(ref["path"] == SOURCE, "来源签收回执身份不符")
    source = json.loads(bound(base, SOURCE, ref["sha256"], "验收"))
    require(source["source_commit"] == report["source_commit"] and source["source_repo"] == report["source_repo"]
            and (source["stable_reviewer"], source["reviewer_thread"]) ==
            (PRIMARY["stable_id"], PRIMARY["thread"]), "历史原照的来源签收未与本次独审对应")
    photos = source["directly_viewed_student_photos"]
    require(len(photos) == len({p["path"] for p in photos}) == 4, "四张独审原照不全")
    for photo in photos:
        require(photo.get("method") and photo.get("visible"), "原照缺实看或内容核对依据")
        bound(repository, photo["path"], photo["sha256"], "作答照片")


def screenshot(base, folder, name, expected, pixel_width=None):
    raw = bound(base, f"{folder}/{name}", expected, folder)
    require(raw.startswith(PNG) and raw[12:16] == b"IHDR" and len(raw) >= 24, "截图原件不是PNG")
    width, height = struct.unpack(">II", raw[16:24])
    require(width > 0 and height > 0 and (pixel_width is None or width == pixel_width),
            f"截图像素与签收视口不符：{name}")


def validate_materials(base, row, number, paper, paths, frozen, rendered):
    data = {}
    images = set()
    for path in paths:
        require(path in frozen and path in rendered, f"取用路径没有成品或手机回执：{path}")
        raw = bound(base, path, frozen[path], "首讲")
        data[path] = raw
        body = raw.decode("utf-8")
        item = rendered[path]
        require(item.get("通过") is True and item.get("材料SHA256") == frozen[path]
                and item.get("公式数", 0) > 0 and item.get("情况") == "", f"手机回执未核当前文件：{path}")
        screenshot(base, SCREEN, path.removeprefix("首讲/").replace("/", "-")+".png",
                   item["390像素截图SHA256"], 780)
        if path == paths[0]:
            require(re.search(rf"{number} · v[0-9]+\.[0-9]+", body)
                    and set(re.findall(r"(?<![A-Za-z0-9])P[0-9]{2}(?![A-Za-z0-9])", body)) == {paper},
                    f"{number} 正文标示的版本或净题号不一致")
        else:
            expected = f"# {paper}" + (" 教师核答" if path == paths[2] else "")
            require(body.splitlines()[0] == expected, f"正文的题号或教师、学生身份错误：{path}")
        actual_images = {str(PurePosixPath(path).parent / rel) for rel in IMAGE.findall(body)}
        listed = {"首讲/"+im["路径"].replace("\\","/"):im["SHA256"] for im in item.get("配图", [])}
        require(len(listed) == len(item.get("配图", [])) and set(listed) == actual_images,
                f"{path} 的图引用与手机签收不一致")
        for rel in actual_images:
            require(rel in frozen and listed[rel] == frozen[rel], "图与已冻结的图片签收不符")
            bound(base, rel, frozen[rel], "首讲/图")
        images.update(actual_images)
    expected_assets = set(paths[1:]) | images
    require(row.get("sha256") == frozen[paths[0]] and set(row.get("assets", {})) == expected_assets
            and all(row["assets"][p] == frozen[p] for p in expected_assets),
            f"{number} 的净题、核答或附图与该题签收不一致")
    return data


def validate_matrix_images(base, report, row, paths, frozen):
    current = [r for r in report["revision_history"]
               if r.get("status") == "现行通过" and r.get("sha256") == row["sha256"]]
    require(len(current) == 1 and current[0].get("reviewer") == MATRIX_REVIEWER,
            "A06缺该版独立320像素签收")
    receipt = json.loads(bound(base, DEVICE+"/真实320记录.json", current[0]["independent_device_sha256"], DEVICE))
    rows = receipt["材料"]
    require([item["文件"] for item in rows] == [p.removeprefix("首讲/") for p in paths],
            "A06三张320图没有逐件对应本题")
    for i, (item, path) in enumerate(zip(rows, paths)):
        require(item["SHA256"] == frozen[path] and item["320实测"]["sourceVisible"] is False,
                "A06独审截图所核的不是当前稿")
        screenshot(base, DEVICE, f"{i}-320.png", item["截图SHA256"], 640)


def read_lesson(number, base=ROOT, repository=None):
    require(isinstance(number,str) and number in NUMBERS, "请用已审的首讲编号 A01 至 A10")
    base = Path(base).resolve()
    report = signed_json(base, REVIEW)
    manifest = signed_json(base, MANIFEST)
    frozen = {"首讲/"+key:value for key,value in manifest["活动文件"].items()}
    paper, paths = index_paths(bound(base, INDEX, frozen[INDEX], "首讲").decode("utf-8"))[number]
    row = checked_row(report, number, paper, paths)
    verify_photos(base, report, source_repository(base, repository))
    mobile_ref = report["verification"]["mobile"]
    require(mobile_ref["path"] == MOBILE, "独立审查未引用该手机回执")
    mobile = json.loads(bound(base, MOBILE, mobile_ref["sha256"], "首讲/验收"))
    widths = [320, 360, 390, 430]
    require(mobile_ref["widths"] == mobile["视口像素"] == widths and mobile_ref["files"]
            == mobile["文件数"] == mobile["通过数"] == len(mobile["各件"]) == 30, "手机视口或通过数不全")
    rendered = {"首讲/"+r["文件"]:r for r in mobile["各件"]}
    require(len(rendered) == 30, "手机回执出现重复身份")
    visual = signed_json(base, VISUAL)
    require(visual["工作凭据SHA256"]["材料指纹.json"] == SIGNED[MANIFEST]
            and visual["工作凭据SHA256"]["手机实测.json"] == mobile_ref["sha256"],
            "教师实看的文件不是本版材料及手机回执")
    for name, expected in visual["视图截图SHA256"].items():
        screenshot(base, SCREEN, name, expected)
    data = validate_materials(base, row, number, paper, paths, frozen, rendered)
    if number == "A06":
        validate_matrix_images(base, report, row, paths, frozen)
    return row, dict(zip(STAGES, (data[p] for p in paths)))


def checked_lesson(number, base=ROOT, repository=None):
    return read_lesson(number, base, repository)[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("编号")
    parser.add_argument("--资料库",type=Path,help="原作答照片所在的 math2 检出")
    stages=parser.add_mutually_exclusive_group()
    for flag, stage in (("--教师备课","首讲"),("--独立净题","独立净题"),("--教师核答","教师核答")):
        stages.add_argument(flag, dest="stage", action="store_const", const=stage)
    args=parser.parse_args()
    try:
        row, versions=read_lesson(args.编号,repository=args.资料库)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"退回：{exc}\n")
    if args.stage is None:
        print(row["path"],row["sha256"])
    elif args.stage == "首讲":
        print(row["path"],row["sha256"],flush=True)
        sys.stdout.buffer.write(versions[args.stage])
    else:
        sys.stdout.buffer.write(versions[args.stage])
