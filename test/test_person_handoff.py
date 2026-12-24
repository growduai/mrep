"""隔离的本地数字人交接测试，无模型或网络调用。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ci.workspace import CONFIG, settings
from test_fixture_helpers import load_source


class PersonHandoff(unittest.TestCase):
    def test_roundtrip(self):
        cfg = settings(CONFIG / "workspace.toml")
        cli = cfg["digital_person"]["cli"]
        if not cli.is_file():
            self.skipTest("请先构建 aip")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "workspace.toml"
            config.write_text(f"""[digital_person]
cli = "{cli}"
[repos]
aik = "{cfg['repos']['aik']}"
[outputs]
root = "runs"
[workflow]
task = "task.toml"
episodes = "episodes"
reviews = "reviews"
[content]
id = "education"
adapter = "markdown"
root = "course"
docs = "docs"
knowledge = "data/knowledge"
[user]
identity = "identity.json"
""")

            def call(*args):
                run = subprocess.run(args, capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                return json.loads(run.stdout)

            def aip(*args):
                return call(cli, "--workspace", root / "aip", "--json", *args)["data"]

            def command(name, *args):
                return call(sys.executable, CONFIG.parent / "ci" / (name + ".py"),
                            "--config", config, *args)

            aip("workspace", "init")
            pid = aip("person", "create", "--name", "teacher", "--bio", "数学")["person_id"]
            note = root / "note.md"
            fixture = load_source()
            note.write_text(f"## {fixture['title']}\n{fixture['body']}")
            source = aip("document", "draft", "--person", pid, "--name", "lesson", "--from", note)
            commit = aip("person", "commit", pid, "-m", "lesson")["commit_id"]
            (root / "identity.json").write_text(json.dumps(dict(user="teacher",
                aip=dict(person_id=pid, workspace="aip"))))
            command("person", "pin", commit)
            command("author", "init", "math", "s", "--collection-title", "数学", "--series-title", "基础")
            command("person", "draft", "math", "s", "lesson", source["document_id"], "--title", fixture["title"])
            rev = command("author", "submit", "math", "s", "lesson")["revision"]
            command("author", "review", "math", "s", "lesson", "--revision", rev,
                    "--decision", "approved", "--reviewer", "fixture", "--note", "解释时举一个例子")
            event = command("author", "admit", "math", "s", "lesson", "--order", "1")
            self.assertEqual(event["creator"]["person_revision"], commit)
            result = command("person", "feedback", "math", "s", "lesson", rev)
            self.assertEqual(result["status"], "pending")
            (root / "task.toml").write_text('collection="math"\nvariant="short"\ninclude_video=false\n')
            task = root / "task.toml"
            document_task = task.read_text()
            task.write_text(document_task.replace("false", "true"))
            spoken = root / "spoken.txt"
            spoken.write_text("什么是二分之一？\n把一张纸平均分成两份，每份是这张纸的二分之一。")
            packet = command("preview", "--submit-script", spoken)
            self.assertEqual(packet["decision"], "pending")
            self.assertEqual(packet["episode"], "math/s/lesson/short")
            self.assertIn("二分之一", Path(packet["script"]).read_text())
            pipeline = cfg["repos"]["aiv"] / "video/pipeline"
            check = ("import sys, json; from pyv import align; "
                     "print(json.dumps([align.parse_script(sys.argv[1]), "
                     "align.parse_subtitle_table(sys.argv[1])]))")
            parsed = subprocess.run([sys.executable, "-c", check, packet["script"]],
                                    cwd=pipeline, text=True, capture_output=True)
            self.assertEqual(parsed.returncode, 0, parsed.stderr)
            self.assertEqual(json.loads(parsed.stdout), [spoken.read_text().splitlines()] * 2)
            self.assertTrue(Path(packet["record"]).is_file())
            plan = command("preview", "--plan")
            self.assertEqual(plan["script_review"], "pending")
            self.assertIn("口播未确认", plan["video"])
            blocked = subprocess.run([sys.executable, CONFIG.parent / "ci/narration.py",
                                      "--config", config], capture_output=True, text=True)
            self.assertNotEqual(blocked.returncode, 0)
            self.assertIn("口播未确认", blocked.stderr)
            status = command("script_review")
            def decide(decision, current):
                return command("script_review", "--decision", decision, "--reviewer", "fixture",
                               "--revision", current["revision"])
            self.assertEqual(decide("rejected", status)["decision"], "rejected")
            script = Path(packet["script"])
            script.write_text(script.read_text().replace("一张纸", "一张白纸"))
            changed = command("script_review")
            self.assertTrue(changed["changed"])
            pending = decide("pending", changed)
            self.assertEqual(decide("approved", pending)["decision"], "approved")
            self.assertEqual(command("preview", "--plan")["script_review"], "approved")
            script.write_text(script.read_text().replace("白纸", "彩纸"))
            self.assertEqual(command("preview", "--plan")["script_review"], "pending")
            task.write_text(document_task)
            preview = CONFIG.parent / "ci/preview.py"
            def execute(*args):
                proc = subprocess.run([sys.executable, preview, "--config", config, *args],
                                      capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                return Path(proc.stdout.strip().splitlines()[-1])

            state = execute("--pause-after", "catalog")
            self.assertEqual(json.loads(state.read_text())["status"], "paused")
            manifest = execute("--resume", state.parent)
            payload = json.loads(manifest.read_text())
            self.assertEqual(payload["creator"]["person_id"], pid)
            self.assertEqual((state.parent / payload["article"]).read_bytes(),
                             (root / "course" / event["source"]).read_bytes())
            def review(*args):
                return call(sys.executable, CONFIG.parent / "ci/product_review.py", state.parent,
                            "--config", config, *args)
            revision = review()["revision"]
            reviewed = review("--decision", "approved", "--product", "article",
                              "--reviewer", "fixture", "--revision", revision, "--advance")
            self.assertEqual(reviewed["progress"]["after"], "lesson")
            self.assertEqual(command("preview", "--queue"), [])
            command("progress", "rollback", "--reason", "fixture")
            self.assertEqual(command("preview", "--queue")[0]["id"], "lesson")
            other = aip("person", "create", "--name", "other", "--bio", "示例")["person_id"]
            wrong = subprocess.run([cli, "--workspace", root / "aip", "--json", "person",
                                    "handoff", other, "--commit", commit], capture_output=True)
            self.assertNotEqual(wrong.returncode, 0)
