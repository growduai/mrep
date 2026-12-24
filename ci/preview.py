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
    knowledge = child(content["root"], content["knowledge"])
    tool = child(cfg["repos"]["aik"], "tools/catalog.py")
    require(tool.is_file(), f"缺少 aik 目录读取器 {tool}")
    args = [sys.executable, "-I", str(tool), "--knowledge", str(knowledge),
            "--collection", task["collection"]]
    if "after" in task:
        require(isinstance(task["after"], str) and task["after"], "进度应为非空文档 ID")
        args.extend(["--after", task["after"]])
    process = subprocess.run(args, capture_output=True, encoding="utf-8")
    require(process.returncode == 0, process.stderr.strip())
    return json.loads(process.stdout)


def select(cfg, task):
    content = cfg["content"]
    rows = pending(cfg, task)
    require(rows, "合集已结束")
    row = rows[0]
    root = content["root"]
    knowledge = child(root, content["knowledge"])
    source = child(root, row["source"])
    docs = child(root, content["docs"])
    require(source.is_file() and source.is_relative_to(docs), "无效母稿")
    return row, source, docs, knowledge


def post_slug(rel):
    return rel.parent if rel.name == "index.md" else rel.with_suffix("")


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


def package(folder, root, ep, video, task, url, site_base):
    doc = task["document"]
    meta = read(ep / "publish.json")
    require(meta["episode"] == task["episode"] + "/" + task["variant"], "发布稿来源错误")
    write(folder / "publish" / (doc + ".json"), dict(
        document=doc, title=meta["title"], url=url, cover_at=meta["cover_at"],
        bilibili=meta["platforms"]["bilibili"]))
    refs = [dict(type=k, id=v) for k, v in [
        ("collection", task["collection"]),
        ("series", task["collection"] + "-" + task["series"]), ("document", doc)]]
    write(folder / "media/assets.json", {"schema_version": "1.0", "items": [
        dict(asset_id=doc, asset_type="video", source_refs=refs, review_status="draft")]})
    work = folder / "work" / task["collection"] / task["series"] / doc
    work.mkdir(parents=True)
    shutil.copy(ep / "storyboard.json", work / f"storyboard_{doc}.json")
    out = folder.parent / "bilibili"
    run(folder / "bilibili", folder.parent / "package.log", sys.executable,
        "-m", "bilibili.cli", "package", doc, "--video", video, "--out", out,
        "--outbox", folder / "preview-state", BLOG_ROOT=str(root), AIU_SITE_BASE=site_base, PYTHONPATH=str(folder))
    pack = out / doc
    require(url in (pack / "description.txt").read_text(), "发布包来源链接不符")
    require(digest(pack / "video.mp4") == digest(video), "错片")
    require(any(pack.glob("*.srt")) and (pack / "cover.jpg").stat().st_size, "缺字幕或封面")
    return pack


def verify(out):
    manifest = read(out / "manifest.json")
    validate_manifest(out, manifest)
    return manifest


def validate_manifest(out, manifest):
    require(bool(manifest.get("checksums")), "产物清单为空")
    if "schema_version" in manifest:
        require(manifest["schema_version"] == 1, "不支持的清单版本")
        require(manifest["adapter"] in ("hexo", "markdown"), "未知内容入口")
        stages = workflow.steps(manifest["adapter"], manifest["task"]["include_video"])
        require(stages == manifest["stages"], "任务阶段与清单不匹配")
        required = ["catalog.json", manifest["article"]]
        if "site" in stages:
            required.append(manifest["page"])
        if "video" in stages:
            require(manifest["script_review"] == "approved", "口播未确认")
            required.extend([manifest["video"], manifest["package"] + "/video.mp4"])
            require(all(manifest["checksums"].get(k) == manifest["digest"] for k in required[-2:]),
                    "视频包与成片不一致")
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


def check_review(ep, record, key, version):
    text = approved_text(ep, record, key, version)
    spoken = (ep / "narration.spoken.txt").read_text()
    require("".join(text.split()) == "".join(spoken.split()), "配音文本与确认稿不符")


