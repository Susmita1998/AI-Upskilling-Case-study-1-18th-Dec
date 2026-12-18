"""Central settings. Credentials are read from the environment only, never stored."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS_DIR = ROOT / "corpus" / "docs"
PIPELINES_DIR = ROOT / "pipelines"
LOG_PATH = ROOT / "logs" / "queries.jsonl"
AUDIT_PATH = ROOT / "logs" / "audit.jsonl"

# Router models (decision C2, amended: Opus is blocked by the org guardrail on this API route).
FAST_MODEL = "claude-haiku-5-5"
STRONG_MODEL = "claude-sonnet-5-5"
# $ per million tokens (input, output), confirmed from the claude-api skill in Phase 0.
PRICES = {FAST_MODEL: (0.10, 0.50), STRONG_MODEL: (2.00, 10.00)}

MODEL_TIMEOUT_S = 8.0     # explicit: SDK default is 10 min
MODEL_RETRIES = 0         # explicit: SDK default is 2, which would triple the wait
MAX_TOKENS = 4000

EMBED_MODELS = {
    "bge-small": "BAAI/bge-small-en-v1.5",
    "e5-small": "intfloat/e5-small-v2",
    "bge-base": "BAAI/bge-base-en-v1.5",
}
RERANKERS = {
    "minilm": "cross-encoder/ms-marco-MiniLM-L-6-v2",
    "bge-reranker": "BAAI/bge-reranker-base",
}

# Router cost ceiling: above this daily spend (from logs/queries.jsonl), the "complex" rule falls back to the cheap model.
# High-risk and conflict rules never downgrade. Overridable for demos with RAG_DAILY_LIMIT_USD.
import os
DAILY_COST_LIMIT_USD = float(os.environ.get("RAG_DAILY_LIMIT_USD", "1.00"))
