import tempfile
import unittest

from ci import preview as p


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.cfg = p.settings(p.CONFIG / "workspace.toml")
        self.task = p.tomllib.loads((p.CONFIG / "postgresql.toml").read_text())

    def test_cards_preserve_order_and_odd_tail(self):
        key = "course/math/lesson/short"
        cards = p.card_contract(key, "分数", "甲\n\n乙\n丙")
        self.assertEqual(cards["episode"], key)
        self.assertEqual([x["sentences"] for x in cards["segments"]], [[0, 1], [2]])
        self.assertEqual([x["params"]["items"] for x in cards["segments"]], [["甲", "乙"], ["丙"]])
        with self.assertRaises(ValueError):
            p.card_contract(key, "分数", " ")

    def test_voice_job_changes_with_voice_and_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = p.Path(tmp) / "model.json"
            script = p.Path(tmp) / "script.md"
            cfg = dict(person=dict(id="teacher", model=model), creator={},
                       content=dict(id="math"), user=dict(id="user"))
            def job():
                return p.voice_job(cfg, "a/b/c/short", "v1", script)
            script.write_text("第一句")
            p.write(model, dict(voice=dict(voice_id="one")))
            original = job()
            p.write(model, dict(voice=dict(voice_id="two")))
            changed = job()
            self.assertNotEqual(original, changed)
            script.write_text("第二句")
            self.assertNotEqual(changed, job())

    def test_video_review_tracks_audio_and_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = p.Path(tmp)
            model = root / "model.json"
            p.write(model, {})
            ep = root / "lesson"
            ep.mkdir()
            for name in ("口播稿.md", "narration.mp3", "narration.spoken.txt", "approval"):
                (ep / name).write_text("fixture")
            cfg = dict(workflow=dict(episodes=root), person=dict(model=model))
            inputs = dict(cfg=cfg, task=dict(include_video=True), row={}, key="lesson",
                          audio=ep, record=ep / "approval", cards=dict(title="数学"), url="")
            report = dict(revision="1", audio="imported", storyboard="align", blockers=[])
            signature, _ = p.production_signature(report, inputs)
            p.write(root / "run.json", dict(signature=signature))
            p.require_current_video(root, report, inputs)
            inputs["cards"]["title"] = "物理"
            with self.assertRaisesRegex(ValueError, "重新制作"):
                p.require_current_video(root, report, inputs)
            inputs["cards"]["title"] = "数学"
            (ep / "narration.mp3").write_text("changed")
            with self.assertRaisesRegex(ValueError, "重新制作"):
                p.require_current_video(root, report, inputs)

    def test_wrong_person(self):
        with tempfile.TemporaryDirectory() as tmp:
            identity = p.Path(tmp) / "identity.json"
            p.write(identity, dict(user="example", person="example"))
            self.cfg["user"] = dict(identity=identity)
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
                return [r["id"] for r in p.pending(dict(self.cfg, content=content), dict(collection="c", **options))]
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
        row, source, docs, _ = p.select(self.cfg, self.task)
        self.assertEqual((row["series"], row["order"]), ("L01", 0))
        self.assertEqual(p.post_slug(source.relative_to(docs)).name, "01-build-and-codebase")
        self.assertEqual(p.post_slug(p.Path("x/index.md")), p.Path("x"))

    def test_workspace_switch_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = p.Path(tmp).resolve()
            shared = base / "workspace.toml"
            shared.write_text("""[content]
id = "school"
root = "old"
[workflow]
task = "course.toml"
progress = "state.toml"
reviews = "checks"
""")
            (base / "local.toml").write_text('[content]\nroot = "教学 资料"')
            (base / "course.toml").write_text('collection="math"\nvariant="short"')
            (base / "state.toml").write_text('[school.math.short]\nafter="lesson1"')
            cfg = p.settings(shared)
            self.assertEqual(cfg["content"]["root"], base / "教学 资料")
            self.assertEqual(p.load_task(cfg)["after"], "lesson1")
            self.assertEqual(p.review_path(cfg, "lesson2", "short"),
                             base / "checks/school/lesson2/short.json")
            for collection, variant in [("math", "long"), ("music", "short")]:
                (base / "other.toml").write_text(f'collection="{collection}"\nvariant="{variant}"')
                self.assertNotIn("after", p.load_task(cfg, base / "other.toml"))
            cfg["content"]["id"] = "other"
            self.assertNotIn("after", p.load_task(cfg))
            (base / "local.toml").write_text('[workflow]\nprogres="oops"')
            with self.assertRaisesRegex(ValueError, "local.toml.*progres"):
                p.settings(shared)

    def test_plan_without_media(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            base = p.Path(tmp)
            cfg = dict(self.cfg, repos=dict(self.cfg["repos"], aiv=base), outputs={"root": base / "out"})
            with patch.object(p, "run", side_effect=AssertionError("启动了外部命令")):
                report = p.plan(cfg, dict(self.task, include_video=True))
            self.assertEqual(report["article"], "母稿可读")
            self.assertIn("缺少视频资料目录", report["review"])
            self.assertEqual(list(base.iterdir()), [])

    def test_text_only_does_not_scan_media(self):
        from unittest.mock import patch
        with patch.object(p, "find_episode", side_effect=AssertionError("扫描视频目录")):
            report = p.plan(self.cfg, dict(self.task, include_video=False))
        self.assertEqual(report["video"], "任务未启用视频")

    def test_person_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            for user in ("alice", "bob"):
                folder = p.Path(tmp).resolve() / user
                folder.mkdir()
                identity = folder / "identity.json"
                p.write(identity, dict(user=user, person=user, model="model.json"))
                cfg = dict(user=dict(identity=identity))
                p.write(folder / "model.json", dict(person=user, voice=dict(voice_id=user),
                        assets=dict(avatar="image.png", mascot="image.png")))
                with self.assertRaisesRegex(ValueError, "缺少形象"):
                    p.bind_person(cfg, media=True)
                (folder / "image.png").write_bytes(b"fixture")
                bound = p.bind_person(cfg, media=True)
                self.assertEqual(bound["person"]["model"], folder / "model.json")
                self.assertEqual(p.read(bound["person"]["model"])["voice"]["voice_id"], user)

    def test_voice_settings_are_user_scoped(self):
        from ci.tts_probe import env_for
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            base = p.Path(tmp).resolve()
            path = base / "tts.toml"
            path.write_text('[minimax]\ncredential="TEST_KEY"')
            cfg = dict(user=dict(identity=base / "identity.json", tts_config=path),
                       person=dict(model=base / "model.json"))
            with patch.dict("os.environ", AIV_TTS_ENDPOINT="stale", AIV_TTS_CREDENTIAL="old"):
                env = env_for(cfg)
            self.assertEqual(env["AIV_TTS_CONFIG"], str(path))
            self.assertNotIn("AIV_TTS_ENDPOINT", env)
            self.assertNotIn("AIV_TTS_CREDENTIAL", env)
            cfg["user"]["tts_config"] = base.parent / "tts.toml"
            with self.assertRaises(ValueError):
                env_for(cfg)
