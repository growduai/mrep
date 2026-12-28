"""Build pinned manual native packages and smoke test their extracted contents."""
import hashlib
import json
import os
import platform
import shutil
import subprocess
import tarfile
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "artifacts/package-target"
OUT = ROOT / "artifacts/native"
HOST = {("Darwin", "arm64"): "macos-aarch64", ("Linux", "x86_64"): "linux-x86_64"}
# Windows 目前只提供核心包：aip 与 aif。aik、aiv 尚未在 Windows 验收。
WINDOWS = "windows-x86_64"
VERSION = "0.2.0-alpha.2"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def binary(name):
    return name + (".exe" if platform.system() == "Windows" else "")


def git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()


RUST_COMPONENTS = ("aip", "aik", "aiv", "aif")
# Python 组件：复制源码目录，清单在打包时按平台生成入口。
# (整目录复制, 过滤复制的目录 -> 排除的子目录)
PYTHON_COMPONENTS = {
    "aid": (("adapter", "bin"), {"platforms/wechat": ("tests", "outbox", "out", "deploy", "docs", "tools", "__pycache__")}),
    "aiu": (("adapter", "capabilities", "bin"), {}),
}


DEV = os.environ.get("NATIVE_DEV") == "1"


def build(name, revision):
    repo = ROOT / "repo" / name
    if (git(repo, "rev-parse", "HEAD") != revision or git(repo, "status", "--porcelain")) and not DEV:
        raise ValueError(f"Unexpected revision or dirty tree: {name}")
    if name in PYTHON_COMPONENTS:
        return
    # 只有主程序的版本必须与发布版本一致；扩展各有自己的版本节奏。
    if name == "aip" and tomllib.loads((repo / "Cargo.toml").read_text())["package"]["version"] != VERSION:
        raise ValueError(name)
    subprocess.run(["cargo", "build", "--release", "--locked", "--target-dir", str(TARGET)],
                   cwd=repo, check=True)


def smoke_env(tmp):
    # 只保留系统启动所需变量，不继承用户 PATH，确保包内程序不依赖本机工具。
    if platform.system() == "Windows":
        keep = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC") if k in os.environ}
        keep["TEMP"] = keep["TMP"] = str(tmp)
        return keep
    return {"PATH": "", "HOME": str(tmp)}


def verify(archive, name, edition):
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(archive) as tar:
            if hasattr(tarfile, "data_filter"):
                tar.extractall(tmp, filter="data")
            else:
                # Early Python 3.11 lacks extraction filters. Only unpack regular
                # files under the expected root into this fresh directory.
                for member in tar:
                    path = Path(member.name)
                    if path.parts[:1] != (name,) or ".." in path.parts:
                        raise ValueError(member.name)
                    if member.isdir():
                        continue
                    if not member.isfile():
                        raise ValueError(member.name)
                    target = Path(tmp) / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with tar.extractfile(member) as src, target.open("xb") as dst:
                        shutil.copyfileobj(src, dst)
                    target.chmod(member.mode & 0o755)
        root = Path(tmp) / name
        manifest = json.loads((root / "manifest.json").read_text())
        for rel, expected in manifest["files"].items():
            if digest(root / rel) != expected:
                raise ValueError(rel)
        ws = Path(tmp) / "workspace"
        env = smoke_env(tmp)
        def run(tool, *args):
            return subprocess.check_output([root / "bin" / binary(tool), "--workspace", ws, *args],
                                           cwd=tmp, env=env, text=True, encoding="utf-8")
        if run("aip", "--version").strip() != f"aip {VERSION}":
            raise ValueError("Unexpected binary version")
        run("aip", "workspace", "init", "--path", ws)
        run("aip", "person", "create", "--name", "Fixture", "--bio", "Demo")
        if (root / "bin" / binary("aif")).exists():
            if run("aif", "--version").strip() != f"aif {VERSION}":
                raise ValueError("Unexpected aif version")
        if edition == "standard":
            for component in ("aik", "aiv", "aid", "aiu"):
                run("aip", "capability", "install", root / "extensions" / component)
                for perm in ("input.read", "output.write"):
                    run("aip", "capability", "grant", component, perm)
                run("aip", "capability", "enable", component)
        elif (root / "extensions").exists():
            raise ValueError("Unexpected extensions")


