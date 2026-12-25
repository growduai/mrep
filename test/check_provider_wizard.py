"""Offline checks for the public provider and studio wizard commands."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image

with tempfile.TemporaryDirectory() as folder:
    base = Path(folder)
    ws = base / "workspace"
    cli = [sys.argv[1], "--workspace", ws]
    secret = "private-test-value"
    env = dict(os.environ, WIZ_TEST=secret)

    def run(*args, fail=False, answers=None):
        p = subprocess.run(cli + ([] if answers is not None else ["--json"]) + list(args),
                           input=answers, capture_output=True, text=True, env=env, timeout=20)
        assert secret not in p.stdout + p.stderr
        assert bool(p.returncode) == fail, (args, p.stdout[-300:], p.stderr[-300:])
        if not fail and answers is None:
            return json.loads(p.stdout)["data"]

    def studio(*args, **kwargs):
        return run("presentation", "studio", "Guide", *args, **kwargs)

    run("workspace", "init", "--path", ws)
    run("person", "create", "--name", "Guide", "--bio", "example")
    assert studio("doctor")["next"] == "voice"
    run("provider", "add", answers="text\nmock\n\necho\n\n")
    assert run("provider", "test", "text")["ok"]
    run("provider", "add", "--id", "text", "--provider", "mock", "--model", "x", fail=True)
    provider = base / "local"
    provider.write_text("#!/bin/sh\ntouch '" + str(base / 'called') + "'\nexit 1\n")
    provider.chmod(0o700)
    for key in ["first", "second"]:
        run("provider", "add", "--id", key, "--provider", "offline", "--tts", "demo",
            "--image", "picture", "--video", "clip", "--command", provider,
            "--key-env", "WIZ_TEST", "--references", "portrait,brand,logo")
        if key == "first":
            report = studio("init", "--templates", "--voice-id", "v1")
            assert len(report["steps"]) == 6
            assert all(s["generation_configured"] for s in report["steps"])
            recipes = Path(report["directory"])
            original = (recipes / "voice.json").read_bytes()
    assert len(run("provider", "list")) == 3
    assert len(run("provider", "capabilities", "--channel", "image")) == 2
    assert run("provider", "test", "first")["check"] == "local_dependencies"
    studio("init", "--templates")
    assert original == (recipes / "voice.json").read_bytes()
    studio("init", answers="g\nsecond\n\nv1\n\n\n\nno\n")
    assert not (base / "called").exists()
    assert json.loads((recipes / "voice.json").read_text())["provider"] == "second"
    clip = Path(sys.argv[2]).resolve()
    wave = base / "sample.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", clip, "-vn", wave], check=True)
    pic = base / "pic.png"
    Image.new("RGB", (48, 48), "red").save(pic)
    brand = base / "brand.txt"
    brand.write_text("Example")
    studio("init", answers=f"i\nsecond\n\nv1\n\n\n\n{wave}\nno\n")
    assert not studio("status")["steps"]["voice"]["confirmed"]
    rest = "".join(f"i\nlocal\n\n{file}\nyes\n" for file in [pic, brand, pic, clip, clip])
    studio("init", answers="p\nyes\n" + rest + "initial\n")
    report = studio("doctor")
    assert report["saved"] and report["next"] is None
    assert run("presentation", "identity", "Guide")["brand"] == "Example"
    studio("init","--from","logo",answers="a\nno\n")
    result = studio("status")["steps"]
    assert result["logo"]["processing"]["operation"] == "avatar"
    assert result["logo"]["sources"]["portrait"] == result["portrait"]["hash"]
    assert not result["logo"]["confirmed"] and not result["intro"]["confirmed"]
    studio("init", "--from", "voice", answers=f"i\nfirst\n\nv2\n\n\n\n{wave}\nyes\nq\n")
    assert studio("doctor")["next"] == "portrait"
    assert run("presentation", "identity", "Guide")["voice"]["provider"] == "second"
    assert not (base / "called").exists()
    print("PASS: provider selection, credential masking, templates, pause, resume, save and isolation")
