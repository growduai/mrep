import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from ci.console import ROOT
from test_fixture_helpers import load_source


class ConsoleTests(unittest.TestCase):
    def test_isolated_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "workspace.toml"

            def run(*args):
                prefix = [] if args[0] == "init" else ["--config", config]
                proc = subprocess.run([ROOT / "mrep", *prefix, *args], capture_output=True,
                                      text=True, timeout=15)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                return json.loads(proc.stdout)

            run("init", root, "--user", "teacher", "--collection", "math", "--series", "basic")
            self.assertEqual(run("status")["stage"], "done")
            body = load_source()["body"]
            source = root / "lesson.md"
            source.write_text("## 分数\n" + body + "\n")
            person = run("person", "create", "--name", "teacher", "--bio", "数学", "--source", source)
            run("person", "draft", "math", "basic", "half", person["source_id"], "--title", "分数")
            state = run("run")
            self.assertEqual(state["stage"], "author_pending")
            run("approve", "--reviewer", "fixture", "--revision", state["revision"])
            paused = run("run", "--order", "1", "--pause-after", "catalog")
            self.assertEqual(paused["stage"], "paused")
            state = run("run")
            self.assertEqual(state["run"], paused["run"])
            self.assertEqual(state["stage"], "product_review")
            self.assertEqual(run("run")["run"], state["run"])
            run("approve", "--product", "article", "--reviewer", "fixture",
                "--revision", state["revision"])
            self.assertEqual(run("run")["stage"], "done")
            task = root / "task.toml"
            task.write_text(task.read_text().replace("false", "true"))
            state = run("run")
            self.assertEqual(state["stage"], "script_pending")
            script = Path(state["script"])
            self.assertIn(body.replace("\n", ""), script.read_text().replace("\n", ""))
            run("reject", "--reviewer", "fixture", "--revision", state["revision"], "--note", "修改")
            self.assertEqual(run("run")["stage"], "script_rejected")
            script.write_text(script.read_text().replace("每份", "每一份"))
            self.assertEqual(run("run")["stage"], "script_pending")
