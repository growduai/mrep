import tempfile
import unittest

from ci import preview as p


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.cfg = p.settings(p.CONFIG / "workspace.toml")
        self.task = p.tomllib.loads((p.CONFIG / "postgresql.toml").read_text())

    def test_wrong_person(self):
        with self.assertRaisesRegex(ValueError, "人物不匹配"):
            p.preview(self.cfg, dict(self.task, person="unknown"))

    def test_wrong_document(self):
        with self.assertRaisesRegex(ValueError, "请移除固定"):
            p.preview(self.cfg, dict(self.task, document="missing"))

    def test_escape(self):
        with self.assertRaisesRegex(ValueError, "越界"):
            p.child(p.CONFIG, "../current.md")

    def test_changed_package(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = p.Path(directory)
            video = folder / "video.mp4"
            video.write_bytes(b"original")
            p.write(folder / "manifest.json", {"checksums": {video.name: p.digest(video)}})
            p.verify(folder)
            video.write_bytes(b"replacement")
            with self.assertRaisesRegex(ValueError, "产物已变化"):
                p.verify(folder)

    def test_override(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = p.Path(directory)
            (folder / "local.toml").write_text('[content]\nroot = "../custom"')
            shared = folder / "workspace.toml"
            shared.write_text('[content]\nroot = "../example"\ndocs = "docs"')
            values = p.settings(shared)["content"]
            self.assertEqual(values["root"], folder.parent.resolve() / "custom")
            self.assertEqual(values["docs"], "docs")

    def test_review_required_and_versioned(self):
        with tempfile.TemporaryDirectory() as directory:
            ep = p.Path(directory)
            script = ep / "口播稿.md"
            script.write_text("```\n第一句\n```")
            record = ep / "approval.json"
            with self.assertRaisesRegex(ValueError, "等待人工确认"):
                p.check_review(ep, record, "example", "v1")
            p.write(record, dict(decision="approved", reviewer="test", episode="example",
                                 source_revision="v1", script_revision=p.digest(script)))
            spoken = ep / "narration.spoken.txt"
            spoken.write_text("旧稿")
            with self.assertRaisesRegex(ValueError, "配音文本"):
                p.check_review(ep, record, "example", "v1")
            spoken.write_text("第一句")
            p.check_review(ep, record, "example", "v1")
            with self.assertRaisesRegex(ValueError, "版本已变"):
                p.check_review(ep, record, "example", "v2")
            script.write_text("修改")
            with self.assertRaisesRegex(ValueError, "版本已变"):
                p.check_review(ep, record, "example", "v1")

    def test_catalog_order_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = p.Path(tmp).resolve()
            base = root / "knowledge/content"
            for name in ("series", "documents"):
                (base / name).mkdir(parents=True)
            content = dict(root=root, knowledge="knowledge")
            p.write(base / "collections.json", {"items": [dict(id="c", file="example.json")]})
            p.write(base / "example.json", dict(id="c", title="C", series_order=["Z", "A"]))
            for sid in ("A", "Z"):
                name = f"c-{sid}.json"
                p.write(base / "series" / name, dict(id=sid, collection_id="c", title=sid))
                data = dict(series_id=sid, collection_id="c", items=[
                    dict(id=sid+"2", order=10), dict(id=sid+"1", order=0)])
                p.write(base / "documents" / name, data)
            def ids(**options):
                return [r["id"] for r in p.pending(content, dict(collection="c", **options))]
            self.assertEqual(ids(), ["Z1", "Z2", "A1", "A2"])
            self.assertEqual(ids(after="Z2"), ["A1", "A2"])
            self.assertEqual(ids(after="A2"), [])
            with self.assertRaises(ValueError):
                ids(after="unknown")
            data["items"][0]["order"] = 0
            p.write(base / "documents" / name, data)
            with self.assertRaisesRegex(ValueError, "order"):
                ids()

    def test_first_post_and_slug(self):
        row, source, docs, _ = p.select(self.cfg["content"], self.task)
        self.assertEqual((row["series"], row["order"]), ("L01", 0))
        self.assertEqual(p.post_slug(source.relative_to(docs)).name, "01-build-and-codebase")
        self.assertEqual(p.post_slug(p.Path("x/index.md")), p.Path("x"))
