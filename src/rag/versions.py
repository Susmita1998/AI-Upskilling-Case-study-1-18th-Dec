"""Immutable pipeline folders: pipelines/<v>/ holds config, prompt, chunks, index and a hashed manifest."""
import hashlib, json, time
from pathlib import Path
import numpy as np
from . import config

FILES = ["config.json", "prompt.txt", "chunks.jsonl", "embeddings.npy"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pdir(v: str) -> Path:
    return config.PIPELINES_DIR / v


def active_version() -> str:
    return (config.PIPELINES_DIR / "ACTIVE").read_text().strip()


def verify(v: str) -> None:
    m = json.loads((pdir(v) / "manifest.json").read_text())
    for f, h in m["files"].items():
        if sha(pdir(v) / f) != h: raise RuntimeError(f"pipeline {v}: hash mismatch for {f}")


class Pipeline:
    def __init__(self, v: str, check: bool = True, allow_draft: bool = False):
        self.v = v; d = pdir(v)
        if not (d / "manifest.json").exists() and not allow_draft: raise RuntimeError(f"pipeline {v} is not frozen")
        if check and (d / "manifest.json").exists(): verify(v)
        self.cfg = json.loads((d / "config.json").read_text())
        self.prompt = (d / "prompt.txt").read_text()
        self.chunks = [json.loads(l) for l in (d / "chunks.jsonl").read_text().splitlines()]
        self.emb = np.load(d / "embeddings.npy")
        self.by_id = {c["chunk_id"]: c for c in self.chunks}
        self.extra = {}          # lazily built indexes (BM25) for v2


def freeze(v: str, **updates) -> dict:
    d = pdir(v); cfg = json.loads((d / "config.json").read_text())
    for k, val in updates.items():
        cfg[k] = val if not isinstance(val, dict) else {**cfg.get(k, {}), **val}
    (d / "config.json").write_text(json.dumps(cfg, indent=1))
    from .embed import model_revision
    man = dict(version=v, frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S"), files={f: sha(d / f) for f in FILES},
               models={"embed": {cfg["embed_model"]: dict(name=config.EMBED_MODELS[cfg["embed_model"]], revision=model_revision(cfg["embed_model"]))}})
    if cfg.get("rerank"):
        man["models"]["rerank"] = config.RERANKERS[cfg["rerank"]]
    (d / "manifest.json").write_text(json.dumps(man, indent=1)); return man


_CACHE: dict = {}


def load(v: str) -> "Pipeline":
    """Cached by manifest content: verified once, but ACTIVE is still read on every request."""
    key = (v, (pdir(v) / "manifest.json").read_text())
    if key not in _CACHE: _CACHE.clear(); _CACHE[key] = Pipeline(v)
    return _CACHE[key]


def audit(rec: dict) -> None:
    config.AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(config.AUDIT_PATH, "a") as f: f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **rec}) + "\n")


def rollback(to: str, reason: str, who: str) -> dict:
    """Verify the target's hashes, switch the pointer, write an audit line. Access filters live in code, not in the version, so they are unchanged."""
    if not (pdir(to) / "manifest.json").exists(): raise SystemExit(f"{to} is not a frozen pipeline")
    verify(to); old = active_version()
    (config.PIPELINES_DIR / "ACTIVE").write_text(to + "\n")
    rec = dict(event="switch", who=who, **{"from": old, "to": to}, reason=reason); audit(rec); return rec
