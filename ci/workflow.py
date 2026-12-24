"""预览阶段顺序与单次运行记录。"""
import json
from datetime import datetime, timezone


def steps(adapter, video):
    stages = ["catalog"]
    if adapter == "hexo":
        stages.append("site")
    stages.append("article")
    if video:
        stages.extend(["video", "package"])
    return [*stages, "verify"]


def save(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


class Run:
    """每次执行使用独立目录。仅记录错误类型，具体原因留在阶段日志。"""

    def __init__(self, out, report):
        self.path = out / "run.json"
        self.state = {key: report[key] for key in (
            "instance", "collection", "series", "document", "variant", "revision",
            "script_review", "stages")}
        self.state.update(run_id=out.name, status="running", current=None, completed=[])

    def flush(self):
        self.state["updated_at"] = datetime.now(timezone.utc).isoformat()
        save(self.path, self.state)

    def __enter__(self):
        self.flush()
        return self

    def start(self, name):
        current = self.state["current"]
        completed = self.state["completed"]
        position = len(completed) + int(current is not None)
        if self.state["stages"][position:position + 1] != [name]:
            raise ValueError(f"预览阶段顺序错误 {name}")
        if current:
            completed.append(current)
        self.state["current"] = name
        self.flush()

    def __exit__(self, kind, error, trace):
        if kind:
            self.state.update(status="failed", error_type=kind.__name__)
        elif self.state["current"] == "verify" and self.path.with_name("manifest.json").is_file():
            self.state["completed"].append("verify")
            self.state.update(status="local_preview", current=None)
        else:
            self.state.update(status="failed", error_type="IncompleteRun")
        self.flush()
        if not kind and self.state["status"] == "failed":
            raise ValueError("预览未完成")
