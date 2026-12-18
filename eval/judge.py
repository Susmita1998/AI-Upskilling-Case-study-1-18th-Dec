"""LLM judge (Haiku 5.5): (a) does the cited chunk support each claim, (b) which expected facts does the draft cover.
Same model family as the answer model: a stated limitation. Validated against hand labels before its scores are trusted."""
import json
from concurrent.futures import ThreadPoolExecutor
from rag import config, llm

SUP = {"type": "object", "additionalProperties": False, "required": ["supported"], "properties": {"supported": {"type": "boolean"}}}
COV = {"type": "object", "additionalProperties": False, "required": ["covered"], "properties": {"covered": {"type": "array", "items": {"type": "boolean"}}}}


def _ask(system, user, schema):
    c = llm.client().with_options(timeout=30)
    r = c.messages.create(model=config.FAST_MODEL, max_tokens=800, system=system, messages=[{"role": "user", "content": user}],
                          output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}})
    return json.loads(next(b.text for b in r.content if b.type == "text")), llm.cost(config.FAST_MODEL, r.usage.input_tokens, r.usage.output_tokens)


def claim_supported(claim: str, source: str):
    return _ask("You check whether a source text supports a claim. supported=true only if the claim is stated in, or directly follows from, the source text. "
                "The source block includes attribute metadata (product, version, date, type) as well as its text; claims may rely on both. "
                "Extra details in the claim that neither the attributes nor the text contain make it false.",
                f"<source>\n{source}\n</source>\n<claim>\n{claim}\n</claim>", SUP)


def facts_covered(draft: str, facts: list[str]):
    return _ask("For each expected fact, say whether the draft states it (same meaning is enough). Return one boolean per fact, in order.",
                f"<draft>\n{draft}\n</draft>\n<expected_facts>\n" + "\n".join(f"{i+1}. {f}" for i, f in enumerate(facts)) + "\n</expected_facts>", COV)


def pmap(fn, items, workers=4):
    with ThreadPoolExecutor(workers) as ex: return list(ex.map(fn, items))
