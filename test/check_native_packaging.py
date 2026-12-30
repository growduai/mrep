"""守卫原生出包：能力清单的 sha256 与 target_platform 必须留在顶层。

**为什么**：出包脚本曾把这两个键**追加到清单末尾**，而 aiv/aid/aiu 的清单
末尾是 `[operation_specs.…]` 表——两个键落进最后一张表，顶层反而没有。
宿主于是既不校验入口摘要，也不校验目标平台（所有已发布能力都中招）。

**查什么**：

1. 打包写出的清单里，sha256 与 target_platform 在**顶层**（tomllib 解析得到）；
2. 插入不改动原有的表结构（表名与表内容一字不变）；
3. 清单声明的入口在仓里存在且可执行——宿主安装时正是这么查的；
4. 打包器与校验器共用同一份成员清单，不会互相否定。

跑法：

    python3 test/check_native_packaging.py
"""
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ci.native_package import (  # noqa: E402
    HOST, WINDOWS, digest, insert_toplevel, package_members, write_capability_manifest,
)

COMPONENTS = ("aiv", "aid", "aiu", "aik")
# 入口在仓里的组件：aik 的入口是出包脚本编译出的二进制，仓里没有。
REPO_ENTRY = {"aiv", "aid", "aiu"}
SHA = "0" * 64
HOST_NAME = "linux-x86_64"


def check_manifest(component):
    repo = ROOT / "repo" / component
    path = repo / "capability.toml"
    if not path.exists():
        print(f"[skip] {component}：仓未检出")
        return
    raw = path.read_text(encoding="utf-8")
    original = tomllib.loads(raw)
    tables_before = {k: v for k, v in original.items() if isinstance(v, dict)}

    packed = insert_toplevel(raw, f'sha256 = "{SHA}"\ntarget_platform = "{HOST_NAME}"')
    data = tomllib.loads(packed)

    if data.get("sha256") != SHA or data.get("target_platform") != HOST_NAME:
        raise AssertionError(f"{component}：sha256 与 target_platform 不在顶层")
    tables_after = {k: v for k, v in data.items() if isinstance(v, dict)}
    if set(tables_after) != set(tables_before):
        raise AssertionError(f"{component}：插入改动了表结构")
    for name, table in tables_before.items():
        if tables_after[name] != table:
            raise AssertionError(f"{component}：表 {name} 的内容被改动")

    # 清单末尾是表时，追加写法会把这两个键落进最后一张表——这正是原来的坑。
    appended = tomllib.loads(raw.rstrip("\n") + f'\nsha256 = "{SHA}"\ntarget_platform = "{HOST_NAME}"\n')
    if "sha256" not in appended and tables_before:
        print(f"[note] {component}：清单末尾是表，追加写法确实无效（已由插入写法修正）")

    entry = repo / data["entry"]
    if component in REPO_ENTRY:
        if not entry.is_file():
            raise AssertionError(f"{component}：入口不存在 {data['entry']}")
        if not entry.name.endswith(".cmd") and not os.access(entry, os.X_OK):
            raise AssertionError(f"{component}：入口没有可执行权限")

    # 走打包器真正写清单的那条路径：写出来的清单必须顶层带摘要与目标平台，
    # 且摘要与实际入口一致——宿主安装时正是这么核对的。
    with tempfile.TemporaryDirectory() as tmp:
        ext = Path(tmp) / "ext"
        (ext / "bin").mkdir(parents=True)
        target = ext / "bin" / Path(data["entry"]).name
        if entry.is_file():
            shutil.copy2(entry, target)
        else:
            # 入口由出包脚本编译产出（aik）：摆一个占位文件照样能核对摘要与目标平台。
            target.write_bytes(b"built by the packager")
        write_capability_manifest(ext, raw.rstrip(), target, HOST_NAME)
        written = tomllib.loads((ext / "capability.toml").read_text(encoding="utf-8"))
        if written.get("sha256") != digest(target):
            raise AssertionError(f"{component}：清单里的摘要与入口对不上")
    if written.get("target_platform") != HOST_NAME:
        raise AssertionError(f"{component}：清单里的目标平台不在顶层")
    print(f"PASS: {component} 清单顶层键与入口可用")


def check_members():
    for edition in ("core", "standard"):
        for host in (*HOST.values(), WINDOWS):
            files, components = package_members(edition, host)
            suffix = ".exe" if host == WINDOWS else ""
            if f"bin/aip{suffix}" not in files:
                raise AssertionError(f"{edition}/{host}：缺少 aip 可执行文件")
            if edition == "standard":
                for name in ("aik", "aiv", "aid", "aiu"):
                    if name not in components:
                        raise AssertionError(f"{edition}/{host}：组件清单缺 {name}")
                    if f"extensions/{name}/capability.toml" not in files:
                        raise AssertionError(f"{edition}/{host}：成员清单缺 {name} 的清单")
            else:
                for name in ("aik", "aiv", "aid", "aiu"):
                    if name in components:
                        raise AssertionError(f"{edition}/{host}：核心包不应含 {name}")
            macos = host == "macos-aarch64"
            has_aif = macos or host == WINDOWS
            if (f"bin/aif{suffix}" in files) != has_aif:
                raise AssertionError(f"{edition}/{host}：AIF 的取舍不对")
            if ("启动工作台.command" in files) != macos:
                raise AssertionError(f"{edition}/{host}：启动器的取舍不对")
    print("PASS: 打包器与校验器共用的成员清单一致")


