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
    return dict(schema=2, person=cfg["person"]["id"], creator=cfg["creator"], articles=articles,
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
            data["queue"] = discover(root, data["articles"], args.postgres)
        key = digest(encode(data))
        dest = out / key
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                folder = Path(tmp)
                (folder / "profile.json").write_text(encode(data))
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
    return sorted(tasks, key=lambda t: (-t["moves"], -len(t["evidence"]), t["article"]["path"]))
