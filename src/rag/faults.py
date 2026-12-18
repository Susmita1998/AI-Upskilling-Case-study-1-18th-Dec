"""Failure injection. The switches sit INSIDE the real call sites (embedding, re-ranker, model call), so the production
fallback code is what runs when a fault is active. Faults are for demos and tests only."""
import time

ACTIVE: set[str] = set()
NAMES = ("reranker", "reranker-timeout", "dense", "llm-primary", "llm-all")


class InjectedFault(RuntimeError):
    pass


def check(name: str) -> None:
    if name in ACTIVE: raise InjectedFault(f"injected fault: {name}")


def delay(name: str, seconds: float) -> None:
    if name in ACTIVE: time.sleep(seconds)
