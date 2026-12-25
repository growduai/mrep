"""Build pinned manual native packages and smoke test their extracted contents."""
import hashlib
import json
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
VERSION = "0.2.0-alpha.1"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def build(name, revision):
    repo = ROOT / "repo" / name
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()
    if git("rev-parse", "HEAD") != revision or git("status", "--porcelain"):
        raise ValueError(f"Unexpected revision or dirty tree: {name}")
    if tomllib.loads((repo / "Cargo.toml").read_text())["package"]["version"] != VERSION:
        raise ValueError(name)
    subprocess.run(["cargo", "build", "--release", "--locked", "--target-dir", TARGET],
                   cwd=repo, check=True)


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
        def core(*args):
            return subprocess.check_output([root / "bin/aip", "--workspace", ws, *args],
                                           cwd=tmp, env={"PATH": "", "HOME": tmp}, text=True)
        if core("--version").strip() != f"aip {VERSION}":
            raise ValueError("Unexpected binary version")
        core("workspace", "init", "--path", ws)
        core("person", "create", "--name", "Fixture", "--bio", "Demo")
        if edition == "standard":
            for component in ("aik", "aiv"):
                core("capability", "install", root / "extensions" / component)
                for perm in ("input.read", "output.write"):
                    core("capability", "grant", component, perm)
                core("capability", "enable", component)
        elif (root / "extensions").exists():
            raise ValueError("Unexpected extensions")


def package(edition, refs, host):
    name = f"aip-{edition}-{VERSION}-{host}"
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        root = Path(tmp) / name
        (root / "bin").mkdir(parents=True)
        shutil.copy2(TARGET / "release/aip", root / "bin/aip")
        shutil.copyfile(ROOT / "package/native-guide.md", root / "README.md")
        for guide in ("studio.md", "portrait.md"):
            shutil.copyfile(ROOT / "repo/aip/docs" / guide, root / guide)
        if edition == "standard":
            for component in ("aik", "aiv"):
                repo = ROOT / "repo" / component
                ext = root / "extensions" / component
                entry = ext / "bin" / component
                entry.parent.mkdir(parents=True)
                shutil.copy2(TARGET / "release" / component, entry)
                manifest = (repo / "capability.toml").read_text()
                (ext / "capability.toml").write_text(
                    manifest.rstrip() + f'\nsha256 = "{digest(entry)}"\ntarget_platform = "{host}"\n')
            fonts = ROOT / "repo/aiv/video/pipeline/assets/fonts"
            video = root / "extensions/aiv/bin"
            shutil.copyfile(ROOT / "repo/aiv/adapters/render.py", video / "render.py")
            shutil.copyfile(fonts / "AIVSansCJKSC-Regular.otf", video / "subtitle.otf")
            shutil.copyfile(fonts / "SOURCE.json", video / "SOURCE.json")
        files = {str(p.relative_to(root)): digest(p) for p in sorted(root.rglob("*")) if p.is_file()}
        (root / "manifest.json").write_text(json.dumps(dict(version=VERSION, channel="alpha",
            edition=edition, host=host, components=refs, files=files), indent=2) + "\n")
        archive = Path(tmp) / f"{name}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(root, arcname=name)
        verify(archive, name, edition)
        checksum = f"{digest(archive)}  {archive.name}\n"
        archive.replace(OUT / archive.name)
        (OUT / (archive.name + ".sha256")).write_text(checksum)
        print(checksum.strip())


if __name__ == "__main__":
    host = HOST[platform.system(), platform.machine()]
    OUT.mkdir(parents=True, exist_ok=True)
    refs = json.loads((ROOT / "package/native.json").read_text())
    for component in ("aip", "aik", "aiv"):
        build(component, refs[component])
    package("core", {"aip": refs["aip"]}, host)
    package("standard", refs, host)