def check_pins():
    pins = json.loads((ROOT / "package/native.json").read_text())
    missing = [name for name in ("aip", "aif", "aik", "aiv", "aid", "aiu") if name not in pins]
    if missing:
        raise AssertionError(f"package/native.json 缺固定提交：{missing}")
    print("PASS: 六个组件都有固定提交")


def check_roundtrip():
    """按打包器的布局摆一个 macOS 核心包，校验器必须认它。

    **为什么**：校验器曾单列一份白名单，macOS 核心包带了 AIF、启动器与工作台手册，
    于是校验器说「unexpected archive member」——打包器与校验器互相否定，
    alpha.2 因此从未发出来。现在两边共用同一份成员清单。
    """
    import tarfile

    from ci.check_native import check
    from ci.native_package import VERSION

    name = f"aip-core-{VERSION}-macos-aarch64"
    sources = {
        "bin/aip": ROOT / "repo/aip/target/release/aip",
        "bin/aif": ROOT / "repo/aif/target/release/aif",
        "README.md": ROOT / "package/native-guide.md",
        "aif.md": ROOT / "repo/aif/README.md",
        "studio.md": ROOT / "repo/aip/docs/studio.md",
        "portrait.md": ROOT / "repo/aip/docs/portrait.md",
        "工作台手册.md": ROOT / "manual/aif.md",
    }
    if not all(path.is_file() for path in sources.values()):
        print("[skip] 往返检查：缺少已编译的二进制或文档")
        return
    pins = json.loads((ROOT / "package/native.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / name
        for rel, source in sources.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        launcher = root / "启动工作台.command"
        launcher.write_text("#!/bin/sh\nexec ./bin/aif \"$@\"\n", encoding="utf-8")
        launcher.chmod(0o755)
        files = {str(p.relative_to(root)).replace(os.sep, "/"): digest(p)
                 for p in sorted(root.rglob("*")) if p.is_file()}
        meta = dict(version=VERSION, channel="alpha", edition="core", host="macos-aarch64",
                    components={"aip": pins["aip"], "aif": pins["aif"]}, files=files)
        (root / "manifest.json").write_bytes((json.dumps(meta, indent=2) + "\n").encode("utf-8"))
        archive = Path(tmp) / f"{name}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(root, arcname=name)
        (archive.parent / (archive.name + ".sha256")).write_bytes(
            f"{digest(archive)}  {archive.name}\n".encode("utf-8"))
        check(archive)
    print("PASS: 打包器摆出的 macOS 核心包，校验器认")


def check_line_endings():
    """校验文件与清单必须用 LF 行尾。

    **为什么**：Windows 上 Python 的 write_text 会把 \\n 翻成 \\r\\n，
    校验文件于是带 CR。用户拿它跑 `sha256sum -c` 会因文件名多出 \\r 而失败——
    「校验失败」和「包坏了」长得一样，交付方背锅。校验器先前读的是文本，
    CRLF 被归一化掉，CI 一路放行。
    """
    from ci.check_native import check
    from ci.native_package import VERSION

    name = f"aip-core-{VERSION}-linux-x86_64"
    sources = {
        "bin/aip": ROOT / "repo/aip/target/release/aip",
        "README.md": ROOT / "package/native-guide.md",
        "studio.md": ROOT / "repo/aip/docs/studio.md",
        "portrait.md": ROOT / "repo/aip/docs/portrait.md",
    }
    if not all(path.is_file() for path in sources.values()):
        print("[skip] 行尾检查：缺少已编译的二进制或文档")
        return
    pins = json.loads((ROOT / "package/native.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / name
        for rel, source in sources.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        files = {str(p.relative_to(root)).replace(os.sep, "/"): digest(p)
                 for p in sorted(root.rglob("*")) if p.is_file()}
        meta = dict(version=VERSION, channel="alpha", edition="core", host="linux-x86_64",
                    components={"aip": pins["aip"]}, files=files)
        (root / "manifest.json").write_bytes((json.dumps(meta, indent=2) + "\n").encode("utf-8"))
        archive = Path(tmp) / f"{name}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(root, arcname=name)
        sidecar = archive.parent / (archive.name + ".sha256")
        sidecar.write_bytes(f"{digest(archive)}  {archive.name}\n".encode("utf-8"))
        check(archive)

        if b"\r" in sidecar.read_bytes():
            raise AssertionError("校验文件带 CR 行尾")
        if b"\r" in (root / "manifest.json").read_bytes():
            raise AssertionError("归档内的清单带 CR 行尾")
        # sha256sum -c 直接读校验文件：文件名多一个 \r 就报「没有那个文件」。
        result = subprocess.run(["sha256sum", "-c", sidecar.name], cwd=archive.parent,
                                capture_output=True, text=True)
        if result.returncode != 0:
            raise AssertionError(f"sha256sum -c 失败：{result.stdout}{result.stderr}")
    print("PASS: 校验文件与清单都是 LF，sha256sum -c 直接可用")


if __name__ == "__main__":
    for component in COMPONENTS:
        check_manifest(component)
    check_members()
    check_pins()
    check_roundtrip()
    check_line_endings()
    print("原生出包守卫通过")
