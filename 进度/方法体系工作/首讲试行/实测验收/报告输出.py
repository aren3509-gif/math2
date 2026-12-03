"""测试回执只写新文件。源资料、课堂流水、作答、权限和仓库程序不接收测试输出。"""
import json
from pathlib import Path

TEACHER = Path("进度/方法体系工作/首讲试行/实测验收")
RECEIPT_DIRS = (TEACHER / "验收", TEACHER / "恢复", TEACHER / "首讲/验收")


def safe_output(path, repo=None, directory=False):
    path = Path(path).expanduser()
    target = path.resolve()
    roots = {Path(repo).resolve()} if repo else set()
    for candidate in (*target.parents, *Path(__file__).resolve().parents):
        if (candidate / "发送闸门.py").is_file() and (candidate / "系统原件").is_dir():
            roots.add(candidate)
    if any(p.is_symlink() or (getattr(p, "is_junction", lambda:False)()) for p in (path.absolute(), *path.absolute().parents)):
        raise ValueError("验收输出不能穿过链接或目录联接。")
    if ".git" in target.parts:
        raise ValueError("验收输出不能写入版本记录。")
    for root in roots:
        if target.is_relative_to(root) and not any(target.is_relative_to(root / p) and target != root / p for p in RECEIPT_DIRS):
            raise ValueError("该路径属于正式仓库。另取仓外新文件或教师实测验收目录中的新结果。")
    if directory:
        if target.exists() and (not target.is_dir() or any(target.iterdir())):
            raise ValueError("截图须使用新目录或空目录。")
    elif target.suffix.lower() != ".json" or target.exists():
        raise ValueError("验收回执须使用尚未存在的 JSON 文件，留存已有内容。")
    return target


def write_report(path, result, repo=None):
    target = safe_output(path, repo)
    data = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as sink:
        sink.write(data)
    return target
