"""依据成品审核记录推进当前制作队列，或撤销最近一次推进。"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import preview, product_review, workflow, workspace
else:
    import preview, product_review, workflow, workspace


def update(cfg, task_file, action, out=None, reason=""):
    task = workspace.load_task(cfg, task_file, managed=True)
    path = workspace.progress_path(cfg, task)
    preview.require(path is not None, "请先配置用户身份")
    if action == "status":
        return preview.read(path) if path.exists() else dict(after=task.get("after"), history=[])
    path.parent.mkdir(parents=True, exist_ok=True)
    with workflow.exclusive(path.parent):
        task = workspace.load_task(cfg, task_file, managed=True)
        preview.require(workspace.progress_path(cfg, task) == path, "用户或任务发生变化")
        state = preview.read(path) if path.exists() else dict(after=task.get("after"), history=[])
        event = dict(action=action, before=state["after"], at=datetime.now(timezone.utc).isoformat())
        if action == "rollback":
            preview.require(reason.strip(), "回退必须填写原因")
            stack = []
            for item in state["history"]:
                if item["action"] == "advance":
                    stack.append(item)
                else:
                    stack.pop()
            preview.require(stack, "没有可回退的本地推进记录")
            event.update(after=stack[-1]["before"], reason=reason, run_id=stack[-1]["run_id"])
        else:
            out = out.resolve()
            report, inputs = preview.prepare(cfg, task)
            preview.require(not report["blockers"], "；".join(report["blockers"]))
            bound = inputs["cfg"]
            base = cfg["outputs"]["root"] / bound["user"]["id"] / report["instance"]
            preview.require(out.parent == base.resolve(), "运行目录与当前用户或实例不符")
            with workflow.exclusive(out):
                review = product_review.inspect(out)
                manifest = preview.read(out / "manifest.json")
                preview.require(all(v == "approved" for v in review["states"].values()),
                                "当前任务仍有未通过审核的成品")
                if "video" in review["products"]:
                    preview.require_current_video(out, report, inputs)
                model = bound.get("person", {}).get("model")
                preview.require(manifest.get("user") == bound["user"]["id"]
                                and manifest["instance"] == report["instance"]
                                and manifest["task"] == inputs["task"]
                                and manifest.get("presentation", {}) == report["presentation"]
                                and manifest["adapter"] == inputs["adapter"].kind
                                and manifest["url"] == inputs["url"]
                                and manifest.get("row_revision") == workflow.fingerprint(inputs["row"])
                                and manifest["source_revision"] == report["revision"]
                                and manifest["model_revision"] == (preview.digest(model) if model else None),
                                "当前队列、母稿或人物与成品不一致")
                event.update(after=report["document"], run_id=out.name, revision=review["revision"])
                return commit(path, state, event)
        return commit(path, state, event)


def commit(path, state, event):
    state["after"] = event["after"]
    state["history"].append(event)
    workflow.save(path, state)
    return event


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=workspace.CONFIG / "workspace.toml")
    parser.add_argument("--task", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status")
    sub.add_parser("advance").add_argument("run", type=Path)
    sub.add_parser("rollback").add_argument("--reason", required=True)
    args = parser.parse_args()
    try:
        result = update(workspace.settings(args.config), args.task, args.action,
                        getattr(args, "run", None), getattr(args, "reason", ""))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
