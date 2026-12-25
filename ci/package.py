"""为当前系统构建 mrep 运行包和独立手册。"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/packages"
TARGET = ROOT / "artifacts/package-target"
COMPONENTS = ("aip", "aik", "aiv")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args]).decode().strip()


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def selected(name, path):
    if "tests" in path.parts or "fixtures" in path.parts:
        return False
    rel = path.as_posix()
    if name == "mrep":
        return rel == "mrep" or (path.parent == Path("ci") and path.suffix == ".py"
                                 and path.stem not in {"package", "tts_probe"})
    if name == "aik":
        return (rel.startswith("tools/") and path.suffix == ".py") or rel.startswith("rules/") and path.suffix == ".json"
    if name == "aiv":
        return (rel in {"bin/aiv", "aiklink.py"} or rel.startswith("spec/") and path.suffix == ".md"
                or rel.startswith("video/pipeline/assets/fonts/") and path.suffix in {".otf", ".json", ".txt"}
                or rel.startswith(("aivkit/", "script/", "video/pipeline/pyv/", "publish/publishkit/",
                                   "platform/", "video/voice/scripts/")) and path.suffix == ".py"
                and not rel.startswith("script/episodes/")
                or rel.startswith("rules/") and path.suffix == ".json")
    return False


def snapshot():
    locked = json.loads((ROOT / "package/components.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        bundle = Path(tmp) / "runtime.tar.gz"
        with tarfile.open(bundle, "w:gz") as tar:
            for name in ("aik", "aiv"):
                repo = ROOT / "repo" / name
                if git(repo, "rev-parse", "HEAD") != locked[name] or git(repo, "diff", "--name-only", "HEAD"):
                    raise ValueError(name)
                for item in git(repo, "ls-files", "-z").split("\0"):
                    if selected(name, Path(item)):
                        source = repo / item
                        if source.is_symlink() or not source.is_file():
                            raise ValueError(item)
                        info = tar.gettarinfo(str(source), f"repo/{name}/{item}")
                        info.uid = info.gid = info.mtime = 0
                        info.uname = info.gname = ""
                        with source.open("rb") as f:
                            tar.addfile(info, f)
        shutil.copyfile(bundle, ROOT / "package/runtime.tar.gz")
        (ROOT / "package/runtime.json").write_text(json.dumps(dict(
            aik=locked["aik"], aiv=locked["aiv"], sha256=sha(bundle)), indent=2) + "\n")


def populate(folder, repos):
    for name in ("mrep", "aik", "aiv"):
        if name not in repos:
            continue
        repo = repos[name]
        base = folder if name == "mrep" else folder / "repo" / name
        for item in git(repo, "ls-files", "-z").split("\0"):
            rel = Path(item)
            if not selected(name, rel):
                continue
            src, dest = repo / rel, base / rel
            if src.is_symlink() or not src.resolve().is_relative_to(repo):
                raise ValueError(f"拒绝打包链接 {src}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dest)
    if "aik" not in repos:
        bundle = ROOT / "package/runtime.tar.gz"
        meta = json.loads((ROOT / "package/runtime.json").read_text())
        if sha(bundle) != meta["sha256"]:
            raise ValueError("组件快照校验失败")
        with tarfile.open(bundle) as tar:
            for member in tar:
                root, name, path = member.name.split("/", 2)
                if (not member.isfile() or root != "repo" or name not in ("aik", "aiv")
                        or ".." in Path(path).parts or not selected(name, Path(path))):
                    raise ValueError(member.name)
                tar.extract(member, folder, filter="data")
    (folder / "bin").mkdir()
    shutil.copy(TARGET / "release/aip", folder / "bin/aip")
    (folder / "config").mkdir()
    (folder / "config/workspace.toml").write_text("""[repos]
