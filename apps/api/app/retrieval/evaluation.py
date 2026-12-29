"""Offline comparison with an explicit opt-in for missing synthetic vectors."""
import json
from statistics import mean

from ..catalog.store import ROOT
from . import ranking, semantic

CACHE = """
CREATE TABLE IF NOT EXISTS qa_eval_vectors (
    model text, dimensions integer, query text, embedding vector(1024) NOT NULL,
    PRIMARY KEY (model, dimensions, query)
)
"""


def examples(catalog):
    def load(name):
        return json.loads((ROOT / "evals" / name).read_text())

    labels = load("labels.json")
    extra = load("optimization.json")
    original = {r["id"]: r["title"] + " " + r["description"] for r in catalog["requirements"]}
    tuning = [(text, labels[key]) for group in (original, load("paraphrases.json"))
              for key, text in group.items()]
    tuning.extend((text, []) for text in extra["tuning_unrelated"])
    held = [(text, labels[key]) for key, texts in extra["held_out"].items() for text in texts]
    return {"tuning": tuning, "held": held}


def cached(db, texts, approve):
    db.execute(CACHE)
    model = (semantic.MODEL, semantic.DIM)
    vectors = {text: json.loads(value) for text, value in db.execute(
        "SELECT query, embedding::text FROM qa_eval_vectors WHERE model=%s AND dimensions=%s", model)}
    missing = sorted(set(texts) - vectors.keys())
    if missing:
        if not approve:
            raise semantic.Unavailable(f"{len(missing)} missing query vectors. Approval required.")
        for text, vector in zip(missing, semantic.embed(missing), strict=True):
            db.execute("INSERT INTO qa_eval_vectors VALUES (%s,%s,%s,%s::vector)",
                       (*model, text, json.dumps(vector)))
        return cached(db, texts, False)
    return vectors


def metrics(rows, method, cutoff, minimum):
    covered, false_hits, quality = [], [], []
    for labels, lex, dense in rows:
        matches = ranking.select(method, lex, dense, cutoff, minimum)
        ranks = [i for i, item in enumerate(matches, 1) if item["id"] in labels]
        if labels:
            covered.append((len(ranks)/len(labels), len(ranks)/5, 1/ranks[0] if ranks else 0))
            quality.append(2 * len(ranks) / (len(labels) + len(matches)))
        else:
            false_hits.append(len(matches))
            quality.append(float(not matches))
    return (mean(quality), sum(false_hits), *map(mean, zip(*covered)))


def tune(rows):
    # Only tuning scores determine the candidates. Break ties toward fewer false hits.
    cuts = sorted({round(m["score"], 3) for _, _, dense in rows for m in dense[:5]} | {1.0})
    mins = range(1, 2 + max((m["score"] for _, lex, _ in rows for m in lex), default=0))

    def objective(method, cut, minimum):
        quality, hits, recall, *_ = metrics(rows, method, cut, minimum)
        return quality, -hits, recall

    cutoff = max(cuts, key=lambda c: objective("semantic", c, 1))
    minimum = max(mins, key=lambda m: objective("hybrid", cutoff, m))
    return cutoff, minimum


def evaluate(db, catalog, compare, approve=False):
    groups = examples(catalog)
    cases = catalog["cases"]
    if compare:
        if semantic.missing(db, cases):
            raise semantic.Unavailable("Run index first")
        vectors = cached(db, [q for rows in groups.values() for q, _ in rows], approve)
    cutoff, minimum = 0, 1
    for name, examples_set in groups.items():
        rows = [(labels, ranking.lexical(q, cases),
                 semantic.rank(db, cases, vectors[q], len(cases)) if compare else [])
                for q, labels in examples_set]
        if compare and name == "tuning":
            cutoff, minimum = tune(rows)
            print("Selected cosine minimum", cutoff, "hybrid keyword minimum", minimum)
        if compare:
            quality, hits, recall, precision, mrr = metrics(rows, "semantic", 0.30, 1)
            print(name, "previous cutoff 0.30", f"recall {recall:.1%} precision {precision:.1%}",
                  f"MRR {mrr:.3f} unrelated hits {hits} objective {quality:.3f}")
        for method in (["keyword", "semantic", "hybrid"] if compare else ["keyword"]):
            quality, hits, recall, precision, mrr = metrics(rows, method, cutoff, minimum)
            print(name, method, f"Recall@5 {recall:.1%} Precision@5 {precision:.1%} MRR {mrr:.3f}",
                  "unrelated hits", hits, f"objective {quality:.3f}")
