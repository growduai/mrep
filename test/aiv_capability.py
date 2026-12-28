"""把 aiv 摆成宿主能装的能力目录——**仓库里真实的那一份**。

**为什么不用替身**：替身（自己写的假适配器）只能证明「宿主会调能力」，
证不了「口播 → 分镜 → 成片这条链真的通」。这里摆的是**真东西**：
清单是 `repo/aiv/capability.toml` 原文，入口是 `src/` 编译出来的原生
适配器，渲染器与字幕字体也是仓库里那一份。

**两种形态，摆法不同**：

| 形态 | 能力目录 | 入口 | 谁在用 |
| --- | --- | --- | --- |
| 源码形态 | `repo/aiv` 本身 | `bin/aiv`（转交给 `target/release/aiv`） | 直接装源码仓的人 |
| 发布形态 | 临时目录 | `bin/aiv` = 原生适配器，旁边摆 `render.py` 与 `subtitle.otf` | 出包脚本摆出来的目录 |

两种形态**同一份能力**：同一份清单、同一个适配器、同一份渲染器——
宿主看得见的差别只有入口在哪。所以两条回归都跑，两边都得过。
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

#: 工作台根（`test/` 的上一层）。
REPO_ROOT = Path(__file__).resolve().parent.parent

#: aiv 源码仓（清单、渲染器、字体都在这儿）。
AIV_ROOT = REPO_ROOT / "repo" / "aiv"

#: 仓里的字幕字体——发布形态由出包脚本摆在渲染器旁边。
FONT = AIV_ROOT / "video" / "pipeline" / "assets" / "fonts" / "AIVSansCJKSC-Regular.otf"

#: 原生可执行文件的头几个字节：ELF / PE / Mach-O。
_NATIVE_MAGIC = (
    b"\x7fELF",              # ELF（Linux）
    b"MZ",                   # PE（Windows）
    b"\xcf\xfa\xed\xfe",     # Mach-O 64 位小端
    b"\xce\xfa\xed\xfe",     # Mach-O 32 位小端
    b"\xca\xfe\xba\xbe",     # Mach-O 胖二进制
    b"\xfe\xed\xfa\xce",     # Mach-O 64 位大端
)


def native_executable(path: Path) -> bool:
    """这个文件是**原生可执行文件**吗（不是脚本）。

    **为什么查这个**：`$AIV` 一度被当成了「aiv 的可执行文件」，
    于是有人把 Python 入口递了进去——那个入口说不了能力协议，
    宿主只看得见「退出状态 1」。这里先把话说清楚。
    """
    try:
        head = path.read_bytes()[:4]
    except OSError:
        return False
    return any(head.startswith(magic) for magic in _NATIVE_MAGIC)


def adapter(aiv: Path) -> Path:
    """原生适配器（`cargo build --release` 的产物）。

    没编译就**现编**——依赖已经在本地缓存时很快；编不出来就把
    「怎么办」一起说出来，不留一句「退出状态 1」。
    """
    for profile in ("release", "debug"):
        for name in ("aiv.exe", "aiv"):
            path = aiv / "target" / profile / name
            if path.is_file():
                return path
    print(f"编译 aiv 原生适配器：cargo build --locked --release（{aiv}）")
    built = subprocess.run(["cargo", "build", "--locked", "--release"], cwd=aiv)
    if built.returncode != 0:
        raise SystemExit(
            f"编译 aiv 原生适配器失败：先在 {aiv} 跑 cargo build --locked --release"
        )
    for profile in ("release", "debug"):
        for name in ("aiv.exe", "aiv"):
            path = aiv / "target" / profile / name
            if path.is_file():
                return path
    raise SystemExit(f"编译完了却没找到适配器：{aiv}/target/release/aiv")


def sources(argument: str) -> tuple[Path, Path]:
    """`$AIV` 指的可能是**源码目录**，也可能是**原生适配器**。

    返回（源码目录, 原生适配器）。指目录时适配器在仓里找（或现编）；
    指文件时那必须**是原生适配器**——Python 入口说不了能力协议。
    """
    path = Path(argument).expanduser().resolve()
    if path.is_dir():
        return path, adapter(path)
    if not path.is_file():
        raise SystemExit(f"找不到 aiv：{path}")
    if not native_executable(path):
        raise SystemExit(
            f"$AIV 指向的不是原生适配器：{path}\n"
            "（那是 Python 入口，说不了能力协议——要么给 aiv 源码目录，"
            "要么给 cargo build 出来的原生适配器）"
        )
    return AIV_ROOT, path


def package_layout(aiv: Path, adapter_path: Path, folder: Path,
                   font: Path | None = None) -> Path:
    """按出包脚本的布局摆一份能力目录（**发布形态**）。

    入口是原生适配器，渲染器与字体摆在它旁边——出包脚本就摆成这样。
    清单用仓里那份原文（出包脚本还会补入口摘要与目标平台，那两项宿主
    都当**可选**的，不补也不影响这条链）。
    """
    root = folder / "aiv"
    (root / "bin").mkdir(parents=True, exist_ok=True)
    shutil.copy2(adapter_path, root / "bin" / "aiv")
    (root / "bin" / "aiv").chmod(0o700)
    shutil.copy2(aiv / "adapters" / "render.py", root / "bin" / "render.py")
    shutil.copy2(font or FONT, root / "bin" / "subtitle.otf")
    shutil.copy2(aiv / "capability.toml", root / "capability.toml")
    return root


def render_deps() -> None:
    """渲染要 **PATH 上的 `python3`** 装得下 Pillow 与 fontTools。

    适配器是自己 spawn `python3` 的——它看不见本脚本的解释器。
    先查一遍，别等渲染到一半才炸。
    """
    probe = subprocess.run(
        ["python3", "-c", "import PIL, fontTools"], capture_output=True, text=True
    )
    if probe.returncode == 0:
        return
    detail = (probe.stderr or probe.stdout).strip().splitlines()
    raise SystemExit(
        "渲染需要 PATH 上的 python3 装得下 Pillow 与 fontTools"
        f"（{detail[-1] if detail else '未知原因'}）\n"
        "    python3 -m pip install Pillow fontTools"
    )


if __name__ == "__main__":
    # 自检：`python3 test/aiv_capability.py repo/aiv` 打印这份能力在哪。
    root, binary = sources(sys.argv[1] if len(sys.argv) > 1 else str(AIV_ROOT))
    print(f"源码目录：{root}\n原生适配器：{binary}")
