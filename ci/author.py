"""从工作区配置定位用户内容根，交给知识内核管理。"""
import argparse
import subprocess
import sys
from pathlib import Path

if __package__:
    from .workspace import CONFIG, settings
else:
    from workspace import CONFIG, settings


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--config", type=Path, default=CONFIG / "workspace.toml")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    cfg = settings(args.config)
    content = cfg["content"]
    root = content["root"]
    tool = cfg["repos"]["aik"] / "tools/author.py"
    if not tool.is_file():
        parser.error(f"未找到创作入口 {tool}")
    if not args.command or args.command == ["help"]:
        return subprocess.call([sys.executable, str(tool), "--help"])
    if (content.get("docs"), content.get("knowledge")) != ("docs", "data/knowledge"):
        parser.error("当前创作入口要求 docs 和 data/knowledge 目录")
    if any(root.is_relative_to(repo) for repo in cfg["repos"].values()):
        parser.error("用户内容根不能位于框架子仓内")
    if any(arg.startswith("--") and "--root".startswith(arg.partition("=")[0])
           for arg in args.command):
        parser.error("内容根由 content.root 指定")
    return subprocess.call([sys.executable, str(tool), "--root", str(root), *args.command])


if __name__ == "__main__":
    raise SystemExit(main())
