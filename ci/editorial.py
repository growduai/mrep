"""Local editorial desk for an existing digital person. Never modifies source material."""
import hashlib
import json
import re
import subprocess
import tempfile
from collections import Counter
from functools import lru_cache
from pathlib import Path

from . import learn, workflow, workspace

CITE = re.compile(r"(?<![\w/])(?:src/)(?:[a-zA-Z0-9_-]+/)+[\w-]+\.[ch]:[1-9]\d{0,6}\b")
COMMIT = re.compile(r"(?i)\bcommit\s+`?([a-f0-9]{40})\b")


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def inventory(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("找不到博客 source-tracks 母稿目录")
    for path in sorted(root.rglob("*.md")):
        if path.is_symlink() or not path.is_file() or path.name == "_index.md":
            continue
        text = path.read_text(encoding="utf-8")
        body = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.S)
        if re.search(r"(?im)^draft:\s*true\s*$", text[:len(text)-len(body)]):
            continue
        title = re.search(r"(?m)^# (.+)$", body)
        rel = path.relative_to(root)
        style = learn.features(text)
        yield dict(path=rel.as_posix(), track=rel.parts[0], sha256=digest(text),
                   title=title[1].strip() if title else path.stem,
                   sections=len(style["headings"]), code_blocks=style["code_blocks"],
                   diagram="```mermaid" in text), text


def profile(cfg, root):
    articles = [info for info, _ in inventory(root)]
    if not articles:
        raise ValueError("未发现母稿")
    return dict(schema=3, person=cfg["person"]["id"], creator=cfg["creator"], articles=articles,
                tracks=dict(Counter(a["track"] for a in articles)),
                with_code=sum(a["code_blocks"] > 0 for a in articles),
                with_diagrams=sum(a["diagram"] for a in articles))


def dispatch(cfg, args):
    cfg = workspace.bind_person(cfg, media=True)
    root = cfg["content"]["root"] / cfg["content"]["docs"] / "source-tracks"
    out = cfg["outputs"]["root"] / "editorial" / cfg["person"]["id"]
    out.mkdir(parents=True, exist_ok=True)
    with workflow.exclusive(out):
        data = profile(cfg, root)
        if args.postgres:
            data["head"], data["queue"] = discover(root, data["articles"], args.postgres)
        key = digest(encode(data))
        dest = out / key
        files = {"profile.json": encode(data)}
        if args.postgres:
            files["review.md"] = review(data)
        if dest.exists():
            if any((dest / name).read_text() != text for name, text in files.items()):
                raise ValueError("已保存的档案与当前核查结果不一致")
        else:
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                folder = Path(tmp)
                for name, text in files.items():
                    (folder / name).write_text(text)
                folder.rename(dest)
        return dict(person=data["person"], articles=len(data["articles"]),
                    tracks=len(data["tracks"]), topics=len(data.get("queue", [])), directory=dest)


def git(repo, *args):
    proc = subprocess.run(["git", "--no-lazy-fetch", "-C", str(repo), *args],
                          capture_output=True, timeout=15)
    return proc.stdout.decode(errors="replace") if not proc.returncode else None


def discover(root, articles, repo):
    head = (git(repo, "rev-parse", "HEAD") or "").strip()
    if not head or "PostgreSQL" not in (git(repo, "show", head + ":configure.ac") or ""):
        raise ValueError("请指定本地 PostgreSQL Git 仓库")

    @lru_cache(maxsize=128)
    def lines(rev, path):
        source = git(repo, "show", f"{rev}:{path}")
        return source.splitlines() if source is not None else None

    tasks = []
    for article in articles:
        if article["track"] != "postgresql":
            continue
        text = (root / article["path"]).read_text()
        if digest(text) != article["sha256"]:
            raise ValueError("母稿已变化，请重新扫描")
        commits = set(COMMIT.findall(text))
        if len(commits) != 1:
            continue
        rev = next(iter(commits))
        if rev == head:
            continue
        evidence = []
        for ref in sorted(set(CITE.findall(text))):
            path, number = ref.split(":")
            i = int(number) - 1
            old, new = lines(rev, path), lines(head, path)
            if old is None or new is None or i >= len(old):
                evidence.append(dict(ref=ref, status="unresolved"))
                continue
            if i < len(new) and old[i] == new[i]:
                continue
            anchor = old[max(0, i-1):i+2]
            if i == 0 or len(anchor) < 3 or not old[i].strip():
                evidence.append(dict(ref=ref, status="review"))
                continue
            hits = [n for n, line in enumerate(new)
                    if n > 0 and line == old[i] and new[n-1:n+2] == anchor]
            if len(hits) == 1 and sum(old[n-1:n+2] == anchor for n in range(1,len(old))
                                      if old[n] == old[i]) == 1:
                evidence.append(dict(ref=ref, status="moved", line=hits[0]+1, snippet=old[i]))
            else:
                evidence.append(dict(ref=ref, status="review", snippet=old[i]))
        if evidence:
            tasks.append(dict(article=article, revision=rev, head=head, evidence=evidence,
                              moves=sum(e["status"] == "moved" for e in evidence)))
    return head, sorted(tasks, key=lambda t: (-t["moves"], -len(t["evidence"]), t["article"]["path"]))


def review(data):
    tasks = data["queue"]
    counts = Counter(e["status"] for t in tasks for e in t["evidence"])
    rows = [f"# {data['person']} 的 PostgreSQL 母稿复核计划", "",
            f"本地对照提交 `{data['head']}`。共 {len(tasks)} 篇候选，"
            f"{counts['moved']} 处可定位，{counts['review']} 处需核对上下文，"
            f"{counts['unresolved']} 处缺少可用源码或行号。", "",
            "保留按原版本写作的引用。若要升级文章，先确认版本范围，再检查调用路径、"
            "示例与实验结果。下表只比较源码位置，未验证技术结论。", ""]
    for n, task in enumerate(tasks, 1):
        article = task["article"]
        rows.extend([f"## {n}. {article['title']}", "",
                     f"母稿 `{article['path']}`，检出的提交 `{task['revision']}`。", "",
                     "| 原引用 | 本地对照 |", "|---|---|"])
        for entry in task["evidence"]:
            if entry["status"] == "moved":
                decision = f"候选第 {entry['line']} 行"
            elif entry["status"] == "review":
                decision = "需核对上下文"
            else:
                decision = "检查版本、路径与行号"
            rows.append(f"| `{entry['ref']}` | {decision} |")
        rows.extend(["", "- [ ] 确认保留原版或升级版本",
                     "- [ ] 复核关联结论，记录验证依据后再交编辑审核", ""])
    return "\n".join(rows)
