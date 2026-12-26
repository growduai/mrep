"""Check native archives against release inputs without executing binaries."""
import hashlib
import json
import argparse
import tarfile
from pathlib import Path

from ci.native_package import ROOT, HOST, WINDOWS, VERSION, digest


def check(path):
    checksum = digest(path)
    if path.with_name(path.name + ".sha256").read_text() != f"{checksum}  {path.name}\n":
        raise ValueError("archive checksum")
    pins = json.loads((ROOT / "package/native.json").read_text())
    files = {"bin/aip", "README.md", "studio.md", "portrait.md"}
    with tarfile.open(path) as archive:
        root = path.name.removesuffix(".tar.gz")
        manifest = json.load(archive.extractfile(root + "/manifest.json"))
        edition, host = manifest["edition"], manifest["host"]
        if host not in (*HOST.values(), WINDOWS) or root != f"aip-{edition}-{VERSION}-{host}":
            raise ValueError("platform or filename")
        if host == WINDOWS and edition != "core":
            raise ValueError("windows only ships core")
        if edition == "core" and host == WINDOWS:
            pins = {"aip": pins["aip"], "aif": pins["aif"]}
            files = {"bin/aip.exe", "bin/aif.exe", "README.md", "aif.md", "studio.md", "portrait.md"}
        elif edition == "core":
            pins = {"aip": pins["aip"]}
        elif edition == "standard":
            for name in ("aik", "aiv"):
                files.update({f"extensions/{name}/capability.toml", f"extensions/{name}/bin/{name}"})
            files.update("extensions/aiv/bin/" + f for f in ("render.py", "subtitle.otf", "SOURCE.json"))
        else:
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
            if entry.isdir() and entry.name in dirs:
                continue
            if not entry.isfile() or entry.name not in allowed:
                raise ValueError("unexpected archive member")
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
    if len(packages) != len(got) or not required <= got or got - required - {("core", WINDOWS)}:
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
