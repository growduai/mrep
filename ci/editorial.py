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
    return dict(person=cfg["person"]["id"], creator=cfg["creator"], articles=articles,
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
        key = digest(encode(data))
        dest = out / key
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                folder = Path(tmp)
                (folder / "profile.json").write_text(encode(data))
                folder.rename(dest)
        return dict(person=data["person"], articles=len(data["articles"]),
                    tracks=len(data["tracks"]), directory=dest)
