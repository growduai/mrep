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
    def goal(*args):
        return json.loads(call("goal","--person","Alice",*args))
    source=root/"source.txt"
    source.write_text("one two three")
    spec=root/"spec.json"
    spec.write_text(json.dumps({"objective":"word count","targets":[{"kind":"document","operation":"text.word_count","json_keys":["words"]}]}))
    key=goal("create",str(spec),str(source))["id"]
    goal("schedule",key,"--every","1","--runs","2")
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
    goal("resume",key)
    worker=subprocess.Popen([str(binary),"--workspace",str(root),"goal","--person","Alice","worker","--poll","1"])
    try:
        for _ in range(30):
            time.sleep(0.35)
            try:
                item=goal("show",key)
            except subprocess.CalledProcessError as exc:
                if 'E_BUSY' not in exc.stderr:
                    raise
                continue
            if item["status"]=="completed":
                break
        assert item["status"]=="completed",item
        assert json.loads(Path(item["evidence"][0]["path"]).read_text())["words"]==3
        assert goal("experience")[0]["verified"]==2
        print("PASS goal CLI")
    finally:
        worker.send_signal(signal.SIGINT)
        worker.wait(timeout=8)
