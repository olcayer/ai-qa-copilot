"""Ranking policies shared by the API and offline evaluation."""
import os

from . import keyword


def lexical(text, cases):
    return keyword.rank({"title": text, "description": ""}, cases, limit=len(cases))


def fuse(lex, dense, k=60):
    scores = {}
    items = {}
    for ranking in (lex, dense):
        for position, item in enumerate(ranking, 1):
            key = item["id"]
            items[key] = item
            scores[key] = scores.get(key, 0) + 1 / (k + position)
    order = sorted(scores, key=lambda key: (-scores[key], key))
    return [{**items[key], "score": scores[key]} for key in order]


def select(method, lex, dense, cutoff, keyword_min, limit=5):
    if method == "keyword":
        return lex[:limit]
    relevant = [item for item in dense if item["score"] >= cutoff]
    if method == "semantic":
        return relevant[:limit]
    strong = [item for item in lex if item["score"] >= keyword_min]
    return fuse(strong, relevant)[:limit]


def settings():
    # Defaults selected on the tuning split in evals/optimization.json.
    try:
        cutoff = float(os.getenv("QA_MIN_COSINE", "0.689"))
        minimum = int(os.getenv("QA_HYBRID_MIN_KEYWORD", "1"))
    except ValueError:
        return 0.689, 1
    return (cutoff if -1 <= cutoff <= 1 else 0.689, minimum if minimum >= 1 else 1)
