from functools import lru_cache
from . import config, faults


@lru_cache(maxsize=2)
def model(key: str):
    from sentence_transformers import CrossEncoder
    return CrossEncoder(config.RERANKERS[key], max_length=512)


USE_CACHE = False      # only the offline ablation turns this on; latency is always measured with it off
_CACHE: dict = {}


def scores(key: str, query: str, texts: list[str]) -> list[float]:
    if not texts: return []
    if USE_CACHE:
        miss = [t for t in texts if (key, query, t) not in _CACHE]
        for t, sc in zip(miss, _scores(key, query, miss)): _CACHE[(key, query, t)] = sc
        return [_CACHE[(key, query, t)] for t in texts]
    return _scores(key, query, texts)


def _scores(key, query, texts):
    if not texts: return []
    faults.check("reranker"); faults.delay("reranker-timeout", 4.0)
    return [float(x) for x in model(key).predict([(query, t) for t in texts], batch_size=16, show_progress_bar=False)]
