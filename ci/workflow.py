"""预览阶段顺序与单次运行记录。"""
import json
import hashlib
import sys
from contextlib import contextmanager
from datetime import datetime, timezone


def steps(adapter, video, *, legacy=False):
    stages = ["catalog"]
    if legacy and adapter == "hexo":
        stages.append("site")
    stages.append("article")
    if video:
        stages.append("video")
        if legacy:
            stages.append("package")
    return [*stages, "verify"]


def save(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def checksum(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


@contextmanager
def exclusive(out):
    with (out / ".run.lock").open("a") as handle:
        if sys.platform == "win32":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


class Paused(Exception):
    pass


class Run:
    def __init__(self, out, report, signature, action=None, pause_after=None):
        self.out = out
        self.path = out / "run.json"
        self.pause_after = pause_after
        self.state = {key: report[key] for key in (
            "instance", "collection", "series", "document", "variant", "revision",
            "script_review", "stages")}
        if action:
            old = json.loads(self.path.read_text())
            allowed = {"resume": ("paused",), "retry": ("failed", "running")}
            if old["status"] not in allowed[action]:
                raise ValueError("运行状态不允许此操作")
            if old.get("signature") != signature or old["run_id"] != out.name:
                raise ValueError("输入或运行目录已变化，请新建预览")
            completed = old["completed"]
            if completed != report["stages"][:len(completed)] or "verify" in completed:
                raise ValueError("阶段记录不一致")
            self.state = old
        else:
            self.state.update(run_id=out.name, signature=signature, completed=[],
                              checkpoints={}, attempts=[], current=None)
        if pause_after and pause_after not in report["stages"][len(self.state["completed"]):-1]:
            raise ValueError("暂停点必须是尚未完成的制作阶段")
        self.action = action

    def flush(self):
        self.state["updated_at"] = datetime.now(timezone.utc).isoformat()
        save(self.path, self.state)

    def __enter__(self):
        self.state["attempts"].append(dict(action=self.action or "start",
            previous_status=self.state.get("status"), stage=self.state["current"],
            error=self.state.pop("error_type", None)))
        self.state.update(status="running", current=None)
        self.flush()
        return self

    def restore(self, name):
        if name not in self.state["completed"]:
            return None
        checkpoint = self.state["checkpoints"][name]
        if not checkpoint["files"]:
            raise ValueError("检查点缺少产物")
        for rel, expected in checkpoint["files"].items():
            path = (self.out / rel).resolve()
            if not path.is_relative_to(self.out) or checksum(path) != expected:
                raise ValueError(f"阶段产物已变化 {rel}")
        return checkpoint["data"]

    def start(self, name, *outputs):
        if self.state["stages"][len(self.state["completed"])] != name:
            raise ValueError(f"预览阶段顺序错误 {name}")
        self.state["current"] = name
        self.flush()
        if self.action:
            # 原失败产物保留供排查，新的执行不会追加旧日志。
            archive = self.out / "attempts" / str(len(self.state["attempts"]))
            for rel in outputs:
                path = self.out / rel
                if path.exists() or path.is_symlink():
                    archive.mkdir(parents=True, exist_ok=True)
                    path.rename(archive / rel)

    def finish(self, files, **data):
        name = self.state["current"]
        checks = {str(p.relative_to(self.out)): checksum(p) for p in files if p.is_file()}
        if not checks:
            raise ValueError(f"阶段缺少产物 {name}")
        self.state["checkpoints"][name] = dict(files=checks, data=data)
        self.state["completed"].append(name)
        self.state["current"] = None
        self.flush()
        if self.pause_after == name:
            raise Paused()

    def __exit__(self, kind, error, trace):
        if kind is Paused:
            self.state.update(status="paused")
        elif kind:
            self.state.update(status="failed", error_type=kind.__name__)
        elif self.state["current"] == "verify" and (self.out / "manifest.json").is_file():
            self.state["completed"].append("verify")
            self.state.update(status="local_preview", current=None)
        else:
            self.state.update(status="failed", error_type="IncompleteRun")
        self.flush()
        if not kind and self.state["status"] == "failed":
            raise ValueError("预览未完成")
        return kind is Paused
