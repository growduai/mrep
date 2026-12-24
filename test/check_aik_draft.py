"""Run with paths to built aip and aik binaries. Uses only a disposable workspace."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def check(aip, aik):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ws = root / "workspace"
        cap = root / "extension"
        (cap / "bin").mkdir(parents=True)
        shutil.copy2(aik, cap / "bin/aik")
        shutil.copy2(Path(__file__).resolve().parents[1] / "repo/aik/capability.toml", cap)

        def cli(*args):
            result = subprocess.run([aip, "--workspace", ws, "--json", *args],
                                    stdout=subprocess.PIPE, check=True)
            return json.loads(result.stdout)["data"]

        cli("workspace", "init", "--path", ws)
        cli("person", "create", "--name", "Teacher", "--bio", "Fixture")
        cli("capability", "install", cap)
        for permission in ("input.read", "output.write"):
            cli("capability", "grant", "aik", permission)
        cli("capability", "enable", "aik")
        body = "三角形有三条边。".encode()
        digest = hashlib.sha256(body).hexdigest()
        request = {"operation": "document.propose", "output_dir": "out",
                   "inputs": [{"kind": "document", "path": "in/body.md", "sha256": digest}],
                   "options": {"title": "认识三角形"}}
        plan = [{"kind": "tool", "name": "aik", "content": json.dumps(request)},
                {"kind": "review"}, {"kind": "deliver"}]
        steps = root / "steps.json"
        steps.write_text(json.dumps(plan))
        task = cli("task", "create", "--person", "Teacher", "--title", "geometry",
                   "--goal", "draft", "--steps", steps)["task_id"]
        step = cli("task", "show", task)["steps"][0]["step_id"]
        stage = ws / "staging/tasks" / task / step
        source = root / "source.md"
        def reject_stage(name):
            result = subprocess.run([aip, "--workspace", ws, "--json", "task", "stage",
                                     task, step, name, source], capture_output=True)
            assert result.returncode != 0, result

        source.write_bytes(b"wrong digest")
        reject_stage("in/body.md")
        source.write_bytes(body)
        reject_stage("in/../body.md")
        reject_stage("in/undeclared.md")
        staged = cli("task", "stage", task, step, "in/body.md", source)
        assert staged["sha256"] == digest
        reject_stage("in/body.md")
        source.write_bytes(b"changed after staging")
        cli("task", "run", task)
        info = cli("task", "show", task)
        assert info["state"] == "ReviewRequired", info
        draft = (stage / "out/draft.md").read_bytes()
        assert body in draft and digest.encode() in draft and b"draft: true" in draft
        assert hashlib.sha256(draft).hexdigest() in json.dumps(info["steps"][0]["output_refs"])
        assert info["steps"][2]["status"] == "pending"
        (stage / "out/draft.md").write_bytes(draft + b"changed")
        rejected = subprocess.run([aip, "--workspace", ws, "--json", "task", "accept", task],
                                  capture_output=True)
        assert rejected.returncode and "产物已改变" in rejected.stderr.decode(), rejected
        assert cli("task", "show", task)["state"] == "ReviewRequired"
        print("Staged snapshot verified, edited draft rejected")


if __name__ == "__main__":
    check(*sys.argv[1:])