def prepare(cfg, request):
    content = cfg["content"]
    row, source, docs, knowledge = select(cfg, request)
    task = dict(request, series=row["series"], document=row["id"])
    for name in ("collection", "series", "document", "variant"):
        require(re.fullmatch(r"[\w-]+", task[name]), name)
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
        adapter = content_input.resolve(content, docs, knowledge)
        context["adapter"] = adapter
        report["site"] = "不构建站点" if adapter.kind == "markdown" else "Hexo 输入布局匹配"
        require(adapter.kind == "hexo" or not video, "Markdown 入口暂支持图文，请关闭 include_video")
        require(type(task.get("sections")) is int and task["sections"] > 0, "图文任务需要正整数 sections")
        require(isinstance(row.get("permalink"), str) and row["permalink"].startswith("/")
                and not row["permalink"].startswith("//"), "缺少有效来源链接")
    except (OSError, ValueError, KeyError, yaml.YAMLError) as error:
        report.setdefault("site", str(error))
        errors.append(str(error))
    try:
        bound = bind_person(cfg, task.get("person"), video)
        context["cfg"] = bound
        task["person"] = bound["person"]["id"]
        report["person"] = "人物匹配"
    except (OSError, ValueError, KeyError) as error:
        report["person"] = str(error)
        errors.append(str(error))
    if not video:
        report.update(video="任务未启用视频", script_review="not_required")
    else:
        report.update(video="等待审校", script_review="pending")
        try:
            episodes = cfg["repos"]["aiv"] / "script/episodes"
            require(episodes.is_dir(), f"缺少视频资料目录 {episodes}")
            episode = find_episode(episodes, docs, source)
            task["episode"] = episode
            key = episode + "/" + task["variant"]
            ep = child(episodes, key)
            record = review_path(cfg, row["id"], task["variant"])
            report["review_record"] = str(record)
            require(read(ep / "contract.json")["episode"] == key, "契约不匹配")
            text = approved_text(ep, record, key, version)
            report.update(review="已确认", script_review="approved")
            spoken = ep / "narration.spoken.txt"
            require(spoken.is_file() and (ep / "narration.mp3").is_file(), "待配音或补齐配音文本")
            require("".join(text.split()) == "".join(spoken.read_text().split()), "配音文本与确认稿不符")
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


def build_hexo(cfg, task, row, slug, out, snapshot):
    root = cfg["content"]["root"]
    blog = out / "blog"
    stage(root, blog, "public", "db.json", "vip")
    (blog / "node_modules").symlink_to(cfg["dependencies"]["node"])
    run(blog, out / "site.log", sys.executable, "tools/sync-hexo.py")
    for mode in ("runtime", "pages"):
        run(blog, out / "site.log", sys.executable, "tools/build-knowledge.py", mode,
            "--catalog", str(snapshot))
    run(blog, out / "site.log", sys.executable, "tools/patch-theme.py")
    posts = blog / "source/_posts"
    post = posts / (str(slug) + ".md")
    body = post.read_text()
    require(row["title"] in body, "站点标题不匹配")
    # Only render the selected page, retaining the theme and assets.
    posts.rename(out / "all-posts")
    post.parent.mkdir(parents=True)
    post.write_text(body)
    run(blog, out / "site.log", "node_modules/.bin/hexo", "generate")
    page = child(blog / "public", row["permalink"].strip("/")) / "index.html"
    require(page.is_file() and task["collection"] in page.read_text(), "站点页面缺失")

    return page, body


def build_article(cfg, task, row, out, docs, knowledge, slug, body, url):
    aid = out / "aid"
    repos, model = cfg["repos"], cfg["person"]["model"]
    stage(repos["aid"], aid, "outbox", "build", "out")
    write(aid / "config.json", dict(docs=str(docs), knowledge=str(knowledge), model=str(model)))
    units = aid / "build/units"
    article = units / (str(slug) + ".md")
    article.parent.mkdir(parents=True)
    sections = re.split(r"(?m)(?=^## )", body)
    article.write_text("".join(sections[:1 + task["sections"]]).rstrip() + "\n")
    run(aid, out / "article.log", sys.executable, "-m", "platforms.toutiao.cli",
        "convert", "--posts-dir", units, "--source-url", url,
        "--packages-only", "--out-dir", out / "toutiao", str(slug))
    text = next((out / "toutiao").glob("*/article.txt"))
    require(row["permalink"].strip("/") in text.read_text(), "图文来源不符")

    return text


