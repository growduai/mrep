"""查看、审核或重新提交当前队首口播。"""
import argparse
from contextlib import nullcontext
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile

if __package__:
    from . import preview as p
else:
    import preview as p


def review(cfg, task, args):
    row, source, docs, _ = p.select(cfg, task)
    base = p.episode_root(cfg)
    key = p.find_episode(base, docs, source) + "/" + task["variant"]
    script = p.child(base, key + "/口播稿.md")
    record = p.review_path(cfg, row["id"], task["variant"])
    with (p.workflow.exclusive(record.parent) if args.decision else nullcontext()):
        state = p.read(record)
        p.require(state["episode"] == key, "审核记录与期目录不匹配")
        current = dict(episode=key, source_revision=p.digest(source), script_revision=p.digest(script))
        revision = p.workflow.fingerprint([current, state])
        changed = any(state[k] != v for k, v in current.items())
        if args.decision:
            p.require(args.revision == revision, "版本已变化，请重新查看")
            if args.decision == "pending":
                p.require(changed, "请先修改母稿或口播稿")
            else:
                p.require(not changed and state["decision"] == "pending", "请先重新送审")
                p.require(args.reviewer.strip(), "缺少审核人")
            body = script.read_text().split("```")
            p.require(len(body) == 3 and body[1].strip(), "口播正文格式错误")
            history = state.pop("history", [])
            state = dict(**current, decision=args.decision, reviewer=args.reviewer.strip(),
                         note=args.note, at=datetime.now(timezone.utc).isoformat(),
                         history=[*history, state])
            with tempfile.NamedTemporaryFile(mode="w", dir=record.parent, delete=False) as tmp:
                json.dump(state, tmp, ensure_ascii=False, indent=2)
            Path(tmp.name).replace(record)
            revision = p.workflow.fingerprint([current, state])
            changed = False
        return dict(source=str(source), script=str(script), revision=revision,
                    changed=changed, decision=state["decision"], note=state.get("note", ""))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=p.CONFIG / "workspace.toml")
    parser.add_argument("--task", type=Path)
    parser.add_argument("--decision", choices=["approved", "rejected", "pending"])
    parser.add_argument("--revision")
    parser.add_argument("--reviewer", default="")
    parser.add_argument("--note", default="")
    args = parser.parse_args()
    try:
        cfg = p.settings(args.config.resolve())
        print(json.dumps(review(cfg, p.load_task(cfg, args.task), args), ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError) as error:
        sys.exit(str(error))
