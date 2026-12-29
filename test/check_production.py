"""Offline production wizard regression —— 跑**真实**的 aiv 能力。

**为什么用真能力**：替身（自己写的假适配器）只能证明「宿主会调能力」，
证不了「口播 → 审核 → 录音 → 分镜 → 成片 → 导出这条链真的通」。
这里装的是仓库里那一份 aiv：清单是 `repo/aiv/capability.toml` 原文，
入口是原生适配器，渲染器与字幕字体也是仓库里那一份。

**两种形态都跑**：源码形态（直接装 `repo/aiv`，入口转交给
`target/release/aiv`）与发布形态（按出包脚本的布局摆一份，入口就是
原生适配器）。宿主看得见的差别只有入口在哪，其余必须一样——
所以两条都得过。

**曾经红了一周的原因**：这条回归把 `$AIV` 当成「aiv 的可执行文件」，
于是有人把**Python 入口**递了进去——那个入口说不了能力协议，
宿主只看得见「退出状态 1」。现在 `$AIV` 要么是 aiv 源码目录，
要么是**原生适配器**（替身当场就拒）。

跑法：

    python3 test/check_production.py "$AIP" "$AIV" "$CLIP" ["$FONT"]

`$AIP` 指向 aip 可执行文件，`$AIV` 指向 aiv 源码目录（`repo/aiv`）
或已编译的原生适配器，`$CLIP` 指向含音轨的测试 MP4，`$FONT` 可选
（字幕字体，默认用仓里那份）。
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aiv_capability import (  # noqa: E402 —— 路径要先摆好才 import 得到
    FONT,
    package_layout,
    render_deps,
    sources,
)

aip_bin = Path(sys.argv[1]).resolve()
aiv_root, aiv_adapter = sources(sys.argv[2])
clip = Path(sys.argv[3]).resolve()
font = Path(sys.argv[4]).resolve() if len(sys.argv) > 4 else FONT

#: 渲染要 PATH 上的 python3 装得下 Pillow 与 fontTools——先查，别等渲染时才炸。
render_deps()


def flow(label, capability, folder):
    """跑一遍完整制作流程并逐项核对。`capability` 是能力目录。"""
    ws = folder / f"ws-{label}"

    def run(*args, fail=False):
        p = subprocess.run(
            [str(aip_bin), "--workspace", ws, "--json", *args],
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert bool(p.returncode) == fail, (args, p.stdout[-800:], p.stderr[-800:])
        if fail:
            return json.loads((p.stdout or p.stderr).strip())["error"]
        return json.loads(p.stdout)["data"]

    run("workspace", "init", "--path", ws)
    run("person", "create", "--name", "Teacher", "--bio", "fixture")
    run("presentation", "configure", "Teacher", "--channel", "voice",
        "--provider", "minimax-t2a", "--model", "fixture")
    run("capability", "install", capability)
    run("capability", "grant", "aiv", "input.read")
    run("capability", "grant", "aiv", "output.write")
    run("capability", "enable", "aiv")
    subprocess.run([str(aip_bin), "--workspace", ws, "capability", "person",
                    "Teacher", "load", "aiv"], check=True)

    source = folder / f"lesson-{label}.md"
    source.write_text("三角形有三条边。正方形有四条边。")
    result = run("production", "create", "--person", "Teacher", "--source", source,
                 "--title", "fixture", "--max-chars", "20")
    production = result["production_id"]
    # 阶段由能力清单声明：这里按声明的阶段 id 找，别在测试里写死业务名。
    stages = {s["stage_id"]: s for s in result["stages"]}
    task = stages["script"]["task_id"]
    assert result["task_state"] == "ReviewRequired", result
    script = run("task", "script-review", task)
    assert "正方形有四条边。" in script["body"], script
    run("task", "accept", task, "--script-sha256", script["sha256"])
    duplicate = run("production", "create", "--person", "Teacher", "--source", source,
                    fail=True)
    assert duplicate["code"] == "E_CONFLICT", duplicate

    report = run("production", "doctor", "--person", "Teacher", production)
    assert report["provider"]["ok"], report
    assert report["provider"]["capability"] == "aiv", report
    # 录音还没导入：宿主要报「哪个阶段缺什么」，不能替能力方编。
    missing = [n["missing"] for n in report["needs"]]
    assert any(m["item"] == "recording" for group in missing for m in group), report
    wav = folder / f"recording-{label}.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", clip, "-vn", wav], check=True)
    run("task", "recording", task, "--person", "Teacher", "--input", wav,
        "--script-sha256", script["sha256"])

    try:
        resumed = run("production", "resume", "--person", "Teacher", production,
                      "--subtitle-chars", "4")
    except Exception:
        print(run("production", "status", "--person", "Teacher", production))
        raise
    assert resumed["stage"] == "render", resumed
    status = run("production", "status", "--person", "Teacher", production)
    got = {s["stage_id"]: s for s in status["production"]["stages"]}
    assert got["storyboard"]["state"] == "completed", status
    assert got["render"]["task_id"] is None, status
    try:
        resumed = run("production", "resume", "--person", "Teacher", production,
                      "--subtitle-chars", "4")
    except Exception:
        print(run("production", "status", "--person", "Teacher", production))
        raise
    # 最后一步跑完就是待交付：导出本身就是交付前的人工确认。
    assert resumed["stage"] == "render", resumed
    assert resumed["next_action"] == "export", resumed
    status = run("production", "status", "--person", "Teacher", production)
    got = {s["stage_id"]: s for s in status["production"]["stages"]}
    assert got["render"]["state"] == "completed", status

    output = folder / f"final-{label}.mp4"
    exported = run("production", "export", "--person", "Teacher", production,
                   "--output", output)
    assert output.is_file()
    assert exported["sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_name",
        "-of", "json", str(output),
    ]))["streams"]
    assert sorted(s["codec_name"] for s in streams) == ["aac", "h264"], streams
    run("person", "create", "--name", "Other", "--bio", "fixture")
    error = run("production", "status", "--person", "Other", production, fail=True)
    assert error["code"] == "E_USAGE", error
    print(f"PASS[{label}]: production create, review, recording, storyboard, render and export")


with tempfile.TemporaryDirectory() as folder:
    base = Path(folder)
    # 源码形态：装源码仓本身，入口转交给编译出来的适配器。
    flow("source", aiv_root, base)
    # 发布形态：按出包脚本的布局摆一份，入口就是原生适配器。
    flow("package", package_layout(aiv_root, aiv_adapter, base, font), base)
