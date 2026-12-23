"""Offline blog → Toutiao and aiv → Bilibili integration run."""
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

CONFIG = Path(__file__).resolve().parents[1] / "config"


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


def settings(path):
    cfg = tomllib.loads(path.read_text())
    local = path.with_name("local.toml")
    if local.exists():
        for group, values in tomllib.loads(local.read_text()).items():
            require(group in cfg and values.keys() <= cfg[group].keys(), f"未知配置 {group}")
            cfg[group].update(values)
    for group, values in cfg.items():
        for key, value in values.items():
            if group == "fonts" or group == "content" and key != "root":
                continue
            values[key] = (path.parent / value).resolve()
    return cfg


def catalog(content, cid):
    base = child(content["root"], content["knowledge"]) / "content"
    index = read(base / "collections.json")["items"]
    links = [item for item in index if item["id"] == cid]
    require(len(links) == 1, f"合集 {cid} 缺失或重复")
    collection = read(child(base, links[0]["file"]))
    require(collection["id"] == cid, "合集归属错误")
    order = collection["series_order"]
    require(order and len(set(order)) == len(order), "系列为空或重复")
    rows = []
    seen = set()
    for sid in order:
        name = f"{cid}-{sid}.json"
        series = read(child(base / "series", name))
        group = read(child(base / "documents", name))
        require(series["id"] == group["series_id"] == sid and
                series["collection_id"] == group["collection_id"] == cid,
                f"系列或文档归属错误 {name}")
        items = group["items"]
        ranks = [row.get("order") for row in items]
        require(all(type(n) is int for n in ranks) and len(set(ranks)) == len(items),
                f"文档 order 缺失或重复 {name}")
        for row in sorted(items, key=lambda item: item["order"]):
            require(row["id"] not in seen, f"文档 ID 重复 {row['id']}")
            seen.add(row["id"])
            rows.append(dict(row, series=sid, series_title=series["title"],
                             collection=cid, collection_title=collection["title"]))
    return rows


def pending(content, task):
    require(not {"series", "document", "episode"}.intersection(task),
            "请移除固定系列、文档和视频路径，按合集顺序选稿")
    rows = catalog(content, task["collection"])
    if "after" in task:
        ids = [row["id"] for row in rows]
        require(task["after"] in ids, "上次完成的文档不在此合集")
        rows = rows[ids.index(task["after"]) + 1:]
    return rows


def select(content, task):
    rows = pending(content, task)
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


def package(folder, root, ep, video, task, url):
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
        "--outbox", folder / "preview-state", BLOG_ROOT=str(root), PYTHONPATH=str(folder))
    pack = out / doc
    require(url in (pack / "description.txt").read_text(), "发布包来源链接不符")
    require(digest(pack / "video.mp4") == digest(video), "错片")
    require(any(pack.glob("*.srt")) and (pack / "cover.jpg").stat().st_size, "缺字幕或封面")
    return pack


def verify(out):
    manifest = read(out / "manifest.json")
    for file, expected in manifest["checksums"].items():
        require(digest(child(out, file)) == expected, f"产物已变化 {file}")
    return manifest


def check_review(ep, record, key, version):
    script = ep / "口播稿.md"
    expected = {"episode": key, "source_revision": version, "script_revision": digest(script)}
    if not record.is_file():
        raise ValueError(f"等待人工确认口播稿 {script}，未启动视频制作。审校记录 {record} {expected}")
    approval = read(record)
    require(approval.get("decision") == "approved" and approval.get("reviewer", "").strip()
            and all(approval.get(k) == v for k, v in expected.items()), "口播未确认或版本已变，请重新审稿")
    parts = script.read_text().split("```")
    require(len(parts) >= 3 and parts[1].strip(), "口播正文为空")
    spoken = (ep / "narration.spoken.txt").read_text()
    require("".join(parts[1].split()) == "".join(spoken.split()), "配音文本与确认稿不符")


def preview(cfg, request):
    repos, content = cfg["repos"], cfg["content"]
    row, source, docs, knowledge = select(content, request)
    task = dict(request, series=row["series"], document=row["id"])
    print(row["collection_title"], row["series_title"], row["title"], flush=True)
    for k in ("collection", "series", "document", "variant"):
        require(re.fullmatch(r"[\w-]+", task[k]), k)
    root = content["root"]
    require(docs == root / "docs" and knowledge == root / "data/knowledge", "当前只支持 blog 布局")
    model = cfg["person"]["model"]
    require(read(model)["person"] == task["person"], "人物不匹配")
    episodes = repos["aiv"] / "script/episodes"
    episode = find_episode(episodes, docs, source)
    task["episode"] = episode
    original = child(episodes, episode)
    key = episode + "/" + task["variant"]
    require(read(original / task["variant"] / "contract.json")["episode"] == key, "契约不匹配")
    version = digest(source)
    record = child(CONFIG.parent / "review", f"{content['id']}/{task['document']}/{task['variant']}.json")
    check_review(original / task["variant"], record, key, version)
    identity = digest(model)
    url = yaml.safe_load((root / "_config.yml").read_text())["url"].rstrip("/") + row["permalink"]
    base = child(cfg["outputs"]["root"], content["id"])
    require(not base.is_relative_to(root), "产物目录不能位于 blog 内")
    require(all(not base.is_relative_to(repo) for repo in repos.values()), "产物目录不能位于子仓内")
    base.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=base))
    print(out, flush=True)
    blog, aid, aiv, aiu = [out / d for d in ("blog", "aid", "aiv", "aiu")]
    stage(root, blog, "public", "db.json", "vip")
    (blog / "node_modules").symlink_to(cfg["dependencies"]["node"])
    run(blog, out / "site.log", sys.executable, "tools/sync-hexo.py")
    run(blog, out / "site.log", sys.executable, "tools/patch-theme.py")
    slug = post_slug(source.relative_to(docs))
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
    stage(repos["aiu"], aiu, "outbox", "out")
    pack = package(aiu, root, ep, video, task, url)
    require(digest(source) == version and select(content, request)[0] == row, "运行期间母稿或知识树变化")
    require(identity == digest(model), "运行期间人物变化")
    require("正文超过" not in (out / "article.log").read_text(), "图文被截断，请减少 sections")
    link = pack / "video.mp4"
    if link.is_symlink():
        link.unlink()
        shutil.copyfile(video, link)
    products = [page, video, *text.parent.glob("*"), *pack.glob("*")]
    checks = {str(f.relative_to(out)): digest(f) for f in products if f.is_file()}
    write(out / "manifest.json", dict(checksums=checks, font=font, task=task, instance=content["id"], source=row["source"],
          source_revision=version, model_revision=digest(model), url=url,
          page=str(page.relative_to(out)), article=str(text.with_suffix(".html").relative_to(out)),
          package=str(pack.relative_to(out)), video=str(video.relative_to(out)),
          digest=digest(video), status="local_preview", review="pending"))
    verify(out)
    print(out / "manifest.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=CONFIG / "workspace.toml")
    parser.add_argument("--task", type=Path, default=CONFIG / "postgresql.toml")
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--queue", action="store_true", help="按制作顺序输出剩余文档 JSON")
    args = parser.parse_args()
    if args.verify:
        print(verify(args.verify.resolve())["status"])
        sys.exit(0)
    try:
        cfg = settings(args.config.resolve())
        task = tomllib.loads(args.task.read_text())
        if args.queue:
            print(json.dumps(pending(cfg["content"], task), ensure_ascii=False, indent=2))
        else:
            preview(cfg, task)
    except (ValueError, KeyError, FileNotFoundError) as error:
        sys.exit(str(error))
