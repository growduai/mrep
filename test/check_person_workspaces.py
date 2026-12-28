"""Offline isolation acceptance. Pass an absolute or relative AIP executable."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

binary = Path(sys.argv[1]).resolve()


def call(ws, *args, stdin=None, fail=False):
    result = subprocess.run([binary, "--workspace", ws, *args], input=stdin,
                            text=True, capture_output=True, cwd=ws.parent, timeout=30)
    assert bool(result.returncode) == fail, (args, result.stdout, result.stderr)
    return result.stdout


def capabilities(ws, name):
    result = call(ws, "--json", "capability", "person", name, "list")
    return {item["id"]: item["loaded"] for item in json.loads(result)["data"]}


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    workspaces = [root / "database", root / "math"]
    for index, ws in enumerate(workspaces):
        call(ws, "workspace", "init", "--path", ws)
        for name in ["Teacher", "Reviewer"]:
            call(ws, "person", "create", "--name", name, "--bio", ws.name)
        call(ws, "capability", "account", "set", "wechat", ws.name,
             "--appid", f"wx{index:016d}", stdin=f"fixture-secret-{index}\n")
        identity = ws / "identity.json"
        identity.write_text(json.dumps({"person": ws.name, "model": "models/" + ws.name + "/model.json"}))
        draft = ws / "draft.json"
        draft.write_text(json.dumps({"voice": {"voice_id": ws.name}}))
        call(ws, "workshop", "model", "build", "--identity", identity, "--from", draft)

    first, second = workspaces
    feature = "aip.memory"
    call(first, "capability", "person", "Teacher", "unload", feature)
    assert not capabilities(first, "Teacher")[feature]
    assert capabilities(first, "Reviewer")[feature]
    assert capabilities(second, "Teacher")[feature]
    for ws, other in [(first, second), (second, first), (first, second)]:
        accounts = call(ws, "capability", "account", "list")
        assert ws.name in accounts and other.name not in accounts and "fixture-secret" not in accounts
        model = other / "models" / other.name / "model.json"
        before = model.read_bytes()
        assert json.loads(before)["person"] == json.loads(before)["voice"]["voice_id"] == other.name
        call(ws, "workshop", "model", "build", "--person", ws.name,
             "--from", ws / "models" / ws.name / "model.json", "--out", model, fail=True)
        assert model.read_bytes() == before
    print("PASS: independent accounts, person capability bindings and model ownership")
