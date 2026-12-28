"""Offline regression for reviewed-script narration candidates."""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as folder:
    base = Path(folder)
    ws = base / "ws"
    aip_bin = sys.argv[1]
    clip = Path(sys.argv[2]).resolve()

    def run(*args, fail=False):
        p = subprocess.run(
            [aip_bin, "--workspace", ws, "--json", *args],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert bool(p.returncode) == fail, (args, p.stdout[-500:], p.stderr[-500:])
        if fail:
            print("expected failure:", args, repr(p.stdout), p.stderr)
            return json.loads((p.stdout or p.stderr).strip())["error"]
        return json.loads(p.stdout)["data"]

    def narration(*args, **kwargs):
        return run("narration", *args, **kwargs)

    run("workspace", "init", "--path", ws)
    run("person", "create", "--name", "Teacher", "--bio", "fixture")
    wav = base / "fixture.wav"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", clip, "-vn", wav], check=True
    )

    provider = base / "provider"
    provider.write_text(f"""#!/bin/sh
set -eu
request=$(cat "$3")
if ! printf '%s' "$request" | grep -q 'voice.generate'; then exit 9; fi
printf '%s' "$request" >> '{base / "calls.log"}'
cp '{wav}' "$5.wav"
printf '{{"schema_version":1,"ok":true,"data":{{"media_path":"%s","media_type":"audio/wav","provider_ref":"fixture"}}}}' "$5.wav" > "$5"
""")
    provider.chmod(0o700)
    cfg = ws / "config/models.json"
    cfg.write_text(json.dumps({"schema_version": 1, "media_providers": [{
        "id": "local", "provider": "offline", "scope": "external", "endpoint": "",
        "command": str(provider), "models": {"tts": "demo"},
    }]}))
    run("presentation", "configure", "Teacher", "--channel", "voice",
        "--provider", "local", "--model", "fixture")

    cap = base / "aiv"
    (cap / "bin").mkdir(parents=True)
    (cap / "bin/aiv").write_bytes(Path(sys.argv[3]).read_bytes())
    (cap / "bin/aiv").chmod(0o700)
    (cap / "capability.toml").write_text(
        'id = "aiv"\nversion = "test"\nprotocol = 1\nentry = "bin/aiv"\n'
        'operations = ["script.propose"]\npermissions = ["input.read", "output.write"]\n'
    )
    run("capability", "install", cap)
    run("capability", "grant", "aiv", "input.read")
    run("capability", "grant", "aiv", "output.write")
    run("capability", "enable", "aiv")
    subprocess.run([aip_bin, "--workspace", ws, "capability", "person", "Teacher", "load", "aiv"], check=True)

    doc = base / "doc.md"
    doc.write_text("三角形有三条边。")
    digest = hashlib.sha256(doc.read_bytes()).hexdigest()
    steps = base / "steps.json"
    steps.write_text(json.dumps([{
        "kind": "tool", "name": "aiv",
        "content": json.dumps({"operation": "script.propose", "inputs": [
            {"kind": "document", "path": "in/doc.md", "sha256": digest}],
            "output_dir": "out", "options": {"max_chars": 20}}),
    }, {"kind": "review"}, {"kind": "deliver"}]))
    task = run("task", "create", "--person", "Teacher", "--title", "fixture",
               "--goal", "test", "--steps", steps)["task_id"]
    step = run("task", "show", task)["steps"][0]["step_id"]
    run("task", "stage", task, step, "in/doc.md", doc)
    assert run("task", "run", task)["state"] == "ReviewRequired"
    script = run("task", "script-review", task)
    run("task", "accept", task, "--script-sha256", script["sha256"])

    error = narration("generate", "--person", "Teacher", "--task", task, fail=True)
    assert error["code"] == "E_REMOTE_SEND_NOT_ALLOWED"
    candidate = narration("generate", "--person", "Teacher", "--task", task,
                          "--allow-remote")["candidate_id"]
    assert candidate
    assert narration("list", "--person", "Teacher", "--task", task)["script_sha256"] == script["sha256"]
    assert narration("generate", "--person", "Teacher", "--task", task,
                     "--allow-remote")["replayed"]
    assert (base / "calls.log").read_text().count('"capability":"voice.generate"') == 1
    assert narration("show", "--person", "Teacher", "--task", task, candidate)["status"] == "pending"
    preview = base / "preview.wav"
    item = narration("preview", "--person", "Teacher", "--task", task, candidate,
                     "--output", preview)
    assert preview.read_bytes() == wav.read_bytes()
    assert item["sha256"] == hashlib.sha256(preview.read_bytes()).hexdigest()
    accepted = narration("accept", "--person", "Teacher", "--task", task, candidate)
    assert accepted["status"] == "accepted"
    recording = run("task", "recording", task, "--person", "Teacher")
    assert recording["recording_sha256"] == accepted["recording"]["recording_sha256"]

    second = narration("generate", "--person", "Teacher", "--task", task,
                       "--allow-remote", "--force")["candidate_id"]
    assert second != candidate
    calls = (base / "calls.log").read_text() if (base / "calls.log").exists() else ""
    assert calls.count('"capability":"voice.generate"') == 2, calls
    narration("reject", "--person", "Teacher", "--task", task, second,
              "--note", "wrong tone")
    assert narration("list", "--person", "Teacher", "--task", task,
                     "--status", "rejected")["candidates"][0]["candidate_id"] == second
    run("person", "create", "--name", "Other", "--bio", "fixture")
    error = narration("generate", "--person", "Other", "--task", task,
                      "--allow-remote", fail=True)
    assert error["code"] == "E_POLICY_DENIED"
    print("PASS: narration generation, replay, preview, acceptance, rejection and isolation")

    if len(sys.argv) > 4:
        from urllib.request import Request, build_opener, ProxyHandler
        from urllib.error import HTTPError
        local = build_opener(ProxyHandler({}))
        server = subprocess.Popen([sys.argv[4], "--workspace", ws, "--no-open"],
                                  stdout=subprocess.PIPE, text=True)
        try:
            server.stdout.readline()
            origin = server.stdout.readline().strip().rstrip("/")
            assert origin.startswith("http://127.0.0.1:"), origin

            def api(path, payload=None):
                request = Request(origin + "/api/" + path,
                                  data=json.dumps(payload).encode() if payload else None,
                                  headers={"Origin": origin, "X-AIF": "1", "Content-Type": "application/json"})
                with local.open(request, timeout=15) as response:
                    return response.read()

            people = {p["display_name"]: p["person_id"] for p in json.loads(api("home"))["people"]}
            path = f"people/{people['Teacher']}/tasks/{task}/narration"
            assert len(json.loads(api(path))["candidates"]) == 2
            assert api(path + "/" + candidate) == wav.read_bytes()
            try:
                api(path.replace(people["Teacher"], people["Other"]) + "/" + candidate)
                raise AssertionError("cross-person preview allowed")
            except HTTPError as exc:
                assert exc.code in (400, 404), exc
            def generate():
                items = json.loads(api(path, {"action":"generate", "allow_remote":True}))["candidates"]
                return next(i["candidate_id"] for i in items if i["status"] == "pending")
            take = generate()
            assert generate() == take
            api(path, {"action":"reject", "candidate":take, "note":"try again"})
            take = generate()
            result = json.loads(api(path, {"action":"accept", "candidate":take}))
            assert any(t["candidate_id"] == take and t["status"] == "accepted" for t in result["candidates"])
            print("PASS: AIF HTTP narration generation, replay, preview, isolation, reject and accept")
        finally:
            server.terminate()
            server.wait(timeout=10)
