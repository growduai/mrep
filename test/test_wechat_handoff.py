"""AID -> AIU offline contract test with no external requests."""
import json
from pathlib import Path
import runpy


def test_wechat_handoff(tmp_path, monkeypatch):
    repo = Path(__file__).resolve().parents[1] / "repo"
    aid = runpy.run_path(str(repo / "aid/tests/test_article_adapt.py"))
    aiu = runpy.run_path(str(repo / "aiu/tests/test_publish_check.py"))
    monkeypatch.syspath_prepend(str(repo / "aiu"))
    from adapter import aiu_adapter

    inputs = aid["_fixture"](tmp_path, "# 图文联调\n\n![图](images/a.png)\n")
    request = aid["_request"](inputs)
    request["output_dir"] = "adapted"
    result = aid["_run"](tmp_path, request)
    assert result["ok"], result
    bundle = next(a for a in result["artifacts"] if a["kind"] == "article_bundle")
    aiu["_env_account"](monkeypatch)
    calls = []

    def fake(method, url, body=None, headers=None):
        endpoint = url.split("?")[0].split("/")[-1]
        calls.append(endpoint)
        if endpoint == "uploadimg":
            assert aid["PNG"] in body
            return {"url": "https://example.org/hosted.png"}
        if endpoint == "add":
            article = json.loads(body)["articles"][0]
            assert article["title"] == "图文联调"
            assert 'src="https://example.org/hosted.png"' in article["content"]
        return {"access_token": "token", "media_id": "id"}

    monkeypatch.setattr(aiu_adapter, "_http_json", fake)
    submit = aiu["_submit_request"](bundle, aiu["_cover"](tmp_path))
    assert aiu_adapter.check(tmp_path, submit)["ok"]
    assert calls == ["token", "uploadimg", "add_material", "add"]
