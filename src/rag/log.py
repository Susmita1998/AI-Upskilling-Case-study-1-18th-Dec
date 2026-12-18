"""Append-only JSONL query log (R13): latency per stage, retrieved sources, confidence, route, cost, fallback path."""
import json, time, uuid
from . import config


def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


def write(rec: dict, path=None) -> None:
    path = path or config.LOG_PATH; path.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **rec}
    with open(path, "a") as f: f.write(json.dumps(rec) + "\n")
