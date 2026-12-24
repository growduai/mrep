"""Shared workspace and task resolution. No production side effects."""
from pathlib import Path
import tomllib
import json
import re

CONFIG = Path(__file__).resolve().parents[1] / "config"
PATHS = {
    "repos": {"aik", "aim", "aid", "aiv", "aiu"},
    "content": {"root"}, "user": {"identity"}, "outputs": {"root"},
    "dependencies": {"node", "python"}, "workflow": {"task", "progress", "reviews"},
}
FIELDS = {**PATHS, "content": {"id", "root", "docs", "knowledge", "adapter", "site_base"}, "fonts": {"candidates"}}


def settings(path):
    path = path.resolve()
    cfg = {}
    for file in (path, path.with_name("local.toml")):
        if file != path and not file.exists():
            continue
        for group, values in tomllib.loads(file.read_text()).items():
            if group not in FIELDS or not isinstance(values, dict):
                raise ValueError(f"{file} 未知配置组或格式错误 {group}")
            for key, value in values.items():
                label = f"{file} {group}.{key}"
                if key not in FIELDS[group] or (file != path and key not in cfg.get(group, {})):
                    raise ValueError(f"未知配置 {label}")
                items = value if group == "fonts" else [value]
                if not isinstance(items, list) or not items or not all(
                        isinstance(v, str) and v.strip() for v in items):
                    raise ValueError(f"配置类型错误或为空 {label}")
                if key in PATHS.get(group, ()):
                    value = (file.parent / value).resolve()
                cfg.setdefault(group, {})[key] = value
    return cfg


def bind_person(cfg, expected=None, media=False):
    path = cfg["user"]["identity"]
    identity = json.loads(path.read_text(encoding="utf-8"))
    for key in ("user", "person"):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", str(identity.get(key, ""))) or not isinstance(identity[key], str):
            raise ValueError(f"无效身份字段 {key}")
    person = identity["person"]
    if expected is not None and expected != person:
        raise ValueError("人物不匹配")
    model = (path.parent / identity["model"]).resolve()
    data = json.loads(model.read_text(encoding="utf-8"))
    if data.get("person") != person:
        raise ValueError("人物不匹配")
    if media:
        voice = data.get("voice", {}).get("voice_id")
        if not isinstance(voice, str) or not voice.strip():
            raise ValueError("缺少 voice.voice_id")
        for name in ("avatar", "mascot"):
            rel = data.get("assets", {}).get(name)
            if not rel or not (model.parent / rel).is_file():
                raise ValueError(f"缺少形象资源 assets.{name}")
    user = dict(cfg["user"], id=identity["user"])
    if "tts_config" in identity:
        user["tts_config"] = (path.parent / identity["tts_config"]).resolve()
    return dict(cfg, person=dict(model=model, id=person), user=user)


def voice_config(cfg):
    path = cfg["user"].get("tts_config")
    if not path or not path.is_file() or not path.is_relative_to(cfg["user"]["identity"].parent):
        raise ValueError("tts_config 必须指向用户目录内的配置文件")
    settings = tomllib.loads(path.read_text(encoding="utf-8"))
    reference = settings.get("minimax", {}).get("credential")
    if not isinstance(reference, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", reference):
        raise ValueError("缺少有效的 MiniMax 凭据引用名")
    return path


def load_task(cfg, explicit=None):
    flow = cfg.get("workflow", {})
    path = explicit or flow.get("task")
    if not path:
        raise ValueError("缺少 workflow.task，请指定 --task")
    task = tomllib.loads(path.read_text())
    for key in ("collection", "variant"):
        if not isinstance(task.get(key), str) or not task[key].strip():
            raise ValueError(f"{path} 缺少有效的 {key}")
    unknown = task.keys() - {"collection", "variant", "sections", "person", "after", "include_video"}
    if unknown:
        raise ValueError(f"{path} 未知任务字段 {sorted(unknown)}")
    if type(task.get("include_video", True)) is not bool:
        raise ValueError(f"{path} include_video 必须是布尔值")
    if "sections" in task and (type(task["sections"]) is not int or task["sections"] < 1):
        raise ValueError(f"{path} sections 必须是正整数")
    if "after" not in task and "progress" in flow:
        state = tomllib.loads(flow["progress"].read_text())
        for key in (cfg["content"]["id"], task["collection"], task["variant"]):
            state = state.get(key, {})
            if not isinstance(state, dict):
                raise ValueError(f'{flow["progress"]} 进度格式错误 {key}')
        if state.keys() - {"after"}:
            raise ValueError(f'{flow["progress"]} 未知进度字段')
        if "after" in state:
            task["after"] = state["after"]
    return task
