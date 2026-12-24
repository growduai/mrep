"""内容实例的输入约定。站点构建仅在 Hexo 模式下执行。"""
from dataclasses import dataclass
from urllib.parse import urlsplit

import yaml


@dataclass(frozen=True)
class ContentInput:
    kind: str
    site_base: str

    def source_url(self, row):
        link = row.get("permalink")
        if not link or not self.site_base:
            return ""
        if not isinstance(link, str) or not link.startswith("/") or link.startswith("//"):
            raise ValueError("无效来源链接")
        return self.site_base + link


def resolve(content, docs, knowledge):
    root = content["root"]
    kind = content.get("adapter", "hexo")
    base = content.get("site_base", "auto")
    if kind not in ("markdown", "hexo"):
        raise ValueError(f"未知内容适配器 {kind}")
    if base == "auto":
        config = root / "_config.yml"
        if kind != "hexo" or not config.is_file():
            return ContentInput(kind, "")
        base = yaml.safe_load(config.read_text(encoding="utf-8")).get("url", "")
        if not base:
            return ContentInput(kind, "")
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
