"""Run with paths to built aip and aik binaries. Uses only a disposable workspace."""
import hashlib
import json
import os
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
        # Synthetic fixtures only. Never open an existing workspace.
        def metadata(name, **data):
            path = root / "knowledge/content" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data))

        metadata("collections.json", items=[dict(id="math", file="math.json")])
        metadata("math.json", id="math", title="数学", series_order=["geometry"])
        metadata("series/math-geometry.json", id="geometry", collection_id="math", title="几何")
        metadata("documents/math-geometry.json", series_id="geometry", collection_id="math",
                 items=[dict(id="square", order=20), dict(id="triangle", order=10)])
        queue = json.loads(subprocess.check_output(
            [aik, "--knowledge", root / "knowledge", "--collection", "math", "--queue"]))
        assert [row["id"] for row in queue] == ["triangle", "square"]
        queue_path = root / "queue.json"
        queue_path.write_text(json.dumps(queue))

        def next_item(person="Teacher"):
            return cli("task", "next", "--person", person, "--queue", queue_path)["next"]

        def prepare(item, title, text):
            source.write_text(text, encoding="utf-8")
            request.update(document_queue=queue, item_id=item)
            request["options"]["title"] = title
            request["inputs"][0]["sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
            plan[0]["content"] = json.dumps(request)
            steps.write_text(json.dumps(plan))
            tid = cli("task", "create", "--person", "Teacher", "--title", title,
                      "--goal", "fixture", "--steps", steps)["task_id"]
            sid = cli("task", "show", tid)["steps"][0]["step_id"]
            cli("task", "stage", tid, sid, "in/body.md", source)
            assert cli("task", "run", tid)["state"] == "ReviewRequired"
            return tid

        second = prepare("square", "正方形", "正方形有四条边。")
        first = prepare("triangle", "三角形", "三角形有三条边。")
        assert next_item() == queue[0]
        blocked = subprocess.run([aip, "--workspace", ws, "--json", "task", "accept", second],
                                 capture_output=True)
        assert blocked.returncode and "当前待审核篇目" in blocked.stderr.decode(), blocked
        assert cli("task", "show", second)["state"] == "ReviewRequired"
        cli("task", "accept", first)
        assert next_item() == queue[1]
        repeated = subprocess.run([aip, "--workspace", ws, "--json", "task", "accept", first],
                                  capture_output=True)
        assert repeated.returncode and next_item() == queue[1]
        queue_path.write_text(json.dumps(queue[::-1]))
        changed = subprocess.run([aip, "--workspace", ws, "--json", "task", "next",
                                  "--person", "Teacher", "--queue", queue_path], capture_output=True)
        assert changed.returncode and "队列版本" in changed.stderr.decode()
        queue_path.write_text(json.dumps(queue))
        cli("task", "accept", second)
        assert next_item() is None
        cli("person", "create", "--name", "Other", "--bio", "Fixture")
        assert next_item("Other") == queue[0]
        def deny_export(tid, person, path):
            result = subprocess.run([aip, "--workspace", ws, "--json", "task", "export-master",
                                     tid, "--person", person, "--output", path], capture_output=True)
            assert result.returncode, result

        deny_export(task, "Teacher", root / "pending.md")
        deny_export(first, "Other", root / "wrong.md")
        assert not (root / "pending.md").exists() and not (root / "wrong.md").exists()
        (root / "docs").mkdir()
        for tid, name in [(first, "triangle"), (second, "square")]:
            dest = root / "docs" / f"{name}.md"
            sid = cli("task", "show", tid)["steps"][0]["step_id"]
            staged = ws / "staging/tasks" / tid / sid / "out/draft.md"
            snapshot = staged.read_bytes()
            staged.write_bytes(b"unreviewed edit")
            result = cli("task", "export-master", tid, "--person", "Teacher", "--output", dest)
            assert result["item_id"] == name
            assert result["draft_sha256"] == hashlib.sha256(snapshot).hexdigest()
            assert dest.read_bytes() == snapshot.replace(b"draft: true\n", b"", 1)
            assert result["sha256"] == hashlib.sha256(dest.read_bytes()).hexdigest()
            receipt = root / "receipt.json"
            receipt.write_text(json.dumps({"ok": True, "data": result}))
            cmd = [aik, "--knowledge", root / "knowledge", "--collection", "math",
                   "--root", root, "--register", receipt]
            entry = json.loads(subprocess.check_output(cmd))
            assert entry["source"] == f"docs/{name}.md" and entry["status"] == "approved"
            assert json.loads(subprocess.check_output(cmd)) == entry
            master = dest.read_bytes()
            dest.write_bytes(b"local edits")
            assert subprocess.run(cmd, capture_output=True).returncode
            deny_export(tid, "Teacher", dest)
            assert dest.read_bytes() == b"local edits"
            dest.write_bytes(master)
        registered = json.loads(subprocess.check_output(
            [aik, "--knowledge", root / "knowledge", "--collection", "math", "--queue"]))
        assert [row["id"] for row in registered] == ["triangle", "square"]
        assert all(row["status"] == "approved" for row in registered)
        assert next_item() is None
        print("Two registered master documents verified")


if __name__ == "__main__":
    # Only the test harness uses Python. Child commands cannot find external tools via PATH.
    os.environ["PATH"] = ""
    check(*sys.argv[1:])
