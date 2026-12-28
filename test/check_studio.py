"""Offline native CLI regression. Pass aip and a silent MP4 fixture."""
import hashlib
import zipfile
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    ws = root / "ws"

    def aip(*args, fail=False):
        p = subprocess.run([sys.argv[1], "--workspace", ws, "--json", *args],
                           capture_output=True, text=True)
        assert bool(p.returncode) == fail, (args, p.stdout, p.stderr)
        if not fail:
            return json.loads(p.stdout)["data"]

    def studio(*args, **kwargs):
        return aip("presentation", "studio", "One", *args, **kwargs)

    aip("workspace", "init", "--path", ws)
    for name in ["One", "Two"]:
        aip("person", "create", "--name", name, "--bio", "test")
    recipe = root / "recipe.json"
    recipe.write_text(json.dumps(dict(provider="offline", model="demo", prompt="test",
                                      voice_id="v1", speed=1.1)))
    studio("generate", "voice", recipe, fail=True)
    studio("save", "-m", "incomplete", fail=True)
    wav = root / "test.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", sys.argv[2], "-vn", wav], check=True)
    # Offline provider checks that the product forwards the selected recipe.
    fake = root / "provider"
    fake.write_text("""#!/bin/sh
set -eu
if grep -q 'workshop-test' "$3"; then
 touch "$(dirname "$0")/called"
 cp "$(dirname "$0")/pic.png" "$5.png"
 printf '{"schema_version":1,"ok":true,"data":{"media_path":"%s","media_type":"image/png"}}' "$5.png" > "$5"
 exit 0
fi
if grep -q '"references"' "$3"; then
 python3 - "$3" <<'CHECK'
import json,sys,hashlib
from pathlib import Path
request=json.loads(Path(sys.argv[1]).read_text())
refs=request['input']['params']['references']
expected=['portrait','brand']
if request['capability']=='video.generate':
    expected.append('logo')
assert [r['role'] for r in refs]==expected
for ref in refs:
    data=Path(ref['path']).read_bytes()
    assert hashlib.sha256(data).hexdigest()==ref['sha256']
    if ref['role']=='brand':
        assert data==b'Demo'
CHECK
fi
if grep -q 'image.generate'  "$3"; then
 cp "$(dirname "$0")/pic.png" "$5.png"
 printf '{"schema_version":1,"ok":true,"data":{"media_path":"%s","media_type":"image/png","provider_ref":"sample"}}' "$5.png" > "$5"
 exit 0
elif grep -q 'video.generate' "$3"; then
 printf '{"schema_version":1,"ok":true,"data":{"done":false,"task_id":"sample"}}' > "$5"
 exit 0
elif grep -q 'video.poll' "$3"; then
 cp "$(dirname "$0")/clip.mp4" "$5.mp4"
 printf '{"schema_version":1,"ok":true,"data":{"done":true,"media_path":"%s","media_type":"video/mp4","provider_ref":"sample"}}' "$5.mp4" > "$5"
 exit 0
fi
grep -q 'voice.generate' "$3"
grep -q 'v1' "$3"
grep -q '1.1' "$3"
grep -q 'demo' "$3"
cp "$(dirname "$0")/test.wav" "$5.wav"
printf '{"schema_version":1,"ok":true,"data":{"media_path":"%s","media_type":"audio/wav","provider_ref":"sample"}}' "$5.wav" > "$5"
""")
    fake.chmod(0o700)
    cfg = ws / "config/models.json"
    data = json.loads(cfg.read_text()) if cfg.exists() else {}
    data["media_providers"] = [dict(id="offline", provider="test", scope="external",
                                    endpoint="", command=str(fake), models={"tts":"demo","image":"demo","video":"demo","references":{"demo":["portrait","brand","logo"]}})]
    cfg.write_text(json.dumps(data))
    def generate(role, refs=None):
        if len(sys.argv) < 4:
            return studio("generate", role, recipe, "--allow-remote")
        from urllib.request import Request, build_opener, ProxyHandler
        from urllib.error import HTTPError
        server = subprocess.Popen([sys.argv[3], "--workspace", ws, "--no-open"],
                                  stdout=subprocess.PIPE, text=True)
        try:
            server.stdout.readline()
            origin = server.stdout.readline().strip().rstrip("/")
            assert origin.startswith("http://127.0.0.1:")
            local = build_opener(ProxyHandler({}))

            def api(path, payload=None):
                req = Request(origin + "/api/" + path,
                              data=json.dumps(payload).encode() if payload else None,
                              headers={"Origin":origin, "X-AIF":"1", "Content-Type":"application/json"})
                with local.open(req, timeout=30) as response:
                    return json.load(response)

            people = {p["display_name"]: p["person_id"] for p in api("home")["people"]}
            path = "people/" + people["One"] + "/studio"
            other = "people/" + people["Two"] + "/studio"
            before = api(other)["steps"]
            spec = json.loads(recipe.read_text())
            if refs:
                spec["references"] = refs
            payload = dict(role=role, recipe=spec, allow_remote=False)
            try:
                api(path + "/generate", payload)
                raise AssertionError("missing consent accepted")
            except HTTPError as exc:
                assert exc.code == 400
            payload["allow_remote"] = True
            state = api(path + "/generate", payload)
            assert state["steps"][role]["candidate"] and not state["steps"][role]["valid"]
            assert api(other)["steps"] == before
            print("PASS: AIF consent, generation and isolation", role)
            return state
        finally:
            server.terminate()
            server.wait(timeout=10)

    generate("voice")
    studio("preview", "voice", root / "sample.wav")
    assert (root / "sample.wav").read_bytes() == wav.read_bytes()
    image = root / "pic.png"
    Image.new("RGB", (40, 40), "red").save(image)
    (root / "clip.mp4").write_bytes(Path(sys.argv[2]).read_bytes())
    brand = root / "brand.txt"
    brand.write_text("Demo")
    for role, path in [("voice", wav), ("portrait", image), ("brand", brand),
                       ("logo", image), ("intro", sys.argv[2]), ("outro", sys.argv[2])]:
        if role in ("portrait", "logo", "intro", "outro"):
            generate(role)
        else:
            studio("import", role, recipe, path)
        c = studio("preview", role, root / role)
        assert (root / role).read_bytes() == Path(path).read_bytes()
        studio("confirm", role, "stale", fail=True)
        studio("confirm", role, c["candidate"])
    first = studio("save", "-m", "initial")["saved"]
    def bundle(person, commit, dest, fail=False):
        return aip("presentation", "bundle", person, "--commit", commit,
                   "--output", dest, fail=fail)

    output = root / "person.zip"
    bundle("One", first, output, fail=True)
    assert not output.exists()
    persona = root / "persona.md"
    persona.write_text("冷静、专注")
    draft = aip("persona", "edit", "--person", "One", "--from", persona)
    aip("persona", "publish", "--person", "One", draft["revision_id"])
    version = studio("save", "-m", "with persona")["saved"]
    bundle("Two", version, output, fail=True)
    assert not aip("presentation", "studio", "Two", "status")["steps"]
    aip("presentation", "identity", "Two", fail=True)
    def identity():
        return aip("presentation", "identity", "One")
    assert identity()["settings"]["speed"] == 1.1
    aip("speak", "One", "test")
    brand.write_text("Second")
    updated = studio("import", "brand", recipe, brand)["steps"]
    assert identity()["brand"] == "Demo"
    studio("save", "-m", "unconfirmed", fail=True)
    for key in ["brand", "logo", "intro", "outro"]:
        assert not updated[key]["confirmed"]
        studio("confirm", key, updated[key]["candidate"])
    assert studio("save", "-m", "revision")["saved"] != first
    assert identity()["brand"] == "Second"
    choices = studio("candidates", "brand")
    new, old = [item["candidate"] for item in choices["candidates"]]
    assert choices["current"] == new
    studio("preview", "brand", root / "old.txt", "--candidate", old)
    assert (root / "old.txt").read_text() == "Demo"
    assert studio("status")["steps"]["brand"]["confirmed"]
    aip("presentation", "studio", "Two", "select", "brand", old, fail=True)
    studio("select", "logo", old, fail=True)
    restored = studio("select", "brand", old)["steps"]
    assert restored["portrait"]["confirmed"] and identity()["brand"] == "Second"
    studio("confirm", "brand", new, fail=True)
    for key in ["brand", "logo", "intro", "outro"]:
        assert not restored[key]["confirmed"]
        studio("confirm", key, restored[key]["candidate"])
    studio("save", "-m", "reuse previous brand")
    assert identity()["brand"] == "Demo"
    assert len(studio("candidates", "brand")["candidates"]) == 2
    backup = root / "backup"
    aip("workspace", "backup", "--output", backup)
    studio("select", "brand", new)
    aip("workspace", "restore", next(backup.iterdir()), "--yes")
    assert studio("candidates", "brand")["current"] == old
    studio("preview", "brand", root / "restored.txt", "--candidate", new)
    assert (root / "restored.txt").read_text() == "Second"
    ref_recipe = root / "ref.json"
    spec = json.loads(recipe.read_text())
    def referenced(role, refs, fail=False):
        if len(sys.argv) >= 4 and not fail:
            return generate(role, refs)
        ref_recipe.write_text(json.dumps(dict(spec, references=refs)))
        return studio("generate", role, ref_recipe, "--allow-remote", fail=fail)
    referenced("logo", ["voice"], fail=True)
    referenced("logo", ["brand","brand"], fail=True)
    referenced("logo", ["logo"], fail=True)
    for role in ["logo","intro","outro"]:
        refs = ["portrait","brand"] + ([] if role=="logo" else ["logo"])
        steps = referenced(role, refs)["steps"]
        assert steps[role]["sources"] == {key:steps[key]["hash"] for key in refs}
        studio("confirm", role, steps[role]["candidate"])
    studio("save","-m","with references")
    studio("select","brand",new)
    studio("confirm","brand",new)
    studio("confirm","logo",steps["logo"]["candidate"],fail=True)
    assert identity()["brand"]=="Demo"
    result = bundle("One", version, output)
    bundle("One", version, output, fail=True)
    with zipfile.ZipFile(output) as archive:
        assert archive.read("persona.md") == persona.read_bytes()
        assert archive.read("assets/voice.wav") == wav.read_bytes()
        assert json.loads(archive.read("manifest.json")) == result
        model = json.loads(archive.read("model.json"))
        assert model["brand"] == "Demo" and model["voice"]["speed"] == 1.1
        assert set(model["assets"]) == {"portrait", "logo", "intro", "outro", "voice"}
        assert set(archive.namelist()) == set(result["files"]) | {"manifest.json"}
        for path, digest in result["files"].items():
            assert hashlib.sha256(archive.read(path)).hexdigest() == digest
    before = studio("status")
    brief = root / "brief.txt"
    brief.write_text("深蓝背心，<script>测试</script>")
    one, two, page = root / "a.json", root / "b.json", root / "ab.html"
    studio("portrait-recipe", "--brief", brief, "--output", one)
    assert json.loads(one.read_text())["prompt"] == brief.read_text()
    studio("portrait-recipe", "--brief", brief, "--output", one, fail=True)
    studio("portrait-recipe", "--brief", brief, "--include-persona",
           "--provider", "offline", "--model", "demo", "--output", two)
    assert persona.read_text() in json.loads(two.read_text())["prompt"]
    assert studio("status") == before
    a = studio("import", "portrait", one, image)["steps"]["portrait"]["candidate"]
    revised = root / "revised.json"
    studio("portrait-recipe", "--from", a, "--feedback", "减小徽章", "--output", revised)
    assert "减小徽章" in json.loads(revised.read_text())["prompt"]
    Image.new("RGB", (40, 40), "blue").save(image)
    b = studio("import", "portrait", revised, image)["steps"]["portrait"]["candidate"]
    before = studio("status")
    studio("portrait-compare", a, b, "--output", page)
    html = page.read_text()
    assert html.count("data:image/png;base64,") == 4 and "<script>" not in html
    assert "减小徽章" in html and studio("status") == before
    studio("portrait-compare", a, b, "--output", page, fail=True)
    studio("portrait-compare", a, a, "--output", root / "same.html", fail=True)
    aip("presentation", "studio", "Two", "portrait-recipe", "--from", a,
        "--feedback", "修改", "--output", root / "cross.json", fail=True)
    studio("select", "portrait", a)
    studio("confirm", "portrait", a)
    before = studio("status")
    studio("refine","white","--candidate",b,fail=True)
    studio("measure","--chars","0",fail=True)
    assert studio("status") == before
    white = studio("refine","white","--candidate",a)["steps"]["portrait"]
    assert white["processing"]["source_candidate"] == a and not white["confirmed"]
    old = before["steps"]["voice"]["candidate"]
    studio("regenerate","voice",old,fail=True)
    studio("regenerate","voice",old,"--allow-remote","--feedback","bad",fail=True)
    changed = studio("regenerate","voice",old,"--allow-remote")["steps"]["voice"]
    assert changed["regenerated_from"] == old and changed["recipe"] == before["steps"]["voice"]["recipe"]
    studio("regenerate","voice",old,"--allow-remote",fail=True)
    print("PASS: portrait recipe, comparison, isolation and reselection")
    print("PASS: candidates, preview, confirmation, isolation, revision")

    aip("provider","add","--id","shared","--provider","offline","--command",fake,
        "--image","workshop-test","--tts","demo","--video","clip")
    before=studio("status")
    studio("models","--image","shared","--video","unknown",fail=True)
    selected=studio("models","--image","shared","--video","shared","--voice","shared","--voice-id","v1")
    assert selected["steps"]["logo"]==selected["steps"]["portrait"]
    assert selected["steps"]["intro"]==selected["steps"]["outro"]
    assert studio("models")["voice_id"]=="v1" and studio("status")==before
    aip("presentation","studio","Two","open","--commit",version,fail=True)
    project=Path(studio("open","--commit",version)["model"])
    assert project.is_file()
    studio("make","character","source",fail=True)
    studio("make","--allow-remote","character","generate",fail=True)
    assert not (root/"called").exists()
    studio("make","--allow-remote","character","source")
    assert (root/"called").exists()
    assert (project.parent/"assets/character/studio_source.png").is_file()
    studio("make","voice","check","--word","行锁","--samples","1",fail=True)
    studio("make","--allow-remote","voice","check","--word","行锁","--samples","1")
    studio("make","character","avatar")
    studio("open","--commit",version)
    studio("collect","logo",fail=True)
    for role in ("voice","portrait","brand"):
        step=studio("status")["steps"][role]
        if not step["confirmed"]:
            studio("confirm",role,step["candidate"])
    assert not studio("collect","logo")["steps"]["logo"]["confirmed"]
    print("PASS: unified model selection, revision, offline provider bridge and candidate")
