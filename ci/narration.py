"""查看已审核的配音任务，或导入配套的本地录音和逐字稿。"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

if __package__:
    from . import preview as p
else:
    import preview as p


def narration(cfg, task, folder=None, revision=None):
    p.require(task.get("include_video", True), "当前任务未启用视频")
    report, inputs = p.prepare(cfg, task, voice_only=True)
    p.require(not report["blockers"], "；".join(report["blockers"]))
    job, cache = report["voice_job"], inputs["cache"]
    result = dict(job=job, episode=inputs["key"], text=inputs["narration"].strip(),
                  person=inputs["cfg"]["person"]["id"], imported=cache.exists())
    if folder is None:
        return result
    p.require(revision == job, "配音任务已变化，请重新核对")
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache.parent) as temp:
        stage = Path(temp)
        audio = stage / "narration.mp3"
        spoken = stage / "narration.spoken.txt"
        for path in (audio, spoken):
            shutil.copyfile(folder / path.name, path)
        p.require("".join(spoken.read_text().split()) == "".join(result["text"].split()),
                  "配音文本与确认稿不符")
        probe = subprocess.run(["ffprobe", "-v", "error", "-f", "mp3", "-select_streams", "a:0",
                                "-show_entries", "stream=codec_name,duration", "-of", "json", str(audio)],
                               capture_output=True, text=True)
        streams = json.loads(probe.stdout or "{}").get("streams", [])
        p.require(probe.returncode == 0 and streams and streams[0]["codec_name"] == "mp3"
                  and float(streams[0].get("duration", 0)) > 0, "无效的 MP3 配音")
        receipt = dict(job=job, audio=p.digest(audio))
        p.write(stage / "receipt.json", receipt)
        if cache.exists():
            p.require(p.read(cache / "receipt.json") == receipt and p.digest(cache / audio.name) == receipt["audio"],
                      "该任务已有其他录音，未覆盖")
        else:
            stage.rename(cache)
    return dict(result, imported=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=p.CONFIG / "workspace.toml")
    parser.add_argument("--task", type=Path)
    parser.add_argument("--folder", type=Path)
    parser.add_argument("--job")
    args = parser.parse_args()
    try:
        cfg = p.settings(args.config.resolve())
        print(json.dumps(narration(cfg, p.load_task(cfg, args.task), args.folder, args.job),
                         ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError) as error:
        sys.exit(str(error))
