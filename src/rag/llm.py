"""Thin Claude client with explicit timeout/retries and stop_reason handling."""
import os
from pathlib import Path
import anthropic
from dotenv import load_dotenv
from . import config

load_dotenv(Path(__file__).resolve().parents[2] / ".env")   # real env vars win; .env is gitignored
OPENROUTER_BASE_URL = "https://openrouter.ai/api"


def client() -> anthropic.Anthropic:
    # Key comes from OPEN_ROUTER_APIKEY (env or .env). Legacy ANTHROPIC_AUTH_TOKEN / ANTHROPIC_BASE_URL still work as a fallback.
    key = os.environ.get("OPEN_ROUTER_APIKEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
    base = os.environ.get("OPEN_ROUTER_APIKEY") and OPENROUTER_BASE_URL or os.environ.get("ANTHROPIC_BASE_URL") or OPENROUTER_BASE_URL
    return anthropic.Anthropic(auth_token=key, base_url=base, timeout=config.MODEL_TIMEOUT_S, max_retries=config.MODEL_RETRIES)


def cost(model: str, in_tok: int, out_tok: int) -> float:
    pi, po = config.PRICES[model]
    return (in_tok * pi + out_tok * po) / 1e6