def preview(cfg, request):
    report, inputs = prepare(cfg, request)
    require(not report["blockers"], "；".join(report["blockers"]))
    cfg, task, row = inputs["cfg"], inputs["task"], inputs["row"]
    source, docs, knowledge = inputs["source"], inputs["docs"], inputs["knowledge"]
    adapter, version = inputs["adapter"], report["revision"]
    repos, content = cfg["repos"], cfg["content"]
    root, model = content["root"], cfg["person"]["model"]
    print(row["collection_title"], row["series_title"], row["title"], flush=True)
    identity = digest(model)
    site_base = adapter.site_base
    url = site_base + row["permalink"]
    base = child(child(cfg["outputs"]["root"], cfg["user"]["id"]), content["id"])
    require(not base.is_relative_to(root), "产物目录不能位于 blog 内")
    require(all(not base.is_relative_to(repo) for repo in repos.values()), "产物目录不能位于子仓内")
    base.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=base))
    print(out, flush=True)
    with workflow.Run(out, report) as run_state:
        aiv, aiu = out / "aiv", out / "aiu"
        run_state.start("catalog")
        snapshot = out / "catalog.json"
        catalog_tool = child(repos["aik"], "tools/catalog.py")
        snapshot.write_bytes(subprocess.check_output([
            sys.executable, "-I", str(catalog_tool), "--knowledge", str(knowledge),
            "--tree", "--root", str(root), "--docs", content["docs"]]))
        slug = post_slug(source.relative_to(docs))
        products = [snapshot]
        site = {}
        if adapter.kind == "hexo":
            run_state.start("site")
            page, body = build_hexo(cfg, task, row, slug, out, snapshot)
            products.append(page)
            site["page"] = str(page.relative_to(out))
        else:
            body = None

        run_state.start("article")
        if body is None:
            body = content_input.markdown(source, row)
        text = build_article(cfg, task, row, out, docs, knowledge, slug, body, url)
        require("正文超过" not in (out / "article.log").read_text(), "图文被截断，请减少 sections")
        products.extend(text.parent.glob("*"))
        media = {}
        if task.get("include_video", True):
            run_state.start("video")
            key, record = inputs["key"], inputs["record"]
            stage(repos["aiv"], aiv, "build", "out")
            ep = aiv / "script/episodes" / key
            check_review(ep, record, key, version)
            font = subprocess.check_output(
                [sys.executable, Path(__file__).with_name("font_check.py"), aiv / "video/pipeline",
                 ep, json.dumps(cfg["fonts"]["candidates"])],
                env={"PYTHONPATH": str(cfg["dependencies"]["python"]), "PATH": os.environ["PATH"],
                     "HOME": os.environ["HOME"]}, text=True).strip()
            require(font, "未找到可用字体")
            for action in ("validate", "brand", "render", "compose", "probe"):
                run(aiv, out / "video.log", sys.executable, "bin/aiv", "video", action, "--ep", key,
                    AIV_FONT_FAMILY=font, AIK_DOCS=str(docs), AIM_MODEL=str(model), PYTHONPATH=str(cfg["dependencies"]["python"]))
            video = aiv / "video/out" / (key + ".mp4")
            run_state.start("package")
            stage(repos["aiu"], aiu, "outbox", "out")
            pack = package(aiu, root, ep, video, task, url, site_base)
            link = pack / "video.mp4"
            if link.is_symlink():
                link.unlink()
                shutil.copyfile(video, link)
            products.extend([video, *pack.glob("*")])
            media = dict(font=font, package=str(pack.relative_to(out)),
                         video=str(video.relative_to(out)), digest=digest(video))
        run_state.start("verify")
        require(digest(source) == version and select(cfg, request)[0] == row, "运行期间母稿或知识树变化")
        require(identity == digest(model), "运行期间人物变化")
        checks = {str(f.relative_to(out)): digest(f) for f in products if f.is_file()}
        manifest = dict(schema_version=1, run_id=out.name, adapter=adapter.kind,
                        script_review=report["script_review"], stages=report["stages"], checksums=checks, **media, task=task, instance=content["id"], source=row["source"],
              source_revision=version, model_revision=digest(model), url=url,
              **site, article=str(text.with_suffix(".html").relative_to(out)),
              status="local_preview", review="pending")
        validate_manifest(out, manifest)
        workflow.save(out / "manifest.json", manifest)
        print(out / "manifest.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=CONFIG / "workspace.toml")
    parser.add_argument("--task", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true", help="只读检查选稿与审校状态")
    mode.add_argument("--verify", type=Path)
    mode.add_argument("--status", type=Path, help="读取指定运行目录的阶段记录")
    mode.add_argument("--queue", action="store_true", help="按制作顺序输出剩余文档 JSON")
    args = parser.parse_args()
    if args.status:
        print(json.dumps(read(args.status / "run.json"), ensure_ascii=False, indent=2))
        sys.exit(0)
    if args.verify:
        print(verify(args.verify.resolve())["status"])
        sys.exit(0)
    try:
        cfg = settings(args.config.resolve())
        task = load_task(cfg, args.task)
        if args.plan:
            print(json.dumps(plan(cfg, task), ensure_ascii=False, indent=2))
        elif args.queue:
            print(json.dumps(pending(cfg, task), ensure_ascii=False, indent=2))
        else:
            preview(cfg, task)
    except (ValueError, KeyError, FileNotFoundError) as error:
        sys.exit(str(error))
