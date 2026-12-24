"""数字人版本、用户素材与创作草稿的本地交接入口。"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

if __package__:
    from . import workspace, workflow
else:
    import workspace
    import workflow


def aip(cfg, root, *args):
    result = subprocess.run([cfg["digital_person"]["cli"], "--workspace", root, "--json", *args],
                            capture_output=True, text=True)
    if result.returncode:
        raise ValueError(f"aip {args[0]} {args[1]} 执行失败 {result.stderr[:300]}")
    result = json.loads(result.stdout)
    if not result.get("ok") or result.get("schema_version") != 1:
        raise ValueError("不支持的 aip 响应")
    return result["data"]


def export_media(cfg, directory, identity, ref):
    source = (directory / identity["model"]).resolve()
    model = json.loads(source.read_text())
    if model["person"] != identity["person"] or not model["voice"]["voice_id"]:
        raise ValueError("人物或音色不匹配")
    parent = directory / "production"
    parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        bundle = Path(tmp) / "bundle"
        bundle.mkdir()
        if (source.parent / "assets").is_symlink():
            raise ValueError("素材根不能为符号链接")
        for asset in (source.parent / "assets").rglob("*"):
            if asset.is_symlink():
                raise ValueError("素材不能包含符号链接")
        shutil.copytree(source.parent / "assets", bundle / "assets")
        shutil.copyfile(source, bundle / "model.json")
        windows = source.parent / "brand_windows.json"
        if windows.is_file():
            shutil.copyfile(windows, bundle / windows.name)
        for name in ("avatar", "mascot"):
            asset = (bundle / model["assets"][name]).resolve()
            if not asset.is_relative_to(bundle.resolve()) or not asset.is_file():
                raise ValueError(f"缺少素材 {name}")
        files = {str(f.relative_to(bundle)): workflow.checksum(f)
                 for f in bundle.rglob("*") if f.is_file()}
        manifest = dict(**ref, files=files, person=identity["person"])
        key = workflow.fingerprint(manifest)
        workflow.save(bundle / "manifest.json", manifest)
        if not (parent / key).exists():
            bundle.rename(parent / key)
        return key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=workspace.CONFIG / "workspace.toml")
    cmds = parser.add_subparsers(dest="action", required=True)
    create = cmds.add_parser("create")
    create.add_argument("--name", required=True)
    create.add_argument("--bio", required=True)
    create.add_argument("--source", type=Path)
    cmds.add_parser("migrate")
    pin = cmds.add_parser("pin")
    pin.add_argument("commit")
    cmds.add_parser("show")
    feedback = cmds.add_parser("feedback")
    for key in ("collection", "series", "document", "revision"):
        feedback.add_argument(key)
    draft = cmds.add_parser("draft")
    for key in ("collection", "series", "document", "source_id"):
        draft.add_argument(key)
    draft.add_argument("--title", required=True)
    args = parser.parse_args()
    cfg = workspace.settings(args.config)
    path = cfg["user"]["identity"]
    identity = json.loads(path.read_text())
    folder = path.parent
    root = (folder / identity.get("aip", {}).get("workspace", "aip")).resolve()
    if args.action == "create":
        if root.exists() or "aip" in identity or "model" in identity:
            parser.error("已有数字人或人物模型，请使用现有绑定或 migrate")
        if args.source and not args.source.is_file():
            parser.error("缺少本地文档")
        aip(cfg, root, "workspace", "init")
        pid = aip(cfg, root, "person", "create", "--name", args.name, "--bio", args.bio)["person_id"]
        identity["person"] = identity.get("person", identity["user"])
        if args.source:
            document = aip(cfg, root, "document", "draft", "--person", pid,
                           "--name", args.source.stem, "--from", str(args.source.resolve()))
        commit = aip(cfg, root, "person", "commit", pid, "-m", "初始化数字人")["commit_id"]
    elif args.action == "migrate":
        if "aip" in identity or root.exists():
            parser.error("已有数字人工作区，不会覆盖")
        bound = workspace.bind_person(cfg, media=True)
        model = json.loads(bound["person"]["model"].read_text())
        aip(cfg, root, "workspace", "init")
        person = aip(cfg, root, "person", "create", "--name", identity["person"],
                     "--bio", model["identity"].get("role", ""))
        pid = person["person_id"]
        with tempfile.TemporaryDirectory() as tmp:
            text = Path(tmp) / "persona.md"
            text.write_text(model["persona"], encoding="utf-8")
            draft = aip(cfg, root, "persona", "edit", "--person", pid, "--from", text)
            aip(cfg, root, "persona", "publish", "--person", pid, draft["revision_id"])
        for name in ("avatar", "mascot"):
            asset = bound["person"]["model"].parent / model["assets"][name]
            aip(cfg, root, "asset", "add", str(asset), "--person", pid)
        commit = aip(cfg, root, "person", "commit", pid, "-m", "导入已确认的人物模型")["commit_id"]
    else:
        pid = identity["aip"]["person_id"]
        commit = args.commit if args.action == "pin" else identity["aip"]["person_revision"]
    if args.action == "feedback":
        tool = cfg["repos"]["aik"] / "tools/author.py"
        status = subprocess.check_output([sys.executable, tool, "--root", cfg["content"]["root"],
                                          "status", args.collection, args.series, args.document])
        events = json.loads(status)["history"]
        event = next((e for e in reversed(events) if e.get("revision") == args.revision
                      and e.get("reviewer") and e.get("note", "").strip()), None)
        if not event or event.get("creator", {}).get("person_id") != pid:
            raise ValueError("未找到该数字人的审稿意见")
        origin = event["creator"]
        candidate = aip(cfg, root, "person", "feedback", pid, "--commit", origin["person_revision"],
                        "--document", origin["document"]["id"], "--revision", args.revision,
                        "--note", event["note"])
        print(json.dumps(candidate))
        return
    command = ["person", "handoff", pid, "--commit", commit]
    if args.action == "draft":
        command += ["--document", args.source_id]
    ref = aip(cfg, root, *command)
    if ref["person_id"] != pid or ref["person_revision"] != commit:
        raise ValueError("数字人版本不符")
    if args.action in ("create", "migrate", "pin"):
        ref["workspace"] = identity.get("aip", {}).get("workspace", "aip")
        if "model" in identity:
            ref["bundle"] = export_media(cfg, folder, identity, ref)
        identity["aip"] = ref
        workflow.save(path, identity)
        if args.action == "create" and args.source:
            ref = dict(ref, source_id=document["document_id"])
    elif args.action == "draft":
        if ref["document"]["id"] != args.source_id:
            raise ValueError("文档编号不符")
        tool = cfg["repos"]["aik"] / "tools/author.py"
        subprocess.run([sys.executable, tool, "--root", cfg["content"]["root"], "import-draft",
                        args.collection, args.series, args.document, "--title", args.title],
                       input=json.dumps(ref), text=True, check=True)
        return
    else:
        if "bundle" in identity["aip"]:
            workspace.bind_person(cfg, media=True)
            ref["bundle"] = identity["aip"]["bundle"]
    print(json.dumps(ref, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
