"""可选站点集成，独立于通用文档和视频生产。"""
import sys

if __package__:
    from .preview import child, require, run, stage
else:
    from preview import child, require, run, stage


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
