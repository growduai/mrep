"""M0 基线夹具完整性检查，不运行真实用户数据。"""
import hashlib
import json
import re
from pathlib import Path
import unittest

FIXTURE = Path(__file__).parent / "fixtures" / "v0.1.0"


class M0Baseline(unittest.TestCase):
    def test_release_manifest(self):
        data = json.loads((FIXTURE / "release-baseline.json").read_text())
        self.assertEqual(data["version"], "v0.1.0")
        self.assertEqual(set(data["component_commits"]), {"aip", "aik", "aiv"})
        for component, commit in data["component_commits"].items():
            self.assertRegex(commit, r"^[0-9a-f]{40}$", component)
        assets = {item["name"]: item for item in data["assets"]}
        self.assertEqual(
            assets["mrep-release-v0.1.0-darwin-arm64.tar.gz"]["sha256"],
            "331b93f121d0ceca7f433993b5b463e08ab07e59418b4971c726065977e9adbb",
        )
        self.assertEqual(
            assets["mrep-release-v0.1.0-linux-x86_64.tar.gz"]["sha256"],
            "ad26af8b0f048f3057ad9d2504f6ddb788eb447c5dcb1228d91986e4f3b835e0",
        )
        for item in assets.values():
            self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(item["url"].startswith("https://github.com/growduai/mrep/"))
        aiv_pin = json.loads((FIXTURE.parents[2] / "package" / "components.json").read_text())
        self.assertEqual(data["component_commits"], aiv_pin)

    def test_neutral_source_and_expected_hash(self):
        scenarios = json.loads((FIXTURE / "scenarios.json").read_text())
        source = Path(FIXTURE / scenarios["source"]["file"]).read_text()
        digest = hashlib.sha256(source.encode()).hexdigest()
        self.assertEqual(scenarios["source"]["sha256"], digest)
        self.assertIn("把一张纸平均分成两份", source)
        self.assertNotIn("PostgreSQL", source)
        self.assertNotIn("/Users/", source)
        flow_ids = {item["id"] for item in scenarios["flows"]}
        self.assertLessEqual(
            {"document-delivery", "pause-resume", "script-review-gate", "progress-rollback"},
            flow_ids,
        )
        self.assertTrue(scenarios["forbidden"])
        for flow in scenarios["flows"]:
            self.assertTrue(flow["steps"])
            self.assertTrue(flow["expected"])


if __name__ == "__main__":
    unittest.main()
