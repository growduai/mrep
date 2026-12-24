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
        (stage / "in").mkdir(parents=True)
        (stage / "in/body.md").write_bytes(body)
        cli("task", "run", task)
        info = cli("task", "show", task)
        assert info["state"] == "ReviewRequired", info
        draft = (stage / "out/draft.md").read_bytes()
        assert body in draft and digest.encode() in draft and b"draft: true" in draft
        assert hashlib.sha256(draft).hexdigest() in json.dumps(info["steps"][0]["output_refs"])
        assert info["steps"][2]["status"] == "pending"
        print("Draft verified, waiting for human review")


if __name__ == "__main__":
    check(*sys.argv[1:])
