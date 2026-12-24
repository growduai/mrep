"""中性端到端夹具读取辅助。"""
import json
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "v0.1.0"


def load_source():
    scenario = json.loads((FIXTURE / "scenarios.json").read_text(encoding="utf-8"))
    source = (FIXTURE / scenario["source"]["file"]).read_text(encoding="utf-8")
    lines = source.splitlines()
    title = lines[0].removeprefix("# ").strip()
    body = "\n".join(line for line in lines[1:] if not line.startswith("#")).strip()
    return {"title": title, "body": body}
