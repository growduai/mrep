"""按工作区配置编排本地预览。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

import yaml

if __package__:
    from . import content_input, workflow
    from .workspace import CONFIG, settings, load_task, bind_person
else:
    import content_input, workflow
    from workspace import CONFIG, settings, load_task, bind_person


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def child(root, name):
    root = root.resolve()
    p = (root / name).resolve()
    require(p.is_relative_to(root) and p != root, f"越界路径 {name}")
    return p


def pending(cfg, task):
    require(not {"series", "document", "episode"}.intersection(task),
            "请移除固定系列、文档和视频路径，按合集顺序选稿")
    content = cfg["content"]
    require(not (content["root"] / ".aik/admission.json").exists(), "母稿正在入库或等待恢复")
    knowledge = child(content["root"], content["knowledge"])
    tool = child(cfg["repos"]["aik"], "tools/catalog.py")
    require(tool.is_file(), f"缺少 aik 目录读取器 {tool}")
    args = [sys.executable, "-I", str(tool), "--knowledge", str(knowledge),
            "--collection", task["collection"], "--queue"]
    if "after" in task:
        require(isinstance(task["after"], str) and task["after"], "进度应为非空文档 ID")
        args.extend(["--after", task["after"]])
    process = subprocess.run(args, capture_output=True, encoding="utf-8")
    require(process.returncode == 0, process.stderr.strip())
    return json.loads(process.stdout)


def select(cfg, task):
    content = cfg["content"]
    rows = pending(cfg, task)
    require(rows, "当前进度后没有可制作的文档，请检查归档状态和制作进度")
    row = rows[0]
    root = content["root"]
    knowledge = child(root, content["knowledge"])
    source = child(root, row["source"])
    docs = child(root, content["docs"])
    require(source.is_file() and source.is_relative_to(docs), "无效母稿")
    return row, source, docs, knowledge


def post_slug(rel):
    return rel.parent if rel.name == "index.md" else rel.with_suffix("")


def episode_root(cfg):
    if "episodes" in cfg["workflow"]:
        return cfg["workflow"]["episodes"]
    return cfg["repos"]["aiv"] / "script/episodes"


def submit_script(cfg, task, draft):
    require("episodes" in cfg["workflow"], "请配置 workflow.episodes 为用户视频资料目录")
    row, source, docs, _ = select(cfg, task)
    parts = [row["collection"], row["series"], row["id"], task["variant"]]
    require(all(re.fullmatch(r"[\w-]+", part) for part in parts), "无效视频目录")
    episode = "/".join(parts[:3])
    key = "/".join(parts)
    base = episode_root(cfg)
    ep = child(base, key)
    record = review_path(cfg, row["id"], task["variant"])
    text = draft.read_text().strip()
    require(text and "```" not in text, "请提供纯文本口播稿")
    require(not re.search(r"^## ", text, re.M), "口播稿请每行一句，去掉 Markdown 标题")
    spec = dict(source=source.relative_to(docs).as_posix(), episode=episode)
    skeleton = ep.parent / "skeleton.yaml"
    if skeleton.exists():
        require(yaml.safe_load(skeleton.read_text()) == spec, "已有骨架与母稿不符")
    else:
        for path in base.rglob("skeleton.yaml"):
            require(child(docs, yaml.safe_load(path.read_text())["source"]) != source,
                    "该母稿已有其他视频目录")
    require(not record.exists() and not ep.exists(), "已有审校记录或视频资料，未覆盖")
    ep.mkdir(parents=True)
    if not skeleton.exists():
        skeleton.write_text(yaml.safe_dump(spec, allow_unicode=True))
    script = ep / "口播稿.md"
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    subtitles = "\n".join(f"| {i} | {line.replace('|', '｜')} |"
                          for i, line in enumerate(lines, 1))
    script.write_text(f"## 口播稿\n\n```\n{text}\n```\n\n"
                      f"## 字幕文本\n\n| # | 字幕 |\n| --- | --- |\n{subtitles}\n")
    pending_review = dict(episode=key, source_revision=digest(source),
                          script_revision=digest(script), decision="pending", reviewer="")
    record.parent.mkdir(parents=True, exist_ok=True)
    with record.open("x") as stream:
        json.dump(pending_review, stream, ensure_ascii=False, indent=2)
    return dict(source=str(source), script=str(script), record=str(record), **pending_review)


def find_episode(base, docs, source):
    matches = []
    for path in base.rglob("skeleton.yaml"):
        spec = yaml.safe_load(path.read_text())
        if child(docs, spec["source"]) == source:
            require(child(base, spec["episode"]) == path.parent.resolve(), "视频目录与骨架不一致")
            matches.append(spec["episode"])
    require(matches, f"等待口播审校与视频资料准备，未跳过当前母稿 {source}")
    require(len(matches) == 1, "母稿对应多个视频目录")
    return matches[0]


def stage(src, dest, *exclude):
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", ".env*", "secrets.json", "node_modules", *exclude))


def run(folder, log, *args, **env):
    clean = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "TMPDIR") if k in os.environ}
    print(folder.name, *args[:4], flush=True)
    with log.open("a") as out:
        r = subprocess.run(args, cwd=folder, env={**clean, **env},
                           stdout=out, stderr=subprocess.STDOUT)
    if r.returncode:
        raise RuntimeError(log.read_text()[-1200:])


def verify(out):
    manifest = read(out / "manifest.json")
    validate_manifest(out, manifest)
    return manifest


def validate_manifest(out, manifest):
    require(bool(manifest.get("checksums")), "产物清单为空")
    if "schema_version" in manifest:
        require(manifest["schema_version"] in (1, 2), "不支持的清单版本")
        require(manifest["adapter"] in ("hexo", "markdown"), "未知内容入口")
        stages = workflow.steps(manifest["adapter"], manifest["task"]["include_video"], legacy=manifest["schema_version"] == 1)
        require(stages == manifest["stages"], "任务阶段与清单不匹配")
        required = ["catalog.json", manifest["article"]]
        for asset in manifest.get("attachments", {}).values():
            required.append(asset["file"])
            require(manifest["checksums"].get(asset["file"]) == asset["sha256"], "附件摘要不一致")
        if "site" in stages:
            required.append(manifest["page"])
        if "video" in stages:
            require(manifest["script_review"] == "approved", "口播未确认")
            required.append(manifest["video"])
            require(manifest["checksums"].get(manifest["video"]) == manifest["digest"], "成片摘要不一致")
            if "package" in stages:
                packed = manifest["package"] + "/video.mp4"
                required.append(packed)
                require(manifest["checksums"].get(packed) == manifest["digest"], "视频包与成片不一致")
        if manifest["schema_version"] == 2:
            require(manifest["checksums"].get(manifest["article"]) == manifest["source_revision"],
                    "通用文档与母稿不一致")
        require(set(required) <= manifest["checksums"].keys(), "清单缺少必要产物")
    for file, expected in manifest["checksums"].items():
        require(digest(child(out, file)) == expected, f"产物已变化 {file}")


def approved_text(ep, record, key, version):
    script = ep / "口播稿.md"
    expected = {"episode": key, "source_revision": version, "script_revision": digest(script)}
    if not record.is_file():
        raise ValueError(f"等待人工确认口播稿 {script}，未启动视频制作。审校记录 {record} {expected}")
    approval = read(record)
    require(approval.get("decision") == "approved" and approval.get("reviewer", "").strip()
            and all(approval.get(k) == v for k, v in expected.items()), "口播未确认或版本已变，请重新审稿")
    parts = script.read_text().split("```")
    require(len(parts) >= 3 and parts[1].strip(), "口播正文为空")
    return parts[1]


def card_contract(key, title, text):
    """按已审口播的行序生成通用要点卡，保留每句原文。"""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    require(lines, "口播正文为空")
    segments = []
    for i in range(0, len(lines), 2):
        items = lines[i:i + 2]
        segments.append(dict(id=f"s{len(segments)+1:02d}", renderer="pyv.generic.gen_card",
                             sentences=list(range(i, i + len(items))),
                             params=dict(title=title, items=items)))
    return dict(version=1, episode=key, title=title, segments=segments)


def check_review(ep, record, key, version):
    text = approved_text(ep, record, key, version)
    spoken = (ep / "narration.spoken.txt").read_text()
    require("".join(text.split()) == "".join(spoken.split()), "配音文本与确认稿不符")


def approved_assets(root, row):
    assets = {}
    for item in row.get("attachments", []):
        name, sha = item["path"], item["sha256"]
        require(isinstance(name, str) and name and not Path(name).is_absolute()
                and ".." not in Path(name).parts, "附件路径无效")
        require(re.fullmatch(r"[a-f0-9]{64}", sha), "附件摘要无效")
        blob = child(root, f".aik/blobs/{sha}")
        require(blob.is_file() and blob.stat().st_size == item["size"] and digest(blob) == sha,
                f"已审附件快照已变化 {name}")
        require(name not in assets, "附件路径重复")
        assets[name] = blob
    return assets


def voice_job(cfg, key, version, script):
    model = cfg["person"]["model"]
    job = dict(user=cfg["user"]["id"], instance=cfg["content"]["id"],
               person=cfg["person"]["id"], creator=cfg["creator"], episode=key,
               model_revision=digest(model), source_revision=version,
               script_revision=digest(script), voice_id=read(model)["voice"]["voice_id"])
    return workflow.fingerprint(job)


def prepare(cfg, request, *, voice_only=False):
    content = cfg["content"]
    row, source, docs, knowledge = select(cfg, request)
    task = dict(request, series=row["series"], document=row["id"])
    for name in ("collection", "series", "document", "variant"):
        require(re.fullmatch(r"[\w-]+", task[name]), name)
    task.pop("sections", None)
    video = task.setdefault("include_video", True)
    version = digest(source)
    steps = workflow.steps(content.get("adapter", "hexo"), video)
    report = dict(instance=content["id"], collection=row["collection"], series=row["series"],
                  document=row["id"], title=row["title"], source=row["source"],
                  revision=version, variant=task["variant"], stages=steps,
                  article="母稿可读", publish="未执行", blockers=[])
    context = dict(row=row, task=task, source=source, docs=docs, knowledge=knowledge)
    errors = report["blockers"]
    try:
        context["assets"] = approved_assets(content["root"], row)
        report["attachment_count"] = len(context["assets"])
        adapter = content_input.resolve(content, docs, knowledge)
        context["adapter"] = adapter
        report["site"] = "核心生产不构建站点"
        context["url"] = adapter.source_url(row)
    except (OSError, ValueError, KeyError, yaml.YAMLError) as error:
        report.setdefault("site", str(error))
        errors.append(str(error))
    try:
        bound = bind_person(cfg, task.get("person"), video)
        context["cfg"] = bound
        if video and row.get("creator"):
            require(all(row["creator"].get(k) == bound["creator"].get(k)
                        for k in ("person_id", "person_revision", "tree_hash")),
                    "母稿与当前数字人提交不匹配")
        report["creator"] = row.get("creator")
        report["presentation"] = bound["creator"] if video else {}
        if "person" in bound:
            task["person"] = bound["person"]["id"]
            report["person"] = "人物匹配"
        else:
            report["person"] = "文档任务无需人物模型"
    except (OSError, ValueError, KeyError) as error:
        report["person"] = str(error)
        errors.append(str(error))
    if not video:
        report.update(video="任务未启用视频", script_review="not_required")
    else:
        report.update(video="等待审校", script_review="pending")
        try:
            episodes = episode_root(cfg)
            require(episodes.is_dir(), f"缺少视频资料目录 {episodes}")
            episode = find_episode(episodes, docs, source)
            task["episode"] = episode
            key = episode + "/" + task["variant"]
            ep = child(episodes, key)
            record = review_path(cfg, row["id"], task["variant"])
            report["review_record"] = str(record)
            text = approved_text(ep, record, key, version)
            report.update(review="已确认", script_review="approved")
            if errors:
                return report, context
            job = voice_job(bound, key, version, ep / "口播稿.md")
            cache = child(cfg["outputs"]["root"], f"narration/{job}")
            report["voice_job"] = job
            context.update(cache=cache, narration=text, key=key, record=record)
            if voice_only:
                return report, context
            if (ep / "contract.json").is_file():
                require(read(ep / "contract.json")["episode"] == key, "契约不匹配")
                report["contract"] = "existing"
            else:
                report["contract"] = "cards"
                context["cards"] = card_contract(key, row["title"], text)
            if "episodes" in cfg["workflow"] and not cache.exists():
                raise ValueError("请用 ci/narration.py 为当前音色和口播版本导入录音")
            audio = cache if cache.exists() else ep
            if audio == cache:
                receipt = read(cache / "receipt.json")
                require(receipt.get("job") == job and receipt.get("audio") == digest(cache / "narration.mp3"),
                        "配音文件与任务记录不符")
            context["audio"] = audio
            report["audio"] = "imported" if audio == cache else "episode"
            spoken = audio / "narration.spoken.txt"
            require(spoken.is_file() and (audio / "narration.mp3").is_file(), "待配音或补齐配音文本")
            require("".join(text.split()) == "".join(spoken.read_text().split()), "配音文本与确认稿不符")
            report["storyboard"] = "existing" if audio == ep and "cards" not in context and (ep / "storyboard.json").is_file() else "align"
            report["video"] = "配音文本匹配，未执行渲染"
            context.update(key=key, record=record)
        except (ValueError, OSError, KeyError, yaml.YAMLError) as error:
            report.setdefault("review", str(error))
            report["video"] = str(error)
            errors.append(str(error))
    return report, context


def plan(cfg, request):
    return prepare(cfg, request)[0]


def review_path(cfg, document, variant):
    instance = cfg["content"]["id"]
    for part in (instance, document, variant):
        require(re.fullmatch(r"[\w-]+", part), "无效审校路径")
    return child(cfg["workflow"]["reviews"], f"{instance}/{document}/{variant}.json")


def production_signature(report, inputs):
    cfg, task, row = inputs["cfg"], inputs["task"], inputs["row"]
    model = cfg.get("person", {}).get("model")
    identity = digest(model) if model else None
    url, version = inputs["url"], report["revision"]
    dependencies = {}
    if task["include_video"]:
        original = child(episode_root(cfg), inputs["key"])
        dependencies = {name: digest(inputs["audio"] / name)
                        for name in ("narration.mp3", "narration.spoken.txt")}
        dependencies["口播稿.md"] = digest(original / "口播稿.md")
        dependencies["audio_source"] = report["audio"]
        dependencies["contract.json"] = (workflow.fingerprint(inputs["cards"]) if "cards" in inputs
                                         else digest(original / "contract.json"))
        if report["storyboard"] == "existing":
            dependencies["storyboard.json"] = digest(original / "storyboard.json")
        dependencies["approval"] = digest(inputs["record"])
        for name, rel in read(model).get("assets", {}).items():
            if isinstance(rel, str) and (model.parent / rel).is_file():
                dependencies["asset/" + name] = digest(model.parent / rel)
    return workflow.fingerprint([2, cfg, task, row, version, identity, url, dependencies]), dependencies


def require_current_video(out, report, inputs):
    require(not report["blockers"], "；".join(report["blockers"]))
    require(inputs["task"]["include_video"] and
            read(out / "run.json").get("signature") == production_signature(report, inputs)[0],
            "视频制作资料或配置已变化，请重新制作并审核")


def preview(cfg, request, *, resume=None, retry=None, pause_after=None):
    report, inputs = prepare(cfg, request)
    require(not report["blockers"], "；".join(report["blockers"]))
    cfg, task, row = inputs["cfg"], inputs["task"], inputs["row"]
    source, docs, knowledge = inputs["source"], inputs["docs"], inputs["knowledge"]
    adapter, version = inputs["adapter"], report["revision"]
    repos, content = cfg["repos"], cfg["content"]
    root, model = content["root"], cfg.get("person", {}).get("model")
    print(row["collection_title"], row["series_title"], row["title"], flush=True)
    identity = digest(model) if model else None
    url = inputs["url"]
    base = child(child(cfg["outputs"]["root"], cfg["user"]["id"]), content["id"])
    require(not base.is_relative_to(root), "产物目录不能位于 blog 内")
    require(all(not base.is_relative_to(repo) for repo in repos.values()), "产物目录不能位于子仓内")
    base.mkdir(parents=True, exist_ok=True)
    action = "resume" if resume else "retry" if retry else None
    if pause_after:
        require(pause_after in report["stages"][:-1], "无效暂停阶段")
    out = (resume or retry).resolve() if action else Path(tempfile.mkdtemp(dir=base)).resolve()
    require(out.parent == base.resolve() and out.is_dir(), "运行目录不属于当前用户和实例")
    signature, dependencies = production_signature(report, inputs)
    if task["include_video"]:
        original = child(episode_root(cfg), inputs["key"])
    print(out, flush=True)
    with workflow.exclusive(out), workflow.Run(out, report, signature, action, pause_after) as run_state:
        aiv = out / "aiv"
        snapshot = out / "catalog.json"
        catalog_tool = child(repos["aik"], "tools/catalog.py")
        saved = run_state.restore("catalog")
        if saved is None:
            run_state.start("catalog", "catalog.json", "attachments")
        tree = subprocess.check_output([
            sys.executable, "-I", str(catalog_tool), "--knowledge", str(knowledge),
            "--tree", "--root", str(root), "--docs", content["docs"]])
        if saved is None:
            snapshot.write_bytes(tree)
        else:
            require(snapshot.read_bytes() == tree, "知识目录已变化，请新建预览")
        products = [snapshot]
        attachments = {}
        for name, blob in inputs["assets"].items():
            copy = child(out / "attachments", name)
            copy.parent.mkdir(parents=True, exist_ok=True)
            if saved is None:
                with copy.open("xb") as dest, blob.open("rb") as src:
                    shutil.copyfileobj(src, dest)
            require(digest(copy) == blob.name, "复制时附件发生变化")
            attachments[name] = dict(file=str(copy.relative_to(out)), sha256=blob.name)
            products.append(copy)
        if saved is None:
            run_state.finish(products)
        saved = run_state.restore("article")
        text = child(out / "document", source.relative_to(docs))
        if saved is None:
            run_state.start("article", "document")
            text.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, text)
            require(digest(text) == version, "导出期间母稿发生变化")
            run_state.finish([text])
        products.append(text)
        media = {}
        if task.get("include_video", True):
            key, record = inputs["key"], inputs["record"]
            video = aiv / "video/out" / (key + ".mp4")
            ep = aiv / "script/episodes" / key
            saved = run_state.restore("video")
            if saved is None:
                run_state.start("video", "aiv", "video.log")
                if "episodes" in cfg["workflow"]:
                    stage(repos["aiv"], aiv, "build", "out", "episodes")
                    stage(original.parent, ep.parent)
                else:
                    stage(repos["aiv"], aiv, "build", "out")
                if report["audio"] == "imported":
                    for name in ("narration.mp3", "narration.spoken.txt"):
                        shutil.copyfile(inputs["audio"] / name, ep / name)
                        require(digest(ep / name) == dependencies[name], "配音资料已变化")
                check_review(ep, record, key, version)
                if "cards" in inputs:
                    write(ep / "contract.json", inputs["cards"])
                if report["storyboard"] == "align":
                    run(aiv, out / "video.log", sys.executable, "bin/aiv", "video", "align",
                        "--ep", key, AIK_DOCS=str(docs), AIM_MODEL=str(model),
                        PYTHONPATH=str(cfg["dependencies"]["python"]))
                font = subprocess.check_output(
                    [sys.executable, Path(__file__).with_name("font_check.py"), aiv / "video/pipeline",
                     ep, json.dumps(cfg["fonts"]["candidates"])],
                    env={"PYTHONPATH": str(cfg["dependencies"]["python"]), "PATH": os.environ["PATH"],
                         "HOME": os.environ["HOME"]}, text=True).strip()
                require(font, "未找到可用字体")
                for action in ("validate", "brand", "render", "compose", "probe"):
                    run(aiv, out / "video.log", sys.executable, "bin/aiv", "video", action, "--ep", key,
                        AIV_FONT_FAMILY=font, AIK_DOCS=str(docs), AIM_MODEL=str(model), PYTHONPATH=str(cfg["dependencies"]["python"]))
                require(video.is_file(), "缺少成片")
                run_state.finish([video], font=font)
            else:
                font = saved["font"]
            products.append(video)
            media = dict(font=font, video=str(video.relative_to(out)), digest=digest(video))
        run_state.start("verify", "manifest.json")
        for stage_name in report["stages"][:-1]:
            run_state.restore(stage_name)
        require(digest(source) == version and select(cfg, request)[0] == row, "运行期间母稿或知识树变化")
        require(not model or identity == digest(model), "运行期间人物变化")
        checks = {str(f.relative_to(out)): digest(f) for f in products if f.is_file()}
        manifest = dict(schema_version=2, run_id=out.name, adapter=adapter.kind, attachments=attachments,
                        creator=report["creator"], presentation=report["presentation"],
                        user=cfg["user"]["id"], row_revision=workflow.fingerprint(row),
                        script_review=report["script_review"], stages=report["stages"], checksums=checks, **media, task=task, instance=content["id"], source=row["source"],
              source_revision=version, model_revision=identity, url=url,
              article=str(text.relative_to(out)),
              status="local_preview", review="pending")
        validate_manifest(out, manifest)
        workflow.save(out / "manifest.json", manifest)
    print(out / ("run.json" if run_state.state["status"] == "paused" else "manifest.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=CONFIG / "workspace.toml")
    parser.add_argument("--task", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--submit-script", type=Path, help="为队首母稿提交纯文本口播稿待审")
    mode.add_argument("--plan", action="store_true", help="只读检查选稿与审校状态")
    mode.add_argument("--verify", type=Path)
    mode.add_argument("--status", type=Path, help="读取指定运行目录的阶段记录")
    mode.add_argument("--queue", action="store_true", help="按制作顺序输出剩余文档 JSON")
    mode.add_argument("--resume", type=Path, help="恢复已暂停任务")
    mode.add_argument("--retry", type=Path, help="重试失败或异常退出的任务")
    parser.add_argument("--pause-after", help="指定完成后暂停的制作阶段")
    args = parser.parse_args()
    if args.pause_after and (args.submit_script or args.status or args.plan or args.queue or args.verify):
        parser.error("--pause-after 仅用于新建、恢复或重试")
    if args.status:
        print(json.dumps(read(args.status / "run.json"), ensure_ascii=False, indent=2))
        sys.exit(0)
    if args.verify:
        print(verify(args.verify.resolve())["status"])
        sys.exit(0)
    try:
        cfg = settings(args.config.resolve())
        task = load_task(cfg, args.task)
        if args.submit_script:
            print(json.dumps(submit_script(cfg, task, args.submit_script), ensure_ascii=False, indent=2))
        elif args.plan:
            print(json.dumps(plan(cfg, task), ensure_ascii=False, indent=2))
        elif args.queue:
            print(json.dumps(pending(cfg, task), ensure_ascii=False, indent=2))
        else:
            preview(cfg, task, resume=args.resume, retry=args.retry, pause_after=args.pause_after)
    except (ValueError, KeyError, OSError) as error:
        sys.exit(str(error))
