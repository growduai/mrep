"""本地制作入口。所有操作复用子模块的审核记录和进度。"""
import argparse
import contextlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from . import preview as p, product_review, progress, script_review, workspace

ROOT = workspace.CONFIG.parent


def call(tool, *args):
    result = subprocess.run([sys.executable, ROOT / "ci" / (tool + ".py"), *args],
                            capture_output=True, text=True)
    p.require(result.returncode == 0, result.stderr.strip() or result.stdout.strip())
    return json.loads(result.stdout)


def initialize(a):
    root = a.init.resolve()
    for name in (a.user, a.collection, a.series):
        p.require(re.fullmatch("[a-z0-9][a-z0-9_-]*", name), "请使用小写字母、数字、下划线或连字符")
    root.mkdir(parents=True, exist_ok=True)
    p.require(not any(root.iterdir()), "初始化需要空目录")
    config = root / "workspace.toml"
    paths = workspace.settings(a.config)

    def relative(path):
        return json.dumps(os.path.relpath(path, root), ensure_ascii=False)

    config.write_text(f"""[repos]
aik = {relative(paths["repos"]["aik"])}
aiv = {relative(paths["repos"]["aiv"])}
[digital_person]
cli = {relative(paths["digital_person"]["cli"])}
[dependencies]
python = {relative(paths["dependencies"]["python"])}
[fonts]
candidates = {json.dumps(paths["fonts"]["candidates"], ensure_ascii=False)}
[content]
id = "{a.collection}"
adapter = "markdown"
root = "content"
docs = "docs"
knowledge = "data/knowledge"
[workflow]
task = "task.toml"
reviews = "reviews"
episodes = "episodes"
[outputs]
root = "runs"
[user]
identity = "identity.json"
""")
    p.write(root / "identity.json", dict(user=a.user))
    (root / "task.toml").write_text(f'collection="{a.collection}"\nvariant="short"\ninclude_video=false\n')
    (root / "episodes").mkdir()
    call("author", "--config", config, "init", a.collection, a.series,
         "--collection-title", a.collection, "--series-title", a.series)
    return dict(config=config, collection=a.collection, series=a.series)


