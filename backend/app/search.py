"""BM25 keyword ranking, one passage per non-empty line. No embeddings or LLM."""
import math, re
from collections import Counter

STOP = set("a an and are as at be by did do does for from has have in is it of on or the to was were what when with".split())

def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[^\W_]+", text.casefold()) if t not in STOP]

def rank(query: str, passages: list[dict], limit: int = 5) -> list[dict]:
    terms = set(tokens(query))
    docs = [Counter(tokens(p["text"])) for p in passages]
    if not terms or not docs:
        return []
    avg = sum(sum(d.values()) for d in docs) / len(docs) or 1
    df = {t: sum(t in d for d in docs) for t in terms}
    hits = []
    for p, d in zip(passages, docs):
        size = sum(d.values())
        score = sum(math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5)) * d[t] * 2.2
                    / (d[t] + 1.2 * (0.25 + 0.75 * size / avg)) for t in terms if d[t])
        if score > 0:
            hits.append({**p, "relevance": round(score, 3)})
    return sorted(hits, key=lambda h: -h["relevance"])[:limit]
