"""Exercise the CLI against a disposable workspace and generated fixtures only."""
import subprocess, tempfile, json, sys, time, signal
from pathlib import Path
binary=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as temp:
    root=Path(temp)/"work"
    def call(*args):
        cmd=[str(binary),"--workspace",str(root),*args]
        return subprocess.check_output(cmd,text=True,stderr=subprocess.PIPE)
    call("workspace","init","--path",str(root))
    call("person","create","--name","Alice","--bio","example")
    call("person","create","--name","Bob","--bio","other")
    def goal(*args):
        return json.loads(call("goal","--person","Alice",*args))
    source=root/"source.txt"
    source.write_text("one two three")
    spec=root/"spec.json"
    spec.write_text(json.dumps({"objective":"word count","targets":[{"kind":"document","operation":"text.word_count","json_keys":["words"]}]}))
    key=goal("create",str(spec),str(source))["id"]
    def work(message):
        return call("chat", "Alice", "--model", "mock", "--message", "/work " + message)
    assert key in work("inbox")
    assert key in work(f"schedule {key} 1 2")
    goal("tick")
    item=goal("show",key)
    assert item["status"]=="blocked" and item["candidates"], item
    plugin=item["candidates"][0]
    name=plugin["id"]
    call("capability","install",plugin["path"])
    for perm in ("input.read","output.write"):
        call("capability","grant",name,perm)
    call("capability","enable",name)
    call("capability","person","Alice","load",name)
    # Scheduling is explicit authorization to continue after installation.
    def start(poll):
        return subprocess.Popen([str(binary), "--workspace", str(root), "goal",
                                 "--person", "Alice", "worker", "--also", "Bob",
                                 "--batch", "1", "--poll", str(poll)])

    def wait_for(status):
        for _ in range(80):
            time.sleep(0.25)
            try:
                item = goal("show", key)
            except subprocess.CalledProcessError as exc:
                if "E_BUSY" not in exc.stderr:
                    raise
                continue
            if item["status"] == status:
                return item
        raise AssertionError(f"goal did not reach {status}")

    first = start(60)
    try:
        wait_for("sleeping")
    finally:
        first.kill()
        first.wait(timeout=8)
    worker = start(1)
    try:
        item = wait_for("completed")
        time.sleep(1.4)
        assert json.loads(Path(item["evidence"][0]["path"]).read_text())["words"] == 3
        duration = int(sys.argv[2]) if len(sys.argv) > 2 else 0
        until = time.monotonic() + duration
        while time.monotonic() < until:
            time.sleep(min(10, max(0, until-time.monotonic())))
            assert worker.poll() is None, "worker exited"
    finally:
        worker.send_signal(signal.SIGINT)
        worker.wait(timeout=8)
    assert key in work("lessons")
    assert goal("experience")[0]["verified"] == 2
    assert goal("health")["errors"] == 0
    other = json.loads(call("goal", "--person", "Bob", "health"))
    assert other["polls"] >= 1 and other["advanced"] == 0, other
    print("PASS worker restart, person rotation, receipts", goal("health"))
    follow = goal("create",str(spec),str(source))["id"]
    assert follow in work("agenda")
    assert "required_actions" in work(f"estimate {follow}")
    assert goal("show",follow)["actions"] == 0
    assert key in work(f"after {follow} {key}")
    goal("tick")
    assert goal("show",follow)["status"] == "completed"
    assert follow in work(f"useful {follow}")
    assert "quality" in work("lessons")
    print("PASS agenda, preview, completion trigger and feedback")
