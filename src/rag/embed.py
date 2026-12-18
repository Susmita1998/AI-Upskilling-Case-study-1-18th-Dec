"""Dense embeddings with the query/passage prefixes each model expects."""
from functools import lru_cache
import numpy as np
from . import config, faults

PREFIX = {   # (query prefix, passage prefix)
    "bge-small": ("Represent this sentence for searching relevant passages: ", ""),
    "bge-base": ("Represent this sentence for searching relevant passages: ", ""),
    "e5-small": ("query: ", "passage: "),
}


@lru_cache(maxsize=4)
def model(key: str):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(config.EMBED_MODELS[key])


def embed_passages(key: str, texts: list[str]) -> np.ndarray:
    p = PREFIX[key][1]
    return model(key).encode([p + t for t in texts], batch_size=32, normalize_embeddings=True, show_progress_bar=False).astype("float32")


def embed_query(key: str, q: str) -> np.ndarray:
    faults.check("dense")
    return model(key).encode([PREFIX[key][0] + q], normalize_embeddings=True, show_progress_bar=False)[0].astype("float32")


def model_revision(key: str) -> str:
    name = config.EMBED_MODELS[key].replace("/", "--")
    ref = __import__("pathlib").Path.home() / ".cache/huggingface/hub" / f"models--{name}" / "refs" / "main"
    return ref.read_text().strip() if ref.exists() else "unknown"
