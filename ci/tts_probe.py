"""锁定直连 MiniMax TTS 的模型——用参照旁白对拍，不靠猜。

**为什么需要它**：mcode-tools 的语音连接器不暴露 `model` 参数，所以它内部用
哪个模型是看不见的。直连 T2A v2 时必须自己填 `model`，填错不会报错——音色
静默变了，时长、画面、字幕照样对得上。所以换后端的第一件事是**实测候选模型**，
与参照旁白（连接器产物）用同一把尺子量，选出最贴的那个，再写回配置。

**尺子**是 AIP 内置的 `scripts/voice/measure_voice.py`（规范 §2.1 的排序公式）。
只认差值：参照与候选都用它量，看差多少。合成不是确定性的（同参数连合成三次，
时长 ±3.3 %、F0 ±0.69 半音），所以每个模型合成多条，**取最贴参照的那一条**。

用法：
  python3 ci/tts_probe.py --ref <参照旁白>.mp3
  python3 ci/tts_probe.py --ref <参照旁白>.mp3> --models speech-2.8-hd,speech-2.6-hd
  python3 ci/tts_probe.py --ref <参照旁白>.mp3> --lock        # 把选中的写回 tts.toml

参照旁白旁边的 `.spoken.txt` 就是送进引擎的那份文本；探针用同一份文本合成，
两边量的才是同一段话。

依赖与 `ci/preview.py` 相同（`PYTHONPATH` 指向工作区的 python 依赖目录），
另需 `scipy`——尺子用它解 Toeplitz 方程。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from workspace import CONFIG, settings, bind_person, voice_config  # noqa: E402

#: 直连 T2A v2 目前可选的模型。**顺序不代表推荐**，实测后才知道哪个对得上。
DEFAULT_MODELS = [
    "speech-2.8-hd", "speech-2.8-turbo",
    "speech-2.6-hd", "speech-2.6-turbo",
    "speech-02-hd", "speech-02-turbo",
    "speech-01-hd", "speech-01-turbo",
]

#: 锁定时的容差。合成本身有 ±0.69 半音 / ±3.3 % 时长的抖动，
#: 超出这个范围就不像「同一个模型」，宁可不锁。
TOLERANCE = {"f0_semitone": 1.0, "rate_pct": 4.0, "centroid_pct": 8.0}


def spoken_text(ref: Path, text_file: Path | None) -> str:
    path = text_file or ref.with_suffix(".spoken.txt")
    if not path.is_file():
        raise SystemExit(
            f"找不到送进引擎的那份文本：{path}\n"
            "用 --text-file 指一个，或把参照旁白旁边的 .spoken.txt 留着")
    return path.read_text(encoding="utf-8").strip()


def char_count(text: str) -> int:
    """字数口径与尺子一致：按字符数算（一个拉丁字母算一个字）。

    参照与候选用同一段文本、同一个数，所以这个口径只影响报告里的
    「字/秒」绝对值，不影响差值——而尺子只认差值。
    """
    return len(text)


def env_for(cfg: dict) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("AIV_TTS_")}
    env["AIV_TTS_CONFIG"] = str(voice_config(cfg))
    env["AIP_MODEL"] = str(cfg["person"]["model"])
    deps = cfg.get("dependencies", {}).get("python")
    if deps:
        env["PYTHONPATH"] = os.pathsep.join(
            [str(deps)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    return env


def model_emotion(cfg: dict) -> str:
    """情绪跟着人走——从人物模型读，探针里不写死。"""
    data = json.loads(Path(cfg["person"]["model"]).read_text(encoding="utf-8"))
    return str((data.get("voice") or {}).get("emotion", "neutral")).strip()


def synthesize(script: Path, text: str, out: Path, model: str, emotion: str,
               env: dict) -> tuple[bool, str]:
    proc = subprocess.run(
        [sys.executable, str(script), "--text", text, "--out", str(out),
         "--backend", "minimax-t2a", "--model", model, "--emotion", emotion],
        capture_output=True, text=True, env=env)
    if proc.returncode == 0 and out.is_file():
        return True, ""
    return False, (proc.stderr or proc.stdout).strip()[-400:]


def measure(ruler: Path, path: Path, chars: int, ref: Path, env: dict) -> dict:
    proc = subprocess.run(
        [sys.executable, str(ruler), "--path", str(path), "--chars", str(chars),
         "--ref", str(ref), "--ref-chars", str(chars), "--json"],
        capture_output=True, text=True, env=env)
    if proc.returncode != 0:
        raise SystemExit(f"量不了 {path}：\n{proc.stderr[-600:]}")
    return json.loads(proc.stdout)


def probe(cfg: dict, ref: Path, text: str, models: list[str], samples: int,
          outdir: Path, emotion: str) -> list[dict]:
    aiv = cfg["repos"]["aiv"]
    script = aiv / "video/voice/scripts/synthesize_narration.py"
    ruler = cfg["repos"]["aip"] / "workshop/scripts/voice/measure_voice.py"
    if not ruler.is_file():
        raise SystemExit(f"找不到尺子：{ruler}")
    env = env_for(cfg)
    chars = char_count(text)
    outdir.mkdir(parents=True, exist_ok=True)

    reference = measure(ruler, ref, chars, ref, env)["candidate"]
    print(f"参照 {ref.name}  时长 {reference['duration_s']:.2f}s  "
          f"F0 {reference['f0_median']:.1f}Hz  重心 {reference['centroid_hz']:.0f}Hz  "
          f"语速 {reference['speech_rate']:.2f} 字/秒（{chars} 字）")

    rows: list[dict] = []
    for model in models:
        for index in range(1, samples + 1):
            out = outdir / f"{model}-{index}.mp3"
            sent = emotion
            ok, error = synthesize(script, text, out, model, sent, env)
            if not ok:
                # 直连 API 的 emotion 枚举里没有 neutral，模型里那个值它多半不认。
                # 退一步不发这个字段（文档说省略时模型按文本自行推断）。
                # 不去猜错误文案，第一次失败就试，省得措辞变了就退不回来。
                first_error = error
                sent = ""
                ok, error = synthesize(script, text, out, model, sent, env)
                if not ok:
                    error = f"{first_error} ｜ 去掉 emotion 后仍失败：{error}"
            if not ok:
                print(f"  {model} #{index}  合成失败：{error}")
                rows.append({"model": model, "sample": index, "ok": False, "error": error})
                continue
            result = measure(ruler, out, chars, ref, env)
            candidate, deltas = result["candidate"], result["deltas"]
            rows.append({
                "model": model, "sample": index, "ok": True, "emotion": sent,
                "path": str(out), "score": result["score"], "deltas": deltas,
                "duration_s": candidate["duration_s"],
                "f0_median": candidate["f0_median"],
                "centroid_hz": candidate["centroid_hz"],
                "speech_rate": candidate["speech_rate"],
            })
            print(f"  {model} #{index}  分 {result['score']:6.2f}  "
                  f"ΔF0 {deltas['d_f0_semitone']:+.2f} 半音  "
                  f"Δ重心 {deltas['d_centroid_pct']:+.1f}%  "
                  f"Δ语速 {deltas['d_rate_pct']:+.1f}%  "
                  f"时长 {candidate['duration_s']:.2f}s"
                  + ("（未发 emotion）" if not sent else ""))
    return rows


def best_per_model(rows: list[dict]) -> list[dict]:
    """每个模型取最贴参照的那一条（合成有抖动，参数不是复现承诺）。"""
    picked: dict[str, dict] = {}
    for row in rows:
        if not row.get("ok"):
            continue
        current = picked.get(row["model"])
        if current is None or row["score"] < current["score"]:
            picked[row["model"]] = row
    return sorted(picked.values(), key=lambda row: row["score"])


def within_tolerance(row: dict) -> list[str]:
    deltas = row["deltas"]
    problems = []
    if abs(deltas["d_f0_semitone"]) > TOLERANCE["f0_semitone"]:
        problems.append(f"ΔF0 {deltas['d_f0_semitone']:+.2f} 半音")
    if abs(deltas["d_rate_pct"]) > TOLERANCE["rate_pct"]:
        problems.append(f"Δ语速 {deltas['d_rate_pct']:+.1f}%")
    if abs(deltas["d_centroid_pct"]) > TOLERANCE["centroid_pct"]:
        problems.append(f"Δ重心 {deltas['d_centroid_pct']:+.1f}%")
    return problems


def lock(tts_toml: Path, model: str, drop_emotion: str | None = None) -> None:
    """把选中的模型写回 `[minimax].model`——只动那一行。

    选中那条是靠「不发 emotion」才合成成功的，就把映射一并写进
    `[minimax.emotion_map]`——否则生产合成会拿模型里那个值去撞同一个错。
    """
    lines = tts_toml.read_text(encoding="utf-8").splitlines(keepends=True)
    section, done = "", False
    for index, line in enumerate(lines):
        header = re.match(r"\s*\[([^\]]+)\]", line)
        if header:
            section = header.group(1).strip()
            continue
        if section == "minimax" and re.match(r"\s*model\s*=", line):
            lines[index] = f'model = "{model}"\n'
            done = True
            break
    if not done:
        raise SystemExit(f"{tts_toml} 的 [minimax] 段里没有 model 这一行，没法写回")

    if drop_emotion:
        entry = f'{drop_emotion} = ""\n'
        for index, line in enumerate(lines):
            if re.match(r"\s*\[minimax\.emotion_map\]", line):
                lines.insert(index + 1, entry)
                break
        else:
            if not lines[-1].endswith("\n"):
                lines.append("\n")
            lines += ["\n", "[minimax.emotion_map]\n", entry]

    tts_toml.write_text("".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="实测候选 TTS 模型并锁定")
    parser.add_argument("--config", type=Path, default=CONFIG / "workspace.toml")
    parser.add_argument("--ref", type=Path, required=True,
                        help="参照旁白（连接器产物），探针与它对拍")
    parser.add_argument("--text-file", type=Path,
                        help="送进引擎的那份文本（默认取参照旁白旁边的 .spoken.txt）")
    parser.add_argument("--models", default=",".join(DEFAULT_MODELS))
    parser.add_argument("--samples", type=int, default=2)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--lock", action="store_true", help="把最贴的模型写回 tts.toml")
    parser.add_argument("--force", action="store_true", help="超出容差也锁")
    args = parser.parse_args()

    cfg = bind_person(settings(args.config.resolve()), media=True)
    ref = args.ref.expanduser().resolve()
    if not ref.is_file():
        raise SystemExit(f"参照旁白不存在：{ref}")
    text = spoken_text(ref, args.text_file)
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    outdir = args.out or (cfg["outputs"]["root"] / cfg["user"]["id"] / "tts-probe"
                          / time.strftime("%Y%m%d-%H%M%S"))

    emotion = model_emotion(cfg)
    rows = probe(cfg, ref, text, models, max(1, args.samples), outdir, emotion)
    ranked = best_per_model(rows)
    (outdir / "report.json").write_text(json.dumps(
        {"reference": str(ref), "text_file": str(args.text_file or ref.with_suffix(".spoken.txt")),
         "chars": char_count(text), "rows": rows, "ranked": ranked,
         "tolerance": TOLERANCE}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print()
    if not ranked:
        print("没有一条合成成功，没法选。")
        return 1
    print("按「最贴参照的那一条」排：")
    for row in ranked:
        print(f"  {row['model']:<20} 分 {row['score']:6.2f}  "
              f"ΔF0 {row['deltas']['d_f0_semitone']:+.2f}  "
              f"Δ重心 {row['deltas']['d_centroid_pct']:+.1f}%  "
              f"Δ语速 {row['deltas']['d_rate_pct']:+.1f}%")
    print(f"\n明细：{outdir / 'report.json'}")

    best = ranked[0]
    problems = within_tolerance(best)
    if problems:
        print(f"\n最贴的 {best['model']} 仍超出容差（{'、'.join(problems)}）——"
              "它多半不是连接器用的那个模型。")
    if args.lock:
        if problems and not args.force:
            print("不锁。要锁就加 --force，并先人工听一遍。")
            return 1
        tts_toml = voice_config(cfg)
        dropped = emotion if best["emotion"] == "" else None
        lock(tts_toml, best["model"], dropped)
        print(f"已写回 {tts_toml}：[minimax].model = \"{best['model']}\"")
        if dropped:
            print(f"  并写进 [minimax.emotion_map]：{dropped} = \"\""
                  "（这个模型不认模型里那个情绪值）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