def package(edition, refs, host):
    name = f"aip-{edition}-{VERSION}-{host}" + ("-dev" if DEV else "")
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        root = Path(tmp) / name
        (root / "bin").mkdir(parents=True)
        shutil.copy2(TARGET / "release" / binary("aip"), root / "bin" / binary("aip"))
        shutil.copyfile(ROOT / "package/native-guide.md", root / "README.md")
        for guide in ("studio.md", "portrait.md"):
            shutil.copyfile(ROOT / "repo/aip/docs" / guide, root / guide)
        if "aif" in refs:
            shutil.copy2(TARGET / "release" / binary("aif"), root / "bin" / binary("aif"))
            shutil.copyfile(ROOT / "repo/aif/README.md", root / "aif.md")
        if host == "macos-aarch64" and "aif" in refs:
            launcher = root / "启动工作台.command"
            launcher.write_text('#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexport PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"\nexec ./bin/aif "$@"\n')
            launcher.chmod(0o755)
            shutil.copyfile(ROOT / "manual/aif.md", root / "工作台手册.md")
        if edition == "standard":
            for component in ("aik", "aiv"):
                repo = ROOT / "repo" / component
                ext = root / "extensions" / component
                entry_name = component + (".exe" if host == WINDOWS else "")
                entry = ext / "bin" / entry_name
                entry.parent.mkdir(parents=True)
                shutil.copy2(TARGET / "release" / binary(component), entry)
                manifest = (repo / "capability.toml").read_text(encoding="utf-8").rstrip()
                manifest = manifest.replace(f'entry = "bin/{component}"', f'entry = "bin/{entry_name}"')
                (ext / "capability.toml").write_text(
                    manifest + f'\nsha256 = "{digest(entry)}"\ntarget_platform = "{host}"\n', encoding="utf-8")
            fonts = ROOT / "repo/aiv/video/pipeline/assets/fonts"
            video = root / "extensions/aiv/bin"
            shutil.copyfile(ROOT / "repo/aiv/adapters/render.py", video / "render.py")
            shutil.copyfile(fonts / "AIVSansCJKSC-Regular.otf", video / "subtitle.otf")
            shutil.copyfile(fonts / "SOURCE.json", video / "SOURCE.json")
        if edition == "standard":
            for component, dirs in PYTHON_COMPONENTS.items():
                repo = ROOT / "repo" / component
                ext = root / "extensions" / component
                whole, filtered = dirs
                for folder in whole:
                    shutil.copytree(repo / folder, ext / folder, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                for folder, excluded in filtered.items():
                    for item in sorted((repo / folder).iterdir()):
                        if item.name in excluded or item.name == "__pycache__" or item.suffix == ".pyc":
                            continue
                        target = ext / folder / item.name
                        if item.is_dir():
                            shutil.copytree(item, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                        else:
                            target.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(item, target)

                entry_name = component + "-adapter" + (".cmd" if host == WINDOWS else "")
                entry = ext / "bin" / entry_name
                manifest = (repo / "capability.toml").read_text(encoding="utf-8").rstrip()
                manifest = manifest.replace(f"bin/{component}-adapter\n", f"bin/{entry_name}\n")
                manifest = manifest.replace(f'entry = "bin/{component}-adapter"', f'entry = "bin/{entry_name}"')
                (ext / "capability.toml").write_text(
                    manifest + f'\nsha256 = "{digest(entry)}"\ntarget_platform = "{host}"\n', encoding="utf-8")
        files = {str(p.relative_to(root)).replace(os.sep, "/"): digest(p)
                 for p in sorted(root.rglob("*")) if p.is_file()}
        meta = dict(version=VERSION, channel="alpha", edition=edition, host=host, components=refs, files=files)
        if DEV:
            # 本地开发包：允许脏工作树，清单标记 dev，正式清单校验会拒绝。
            meta["dev"] = True
        (root / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
        archive = Path(tmp) / f"{name}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(root, arcname=name)
        verify(archive, name, edition)
        checksum = f"{digest(archive)}  {archive.name}\n"
        archive.replace(OUT / archive.name)
        (OUT / (archive.name + ".sha256")).write_text(checksum)
        print(checksum.strip())


if __name__ == "__main__":
    host = HOST.get((platform.system(), platform.machine()))
    OUT.mkdir(parents=True, exist_ok=True)
    refs = json.loads((ROOT / "package/native.json").read_text())
    if DEV:
        refs = {key: git(ROOT / "repo" / key, "rev-parse", "HEAD") for key in refs}
    if host is None and platform.system() == "Windows" and platform.machine().lower() in ("amd64", "x86_64"):
        # Windows 标准包同时带 AIF：核心包是 aip + aif，标准包再加四个扩展。
        core = {"aip": refs["aip"], "aif": refs["aif"]}
        for component in ("aip", "aif", "aik", "aiv", "aid", "aiu"):
            build(component, refs[component])
        package("core", core, WINDOWS)
        package("standard", {**core, **{k: refs[k] for k in ("aik", "aiv", "aid", "aiu")}}, WINDOWS)
    else:
        core = ("aip", "aif") if host == "macos-aarch64" else ("aip",)
        components = core + ("aik", "aiv", "aid", "aiu")
        for component in components:
            build(component, refs[component])
        package("core", {k: refs[k] for k in core}, host)
        package("standard", {k: refs[k] for k in components}, host)
