import subprocess
import tempfile
import unittest
from pathlib import Path

from ci import editorial as desk


class Editorial(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.docs = self.root / "docs"
        self.article = self.docs / "postgresql/a.md"
        self.article.parent.mkdir(parents=True)
        self.article.write_text("# Article\n")

    def test_inventory(self):
        (self.docs / "_index.md").write_text("Index")
        (self.docs / "draft.md").write_text("---\ndraft: true\n---\n# Draft")
        (self.docs / "linked.md").symlink_to(self.article)
        self.assertEqual([a["title"] for a, _ in desk.inventory(self.docs)], ["Article"])

    def test_compare_commits(self):
        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.root), *args], text=True).strip()

        git("init", "-q")
        (self.root / "configure.ac").write_text("PostgreSQL")
        source = self.root / "src/backend/main.c"
        source.parent.mkdir(parents=True)
        source.write_text("one\ntwo\nthree\nfour\nfive\n")
        for i in range(2):
            git("add", "configure.ac", "src")
            git("-c", "user.name=test", "-c", "user.email=test@example.org",
                "commit", "-qm", str(i))
            if not i:
                rev = git("rev-parse", "HEAD")
                source.write_text("zero\none\ntwo\nthree\nfour\nchanged\n")
        self.article.write_text(f"# Title\ncommit {rev}\nsrc/backend/main.c:2 "
                                "src/backend/main.c:5 src/backend/main.c:999")
        articles = [a for a, _ in desk.inventory(self.docs)]
        head, tasks = desk.discover(self.docs, articles, self.root)
        self.assertEqual(head, git("rev-parse", "HEAD"))
        evidence = tasks[0]["evidence"]
        self.assertEqual([e["status"] for e in evidence], ["moved", "review", "unresolved"])
        self.assertEqual(evidence[0]["line"], 3)
        self.assertIn("候选第 3 行", desk.review(dict(queue=tasks, person="test", head=head)))
        self.article.write_text("changed")
        with self.assertRaises(ValueError):
            desk.discover(self.docs, articles, self.root)
