#!/usr/bin/env python3
"""边界门禁：内核不得出现业务名词或具体能力 ID。

用法：
    python3 test/check_kernel_boundary.py [AIP_SRC_DIR]

默认扫描 repo/aip/src。core/ports/services 命中即失败；
app 只允许已登记的原有命中。
子仓库未检出时跳过并以 0 退出。
"""
from __future__ import annotations

import json
from collections import Counter
import re
import sys
from pathlib import Path

KERNEL_DIRS = ("core", "ports", "services")
APP_DIR = "app"

# 业务名词与具体能力 ID：出现在内核层即视为业务侵入。
FORBIDDEN = [
    r"\baiv\b", r"\baid\b", r"\baiu\b", r"\bwechat\b", r"\bxiaohongshu\b",
    r"\bbilibili\b", r"\bdouyin\b",
    r"script\.propose", r"storyboard\.plan", r"video\.render", r"publish\.submit",
    r"publish\.status", r"publish\.check", r"article\.adapt",
    r"公众号", r"分镜", r"口播", r"图文包", r"配音", r"字幕",
]

# 具体能力 ID：宿主不应按能力 ID 分支，出现在通用层即视为耦合。
CAPABILITY_IDS = [r'"aiv"', r'"aid"', r'"aiu"', r'"aik"', r"'aiv'", r"'aid'", r"'aiu'", r"'aik'"]

# 按能力 ID 分支的已知例外：只有发行仓库清单还需要按仓名列。
# 市场文案与操作登记已改为从能力清单生成（D7），不再有例外。
ID_ALLOWED = {
    "preflight.rs": "发行仓库清单",
}

APP_ALLOWED = {
    # D1-D8 台账中已登记的已知偏差命中位置，用于抑制重复待办噪音。
    "production.rs": "D1/D2",
    "script_review.rs": "D3",
    "publish.rs": "D4",
    "adapt.rs": "D5",
    "narration.rs": "D6",
    "recording.rs": "D6",
    "studio.rs": "D6",
    "operations.rs": "D7",
    "catalog.rs": "D7",
    "accounts.rs": "D8",
    "preflight.rs": "展示文案",
}


def scan(root: Path, rel: str, patterns: list[str]) -> list[tuple[str, int, str]]:
    """扫描命中。跳过注释行与 `#[cfg(test)]` 之后的单元测试代码。"""
    hits = []
    base = root / rel
    if not base.is_dir():
        return hits
    for path in sorted(base.rglob("*.rs")):
        in_test = False
        for lineno, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if "[cfg(test)]" in line:
                in_test = True
            if in_test or line.lstrip().startswith("//"):
                continue
            for pat in patterns:
                if re.search(pat, line):
                    # 路径一律用 POSIX 写法：基线里记的是 app/xxx.rs，
                    # Windows 上直接 str() 会写成 app\xxx.rs，比对时全被当成新增命中。
                    hits.append((path.relative_to(root).as_posix(), lineno, line.strip()[:110]))
                    break
    return hits


def main() -> int:
    default = Path(__file__).resolve().parents[1] / "repo" / "aip" / "src"
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else default
    if not root.is_dir():
        print(f"[skip] 未找到 AIP 源码目录 {root}，跳过边界门禁")
        return 0

    failed = 0
    print(f"[boundary] 扫描 {root}")
    packages = ("domain", "ports", "runtime", "capability", "autonomy")
    for d in (*KERNEL_DIRS, *(f"../crates/{name}/src" for name in packages)):
        if d.startswith("..") and not (root/d).exists():
            continue
        hits = scan(root, d, FORBIDDEN)
        if hits:
            failed += len(hits)
            print(f"[fail] {d}/ 出现业务侵入 {len(hits)} 处")
            for f, n, l in hits:
                print(f"       {f}:{n}: {l}")
        else:
            print(f"[ok] {d}/ 无业务名词与具体能力 ID")

    id_hits = scan(root, APP_DIR, CAPABILITY_IDS)
    app_hits = scan(root, APP_DIR, FORBIDDEN)
    baseline = Counter(json.loads(Path(__file__).with_name("builtin-boundary.json").read_text(encoding="utf-8")))
    added = Counter(f + " " + line for f, _, line in app_hits) - baseline
    for line in added:
        print(f"[fail] 新增宿主业务耦合 {line}")
    failed += sum(added.values())
    todo = [h for h in app_hits if APP_ALLOWED.get(Path(h[0]).name)]
    print(f"[info] app/ 命中 {len(app_hits)} 处，其中 {len(todo)} 处属已登记偏差（D1–D8），新增命中将阻塞")
    for f, n, l in app_hits:
        tag = APP_ALLOWED.get(Path(f).name, "未登记")
        print(f"       {f}:{n}: {l}  [{tag}]")

    id_violations = [h for h in id_hits if Path(h[0]).name not in ID_ALLOWED]
    id_known = [h for h in id_hits if Path(h[0]).name in ID_ALLOWED]
    print(f"[info] app/ 中按能力 ID 分支 {len(id_violations)} 处违规，{len(id_known)} 处属已登记偏差")
    for f, n, l in id_violations:
        print(f"       [violation] {f}:{n}: {l}")
    for f, n, l in id_known:
        print(f"       {f}:{n}: {l}  [{ID_ALLOWED[Path(f).name]}]")
    failed += len(id_violations)

    if failed:
        print(f"[boundary] 失败：内核 {failed} 处业务侵入")
        return 1
    print("[boundary] 通过：内核稳定、能力可插拔、业务零侵入的边界检查无违规")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
