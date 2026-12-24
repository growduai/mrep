"""根据目录顺序准备本地学习资料。默认仅查看选样。"""
import argparse
import json
import re
import statistics
import tomllib
from pathlib import Path

if __package__:
    from . import person, preview, workflow, workspace
else:
    import person, preview, workflow, workspace


def features(text):
    text = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.S)
    fences = re.findall(r"(?ms)^```[^\n]*\n.*?^```", text)
    prose = re.sub(r"(?ms)^```[^\n]*\n.*?^```", "", text)
    lines = [s for s in prose.splitlines() if s and not s.startswith(("#", "|", ">", "- "))]
    return dict(headings=re.findall(r"(?m)^## (.+)$", prose),
                code_blocks=len(fences), tables=bool(re.search(r"(?m)^\|.*\|", prose)),
                median_line_length=statistics.median(map(len, lines)) if lines else None)


def samples(cfg, plan):
    rows = preview.pending(cfg, {"collection": plan["collection"]})
    rows = [r for r in rows if r["series"] == plan["series"] and r.get("status") == "published"]
    n = plan["holdout"]
    preview.require(type(n) is int and 0 < n < len(rows), "学习集与评估集都需要文档")
    root = cfg["content"]["root"]
    docs = preview.child(root, cfg["content"]["docs"])
    result = []
    seen = set()
    for i, row in enumerate(rows):
        source = preview.child(docs, Path(row["source"]).relative_to(cfg["content"]["docs"]))
        digest = workflow.checksum(source)
        preview.require(digest not in seen, "样本内容重复，请检查评估集")
        seen.add(digest)
        item = dict(id=row["id"], title=row["title"], source=row["source"], sha256=digest)
        if i < len(rows) - n:
            item["features"] = features(source.read_text(encoding="utf-8"))
        result.append(item)
    return result[:-n], result[-n:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=workspace.CONFIG / "workspace.toml")
    parser.add_argument("--plan", type=Path, default=workspace.CONFIG / "learning.toml")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    cfg = workspace.settings(args.config)
    plan = tomllib.loads(args.plan.read_text())
    train, held = samples(cfg, plan)
    path = cfg["user"]["identity"]
    binding = preview.read(path)["aip"]
    pid = binding["person_id"]
    root = (path.parent / binding["workspace"]).resolve()
    report = dict(plan=plan, person_id=pid, instance=cfg["content"]["id"], train=train, holdout=held)
    folder = path.parent / "learning" / workflow.fingerprint(report)
    print(folder, len(train), len(held), flush=True)
    if not args.apply:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    folder.mkdir(parents=True, exist_ok=True)
    with workflow.exclusive(folder):
        state = folder / "report.json"
        if state.exists():
            report = preview.read(state)
        if "commit" in report:
            print(report["commit"])
            return
        def call(*cmd):
            return person.aip(cfg, root, *cmd)
        docs = folder / "sources"
        docs.mkdir(exist_ok=True)
        for item in train:
            data = preview.child(cfg["content"]["root"], item["source"]).read_bytes()
            dest = docs / (item["sha256"] + ".md")
            if not dest.exists():
                with dest.open("xb") as out:
                    out.write(data)
            preview.require(workflow.checksum(dest) == item["sha256"], "来源已变化")
        if "grant" not in report:
            report["grant"] = call("document", "workspace", "add", docs, "--access", "read")
            workflow.save(state, report)
        imports = report.setdefault("imports", {})
        for item in train:
            if item["id"] in imports:
                continue
            outcome = call("document", "add", docs / (item["sha256"] + ".md"), "--person", pid)
            preview.require(outcome["original_hash"] == item["sha256"], "导入摘要不一致")
            imports[item["id"]] = outcome
            workflow.save(state, report)
        if "activity" not in report:
            report["activity"] = call("learn", "start", pid, "--skill", plan["skill"], plan["goal"])
            workflow.save(state, report)
        report["commit"] = call("person", "commit", pid, "-m", plan["skill"] + " 学习材料")["commit_id"]
        workflow.save(state, report)
        print(report["commit"])


if __name__ == "__main__":
    main()
