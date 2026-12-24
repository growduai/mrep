"""Check native archives against release inputs without executing binaries."""
import hashlib
import json
import sys
import tarfile
from pathlib import Path

from ci.native_package import ROOT, HOST, VERSION, digest


def check(path):
    if path.with_name(path.name + ".sha256").read_text() != f"{digest(path)}  {path.name}\n":
        raise ValueError("archive checksum")
    pins = json.loads((ROOT / "package/native.json").read_text())
    files = {"bin/aip", "README.md"}
    with tarfile.open(path) as archive:
        root = path.name.removesuffix(".tar.gz")
        manifest = json.load(archive.extractfile(root + "/manifest.json"))
        edition, host = manifest["edition"], manifest["host"]
        if host not in HOST.values() or root != f"aip-{edition}-{VERSION}-{host}":
            raise ValueError("platform or filename")
        if edition == "core":
            pins = {"aip": pins["aip"]}
        elif edition == "standard":
            for name in ("aik", "aiv"):
                files.update({f"extensions/{name}/capability.toml", f"extensions/{name}/bin/{name}"})
            files.update("extensions/aiv/bin/" + f for f in ("render.py", "subtitle.otf", "SOURCE.json"))
        else:
            raise ValueError("edition")
        expected = {"version": VERSION, "channel": "manual", "edition": edition,
                    "host": host, "components": pins, "files": {}}
        allowed = {root + "/" + f for f in files | {"manifest.json"}}
        dirs = {str(p) for f in allowed for p in Path(f).parents if str(p) != "."}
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


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        check(Path(arg))
        print("Verified", Path(arg).name)