def extract(source):
    body = re.sub(r"\A---\s*\n.*?\n---[ \t]*\n", "", source.read_text(), flags=re.S)
    lines = []
    fence = None
    for line in body.splitlines():
        line = line.strip()
        if line.startswith(("```", "~~~")):
            if fence is None:
                fence = line[:3]
            elif line.startswith(fence):
                fence = None
            continue
        if fence or not line or line.startswith(("#", "|", "!", "<", "---")):
            continue
        line = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", line).replace("**", "").replace("`", "")
        lines.extend(x.strip() for x in re.split(r"(?<=[。！？])", line) if x.strip())
    p.require(lines, "母稿没有可提取的正文，请手动提供口播")
    return "\n".join(lines[:10])


def draft_status(config, cfg, task):
    root = cfg["content"]["root"] / "drafts" / task["collection"]
    if not root.is_dir() or cfg["content"].get("adapter") != "markdown":
        return dict(stage="done")
    catalog = call("author", "--config", config, "list")
    group = next(item for item in catalog if item["collection"]["id"] == task["collection"])
    for series in group["collection"]["series_order"]:
        pending = []
        for file in sorted((root / series).glob("*.md")):
            if file.name == "_index.md":
                continue
            ids = [task["collection"], series, file.stem]
            data = call("author", "--config", config, "status", *ids)
            if data["state"] == "admitted":
                continue
            pending.append(dict(stage="author_" + data["state"], ids=ids, source=file,
                                revision=data["revision"], history=data["history"]))
        if len(pending) == 1:
            return pending[0]
        if pending:
            return dict(stage="choose_draft", drafts=pending)
    return dict(stage="done")


def status(cfg, task, config):
    rows = p.pending(cfg, task)
    if not rows:
        return draft_status(config, cfg, task)
    report, inputs = p.prepare(cfg, task)
    info = dict(document=report["document"], title=report["title"], source=inputs["source"])
    if task.get("include_video", True):
        record = p.review_path(cfg, report["document"], task["variant"])
        if not record.exists() and "episodes" in cfg["workflow"]:
            return dict(info, stage="draft_script")
        if record.exists() and report["script_review"] != "approved":
            review = script_review.review(cfg, task, argparse.Namespace(decision=None))
            stage = "resubmit" if review["changed"] else "script_" + review["decision"]
            return {**info, **review, "stage": stage}
    if report["blockers"]:
        return dict(info, stage="blocked", reasons=report["blockers"], job=report.get("voice_job"))
    signature, _ = p.production_signature(report, inputs)
    base = cfg["outputs"]["root"] / inputs["cfg"]["user"]["id"] / report["instance"]
    for path in sorted(base.glob("*/run.json"), key=lambda f: f.stat().st_mtime_ns, reverse=True):
        state = p.read(path)
        if state.get("signature") != signature:
            continue
        out = path.parent
        if state["status"] != "local_preview":
            return dict(info, stage=state["status"], run=out, completed=state["completed"])
        review = product_review.inspect(out)
        states = review["states"].values()
        stage = "advance" if all(x == "approved" for x in states) else "product_review"
        if "returned" in states:
            stage = "returned"
        return dict(info, stage=stage, run=out, **review)
    return dict(info, stage="produce")


def execute(a, cfg):
    while True:
        task = workspace.load_task(cfg)
        result = status(cfg, task, a.config)
        stage = result["stage"]
        if a.action in ("approve", "reject"):
            p.require(a.reviewer.strip() and a.revision, "需要审核人和版本")
            approve = a.action == "approve"
            p.require(approve or a.note.strip(), "退回需填写原因")
            if stage == "author_pending":
                call("author", "--config", a.config, "review", *result["ids"],
                     "--reviewer", a.reviewer, "--revision", a.revision, "--note", a.note,
                     "--decision", "approved" if approve else "returned")
            elif stage == "script_pending":
                a.decision = "approved" if approve else "rejected"
                script_review.review(cfg, task, a)
            else:
                p.require(stage == "product_review" and a.product, "请选择待审成品 --product")
                call("product_review", result["run"], "--config", a.config, "--product", a.product,
                     "--revision", a.revision, "--reviewer", a.reviewer, "--note", a.note,
                     "--decision", "approved" if approve else "returned")
            return status(cfg, task, a.config)
        if a.action in ("status", "review"):
            return result
        if stage == "author_draft":
            call("author", "--config", a.config, "submit", *result["ids"])
        elif stage == "author_approved":
            if not a.order:
                return dict(result, required="--order")
            call("author", "--config", a.config, "admit", *result["ids"], "--order", str(a.order))
            a.order = None
        elif stage == "draft_script":
            with tempfile.TemporaryDirectory() as folder:
                draft = Path(folder) / "script.txt"
                draft.write_text(extract(result["source"]))
                p.submit_script(cfg, task, draft)
        elif stage == "resubmit":
            a.revision, a.decision = result["revision"], "pending"
            script_review.review(cfg, task, a)
        elif stage in ("produce", "paused", "failed", "running", "returned"):
            options = {}
            if stage == "paused":
                options["resume"] = result["run"]
            elif stage in ("failed", "running"):
                options["retry"] = result["run"]
            elif stage == "returned" and not a.rebuild:
                return result
            with contextlib.redirect_stdout(sys.stderr):
                p.preview(cfg, task, pause_after=a.pause_after, **options)
            if a.pause_after:
                return status(cfg, task, a.config)
        elif stage == "advance":
            progress.update(cfg, None, "advance", result["run"])
        else:
            return result
        if a.action == "next":
            return status(cfg, workspace.load_task(cfg), a.config)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=workspace.CONFIG / "workspace.toml")
    commands = parser.add_subparsers(dest="action", required=True)
    desk = commands.add_parser("editorial", help="从数字人和博客母稿生成本地编辑档案")
    desk.add_argument("--postgres", type=Path)
    init = commands.add_parser("init")
    init.add_argument("init", type=Path)
    for name in ("user", "collection", "series"):
        init.add_argument("--" + name, required=True)
    for name in ("author", "person", "narration", "progress"):
        commands.add_parser(name, add_help=False).add_argument("args", nargs=argparse.REMAINDER)
    for name in ("status", "run", "next", "review", "approve", "reject"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--order", type=int)
        cmd.add_argument("--pause-after")
        cmd.add_argument("--rebuild", action="store_true")
        cmd.add_argument("--reviewer", default="")
        cmd.add_argument("--revision")
        cmd.add_argument("--product", choices=["video", "article"])
        cmd.add_argument("--note", default="")
    a, extra = parser.parse_known_args()
    if hasattr(a, "args"):
        raise SystemExit(subprocess.call([sys.executable, ROOT / "ci" / (a.action + ".py"),
                                         "--config", a.config, *extra, *a.args]))
    if extra:
        parser.error(str(extra))
    try:
        if a.action == "editorial":
            from . import editorial
            result = editorial.dispatch(workspace.settings(a.config), a)
        elif a.action == "init":
            result = initialize(a)
        else:
            cfg = workspace.settings(a.config)
            if a.action in ("status", "review"):
                result = execute(a, cfg)
            else:
                root = cfg["outputs"]["root"]
                root.mkdir(parents=True, exist_ok=True)
                with p.workflow.exclusive(root):
                    result = execute(a, cfg)
        print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
    except (OSError, KeyError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