aik = "../repo/aik"
aiv = "../repo/aiv"
[digital_person]
cli = "../bin/aip"
[dependencies]
python = "../python"
[fonts]
candidates = ["PingFang SC", "Noto Sans CJK SC", "Heiti SC"]
""")
    (folder / "repo/aiv/video/config.toml").write_text("[assets.music]\ndir = 'music/tracks'\n")
    help_text = subprocess.check_output([folder / "bin/aip", "--help"], text=True)
    (folder / "README.md").write_text(
        "# AIP 命令指南\n\n在解压目录执行以下命令。已有工作区时跳过初始化。\n\n"
        "```bash\nexport AIP_WORKSPACE=\"$HOME/aip-demo\"\n"
        "./bin/aip workspace init --path \"$AIP_WORKSPACE\"\n"
        "./bin/aip person create --name Teacher --bio 讲师\n"
        "./bin/aip --help\n```\n\n## 本包命令\n\n```text\n" + help_text + "\n```\n",
        encoding="utf-8",
    )


def smoke(archive, tmp):
    with tarfile.open(archive) as tar:
        tar.extractall(tmp, filter="data")
    app = tmp / archive.name.removesuffix(".tar.gz")
    for rel, expected in json.loads((app / "manifest.json").read_text())["files"].items():
        if sha(app / rel) != expected:
            raise ValueError(rel)
    def run(*cmd):
        return subprocess.check_output(cmd, cwd=app, text=True)
    work = tmp / "example"
    run("./mrep", "init", work, "--user", "demo", "--collection", "math", "--series", "basic")
    prefix = ["./mrep", "--config", work / "workspace.toml"]
    if json.loads(run(*prefix, "status"))["stage"] != "done":
        raise ValueError("新工作区状态错误")
    source = tmp / "lesson.md"
    source.write_text("## 分数\n把一张纸平均分成两份，每份为二分之一。")
    person = json.loads(run(*prefix, "person", "create", "--name", "demo", "--bio", "示例",
                            "--source", source))
    run(*prefix, "person", "draft", "math", "basic", "half", person["source_id"], "--title", "分数")
    if json.loads(run(*prefix, "run"))["stage"] != "author_pending":
        raise ValueError("文档交接失败")
    run(sys.executable, "repo/aiv/bin/aiv", "help", "--json")


def build(channel, version, bundled=False):
    repos = {"mrep": ROOT, **{name: ROOT / "repo" / name for name in COMPONENTS}}
    if bundled:
        repos = {k: repos[k] for k in ("mrep", "aip")}
    commits = {name: git(repo, "rev-parse", "HEAD") for name, repo in repos.items()}
    if bundled:
        meta = json.loads((ROOT / "package/runtime.json").read_text())
        commits.update({k: meta[k] for k in ("aik", "aiv")})
    if channel == "release" and not re.fullmatch(r"v\d+\.\d+\.\d+(?:-[a-zA-Z0-9.-]+)?", version):
        raise ValueError("release 需要 vX.Y.Z 或预发布版本")
    if channel == "release":
        locked = json.loads((ROOT / "package/components.json").read_text())
        if locked != {k: commits[k] for k in COMPONENTS}:
            raise ValueError("发布组件与 components.json 不符")
    if channel == "manual":
        version = commits["mrep"][:12]
    if not re.fullmatch(r"[a-zA-Z0-9.-]+", version):
        raise ValueError("版本无效")
    for name, repo in repos.items():
        if git(repo, "diff", "--name-only", "HEAD"):
            raise ValueError(f"{name} 有未提交的跟踪文件变更")
    target = platform.system().lower() + "-" + platform.machine().lower()
    label = f"mrep-{channel}-{version}-{target}"
    OUT.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CARGO_ENCODED_RUSTFLAGS=f"--remap-path-prefix={Path.home()}=/build")
    subprocess.run(["cargo", "build", "--locked", "--release", "--bin", "aip",
                    "--target-dir", TARGET], cwd=repos["aip"], env=env, check=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        tmp = Path(tmp)
        app = tmp / label
        app.mkdir()
        populate(app, repos)
        files = {str(f.relative_to(app)): sha(f) for f in sorted(app.rglob("*")) if f.is_file()}
        if any(str(Path.home()).encode() in (app / name).read_bytes() for name in files):
            raise ValueError("包内存在本机用户目录")
        manifest = dict(channel=channel, version=version, target=target, commits=commits, files=files)
        (app / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
        archive = tmp / (label + ".tar.gz")
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(app, arcname=label)
        smoke(archive, tmp / "check")
        docs = tmp / f"mrep-manual-{version}-docs.tar.gz"
        with tarfile.open(docs, "w:gz") as tar:
            tar.add(app / "README.md", arcname="manual/README.md")
            tar.add(ROOT / "config/identity.example.json", arcname="manual/identity.example.json")
        with tarfile.open(docs) as tar:
            if tar.extractfile("manual/README.md").read() != (app / "README.md").read_bytes():
                raise ValueError("手册校验失败")
        output = OUT / channel / version / target
        output.mkdir(parents=True, exist_ok=True)
        checks = tmp / "SHA256SUMS"
        checks.write_text("".join(f"{sha(f)}  {f.name}\n" for f in (archive, docs)))
        for f in (archive, docs, checks):
            f.replace(output / f.name)
        print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channel", choices=("manual", "release", "snapshot"))
    parser.add_argument("--version", default="")
    parser.add_argument("--bundled", action="store_true")
    args = parser.parse_args()
    if args.channel == "snapshot":
        snapshot()
    else:
        build(args.channel, args.version, args.bundled)
