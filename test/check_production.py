"""Offline production wizard regression."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as folder:
    base = Path(folder)
    ws = base / "ws"
    aip_bin = Path(sys.argv[1]).resolve()
    aiv_bin = Path(sys.argv[2]).resolve()
    clip = Path(sys.argv[3]).resolve()
    font = Path(sys.argv[4]).resolve()

    def run(*args, fail=False):
        p = subprocess.run(
            [str(aip_bin), "--workspace", ws, "--json", *args],
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert bool(p.returncode) == fail, (args, p.stdout[-800:], p.stderr[-800:])
        if fail:
            return json.loads((p.stdout or p.stderr).strip())["error"]
        return json.loads(p.stdout)["data"]

    run("workspace", "init", "--path", ws)
    run("person", "create", "--name", "Teacher", "--bio", "fixture")
    run("presentation", "configure", "Teacher", "--channel", "voice",
        "--provider", "minimax-t2a", "--model", "fixture")
    cap = base / "aiv"
    (cap / "bin").mkdir(parents=True)
    (cap / "bin/aiv").write_bytes(aiv_bin.read_bytes())
    (cap / "bin/aiv").chmod(0o700)
    shutil.copy2(font, cap / "bin/subtitle.otf")
    shutil.copy2(Path(__file__).resolve().parent.parent / "repo/aiv/adapters/render.py",
                 cap / "bin/render.py")
    (cap / "capability.toml").write_text(
        'id = "aiv"\nversion = "test"\nprotocol = 1\nentry = "bin/aiv"\n'
        'operations = ["script.propose", "storyboard.plan", "video.render"]\n'
        'permissions = ["input.read", "output.write"]\n'
    )
    run("capability", "install", cap)
    run("capability", "grant", "aiv", "input.read")
    run("capability", "grant", "aiv", "output.write")
    run("capability", "enable", "aiv")
    subprocess.run([aip_bin, "--workspace", ws, "capability", "person", "Teacher", "load", "aiv"], check=True)

    source = base / "lesson.md"
    source.write_text("三角形有三条边。正方形有四条边。")
    result = run("production", "create", "--person", "Teacher", "--source", source,
                 "--title", "fixture", "--max-chars", "20")
    production = result["production_id"]
    task = result["script_task_id"]
    assert result["task_state"] == "ReviewRequired"
    script = run("task", "script-review", task)
    assert "正方形有四条边。" in script["body"]
    run("task", "accept", task, "--script-sha256", script["sha256"])
    duplicate = run("production", "create", "--person", "Teacher", "--source", source,
                    fail=True)
    assert duplicate["code"] == "E_CONFLICT"

    report = run("production", "doctor", "--person", "Teacher", production)
    assert report["aiv"]["ok"] and report["recording"]["ok"] is False
    wav = base / "recording.wav"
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
    assert status["storyboard_task"]["state"] == "Completed"
    assert status["render_task"] is None
    try:
        resumed = run("production", "resume", "--person", "Teacher", production,
                      "--subtitle-chars", "4")
    except Exception:
        print(run("production", "status", "--person", "Teacher", production))
        raise
    assert resumed["stage"] == "review"
    status = run("production", "status", "--person", "Teacher", production)
    assert status["render_task"]["state"] == "Completed"

    output = base / "final.mp4"
    exported = run("production", "export", "--person", "Teacher", production,
                   "--output", output)
    assert output.is_file()
    assert exported["sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_name",
        "-of", "json", str(output),
    ]))["streams"]
    assert sorted(s["codec_name"] for s in streams) == ["aac", "h264"]
    run("person", "create", "--name", "Other", "--bio", "fixture")
    error = run("production", "status", "--person", "Other", production, fail=True)
    assert error["code"] == "E_USAGE"
    print("PASS: production create, review, recording, storyboard, render and export")
