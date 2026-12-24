"""本地成品审核。审核记录独立于不可改写的运行清单。"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from .preview import child, digest, read, require, verify
    from .workflow import save, exclusive
else:
    from preview import child, digest, read, require, verify
    from workflow import save, exclusive


def inspect(out):
    version = digest(out / "manifest.json")
    manifest = verify(out)
    run = read(out / "run.json")
    require(manifest.get("schema_version") in (1, 2) and
            run["status"] == manifest["status"] == "local_preview" and
            run["run_id"] == manifest["run_id"] == out.name, "需要已完成的预览")
    require(version == digest(out / "manifest.json"), "校验期间清单已更改")
    products = {"article": manifest["article"]}
    if "video" in manifest["stages"]:
        products["video"] = manifest["video"]
    history = child(out, "product-reviews.json")
    events = read(history) if history.exists() else []
    states = {key: "pending" for key in products}
    for event in events:
        if event["revision"] == version and event["product"] in products:
            states[event["product"]] = event["decision"]
    return dict(revision=version, products=products, states=states, history=events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--product", choices=["article", "video"])
    parser.add_argument("--decision", choices=["approved", "returned"])
    parser.add_argument("--reviewer")
    parser.add_argument("--revision")
    parser.add_argument("--note", default="")
    parser.add_argument("--advance", action="store_true", help="全部成品通过后推进对应制作队列")
    parser.add_argument("--config", type=Path)
    parser.add_argument("--task", type=Path)
    args = parser.parse_args()
    if args.advance and args.decision != "approved":
        parser.error("--advance 只能与通过审核一起使用")
    out = args.run.resolve()
    try:
        if any((args.product, args.decision, args.reviewer, args.revision, args.note)):
            require(args.decision and args.product and args.reviewer and args.reviewer.strip(),
                    "请指定成品、审核结论和审核人")
            require(args.decision != "returned" or args.note.strip(), "退回需填写修改意见")
            with exclusive(out):
                report = inspect(out)
                require(args.revision == report["revision"], "清单版本不一致，请重新审阅")
                require(args.product in report["products"], "本次运行没有该成品")
                if args.decision == "approved" and "video" in report["products"]:
                    if __package__:
                        from . import preview, workspace
                    else:
                        import preview
                        import workspace
                    cfg = workspace.settings(args.config or workspace.CONFIG / "workspace.toml")
                    task = workspace.load_task(cfg, args.task)
                    preview.require_current_video(out, *preview.prepare(cfg, task))
                report["history"].append(dict(
                    revision=args.revision, product=args.product, reviewer=args.reviewer.strip(),
                    decision=args.decision, note=args.note, at=datetime.now(timezone.utc).isoformat()))
                save(child(out, "product-reviews.json"), report["history"])
        result = inspect(out)
        if args.advance and all(v == "approved" for v in result["states"].values()):
            if __package__:
                from . import progress, workspace
            else:
                import progress
                import workspace
            cfg = workspace.settings(args.config or workspace.CONFIG / "workspace.toml")
            result["progress"] = progress.update(cfg, args.task, "advance", out)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
