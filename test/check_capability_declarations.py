"""能力清单的流水线声明自检：能力方声明的流程要和清单自洽。

**为什么**：流水线 `[pipelines]` 由能力方描述，宿主只按 `operations` 校验阶段引用。
能力方漏声明、阶段引用不存在的操作、或流水线的审核门与 `operation_specs` 打架时，
宿主不会发现——流程会在半路断掉，而门禁本该在入库前就拦住。
"""
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAPABILITIES = ("aiv", "aid", "aiu", "aik")
IDENTIFIER = re.compile(r"^[a-z0-9_-]+$")


def check(name):
    path = ROOT / "repo" / name / "capability.toml"
    if not path.is_file():
        print(f"[skip] {name} 未检出，跳过流水线自检")
        return
    manifest = tomllib.loads(path.read_text(encoding="utf-8"))
    operations = manifest.get("operations") or []
    specs = manifest.get("operation_specs") or {}
    pipelines = manifest.get("pipelines") or {}
    if not pipelines:
        raise AssertionError(f"{name}: 未声明 pipelines")
    covered = []
    for pipeline_name, pipeline in pipelines.items():
        if not IDENTIFIER.match(pipeline_name):
            raise AssertionError(f"{name}: 流水线名非法：{pipeline_name}")
        stages = pipeline.get("stages") or []
        if not stages:
            raise AssertionError(f"{name}: 流水线 {pipeline_name} 没有阶段")
        seen = set()
        for stage in stages:
            stage_id = stage.get("id", "")
            operation = stage.get("operation", "")
            if not IDENTIFIER.match(stage_id):
                raise AssertionError(f"{name}: 流水线 {pipeline_name} 的阶段名非法：{stage_id}")
            if stage_id in seen:
                raise AssertionError(f"{name}: 流水线 {pipeline_name} 的阶段名重复：{stage_id}")
            seen.add(stage_id)
            if operation not in operations:
                raise AssertionError(
                    f"{name}: 流水线 {pipeline_name} 的阶段 {stage_id} 引用了未声明的操作 {operation}"
                )
            covered.append(operation)
            declared = bool((specs.get(operation) or {}).get("review", False))
            if declared != bool(stage.get("review", False)):
                raise AssertionError(
                    f"{name}: 流水线 {pipeline_name} 的阶段 {stage_id} 的审核门与 {operation} 的声明不一致"
                )
    for operation in operations:
        if operation not in covered:
            raise AssertionError(f"{name}: 操作 {operation} 没有出现在任何流水线阶段里")
    print(f"PASS: {name} 声明了 {len(pipelines)} 条流水线")


def main():
    for name in CAPABILITIES:
        check(name)
    print("能力清单的流水线声明自检通过")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1)
