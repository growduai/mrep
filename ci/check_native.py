"""Check native archives against release inputs without executing binaries."""
import hashlib
import json
import argparse
import tarfile
from pathlib import Path

from ci.native_package import ROOT, HOST, WINDOWS, VERSION, digest, package_members


def check(path):
    checksum = digest(path)
    # 比字节而不是比文本：文本模式会把 CRLF 归一化成 LF，
    # 于是 Windows 上写出的校验文件即使带 \r 也照样通过——用户拿它跑 sha256sum -c 却在 Unix 上失败。
    if path.with_name(path.name + ".sha256").read_bytes() != f"{checksum}  {path.name}\n".encode("utf-8"):
        raise ValueError("archive checksum")
    all_pins = json.loads((ROOT / "package/native.json").read_text())
    # Python 组件按目录整体放行（目录条目与源码文件），文件摘要仍逐个写入清单核对。
    prefixes: set[str] = set()
    with tarfile.open(path) as archive:
        root = path.name.removesuffix(".tar.gz")
        manifest = json.load(archive.extractfile(root + "/manifest.json"))
        edition, host = manifest["edition"], manifest["host"]
        if manifest.get("dev"):
            raise ValueError("development package is not a release artifact")
        if host not in (*HOST.values(), WINDOWS) or root != f"aip-{edition}-{VERSION}-{host}":
            raise ValueError("platform or filename")

        # 成员与组件清单来自打包器的同一份定义：校验器不再单列一份，免得两边互相否定。
        files, components = package_members(edition, host)
        pins = {k: all_pins[k] for k in components}
        if edition == "standard":
            prefixes = {root + "/extensions/aid/", root + "/extensions/aiu/"}
        elif edition != "core":
            raise ValueError("edition")
        expected = {"version": VERSION, "channel": "alpha", "edition": edition,
                    "host": host, "components": pins, "files": {}}
        allowed = {root + "/" + f for f in files | {"manifest.json"}}
        # 按 "/" 切分，避免 Windows 上 Path 产生反斜杠。
        dirs = {"/".join(f.split("/")[:i]) for f in allowed for i in range(1, len(f.split("/")))}
        seen = set()
        for entry in archive:
            if entry.name in seen:
                raise ValueError("duplicate entry")
            seen.add(entry.name)
            if entry.isdir() and (entry.name in dirs or any(entry.name.startswith(p) for p in prefixes) or any(entry.name + "/" == p for p in prefixes)):
                continue
            under_prefix = any(entry.name.startswith(p) for p in prefixes) and "__pycache__" not in entry.name
            if not entry.isfile() or (entry.name not in allowed and not under_prefix):
                raise ValueError(f"unexpected archive member: {entry.name}")
            rel = entry.name[len(root)+1:]
            if rel != "manifest.json":
                with archive.extractfile(entry) as stream:
                    expected["files"][rel] = hashlib.file_digest(stream, "sha256").hexdigest()
        if not allowed <= seen or manifest != expected:
            raise ValueError("incomplete or inconsistent manifest")


    return {"name": path.name, "sha256": checksum, "edition": edition, "host": host}


def inventory(paths):
    packages = [check(path) for path in paths]
    required = {(edition, host) for edition in ("core", "standard") for host in HOST.values()}
    got = {(p["edition"], p["host"]) for p in packages}
    windows_ok = got.isdisjoint({(e, WINDOWS) for e in ("core", "standard")}) or ("core", WINDOWS) in got
    if len(packages) != len(got) or not required <= got or got - required - {("core", WINDOWS), ("standard", WINDOWS)} or not windows_ok:
        raise ValueError("expected core and standard per platform, optional windows core")
    return {"version": VERSION, "channel": "alpha",
            "components": json.loads((ROOT / "package/native.json").read_text()),
            "packages": sorted(packages, key=lambda p: p["name"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", action="store_true", help="require all platforms and emit JSON")
    parser.add_argument("archives", type=Path, nargs="+")
    args = parser.parse_args()
    if args.inventory:
        print(json.dumps(inventory(args.archives), indent=2))
    else:
        for path in args.archives:
            check(path)
            print("Verified", path.name)
