"""内容实例的输入约定。站点构建仅在 Hexo 模式下执行。"""
from dataclasses import dataclass
from urllib.parse import urlsplit

import yaml


@dataclass(frozen=True)
class ContentInput:
    kind: str
    site_base: str


def resolve(content, docs, knowledge):
    root = content["root"]
    kind = content.get("adapter", "hexo")
    base = content.get("site_base", "auto")
    if kind == "hexo":
        if docs != root / "docs" or knowledge != root / "data/knowledge":
            raise ValueError("Hexo 适配器要求 docs 和 data/knowledge 布局")
        if base == "auto":
            base = yaml.safe_load((root / "_config.yml").read_text(encoding="utf-8"))["url"]
    elif kind != "markdown":
        raise ValueError(f"未知内容适配器 {kind}")
    parsed = urlsplit(base)
    if (parsed.scheme not in {"https", "http"} or not parsed.hostname
            or parsed.username is not None or parsed.query or parsed.fragment):
        raise ValueError("请配置有效的 content.site_base 来源地址")
    return ContentInput(kind, base.rstrip("/"))


def markdown(source, row):
    text = source.read_text(encoding="utf-8-sig")
    metadata = {}
    if text.startswith("---\n"):
        header, delimiter, text = text[4:].partition("\n---\n")
        if not delimiter:
            raise ValueError("母稿元数据缺少结束标记")
        metadata = yaml.safe_load(header) or {}
    if not isinstance(metadata, dict) or metadata.get("title", row["title"]) != row["title"]:
        raise ValueError("母稿标题与目录不一致")
    metadata["title"] = row["title"]
    header = yaml.safe_dump(metadata, allow_unicode=True, sort_keys=False)
    return f"---\n{header}---\n{text}"
