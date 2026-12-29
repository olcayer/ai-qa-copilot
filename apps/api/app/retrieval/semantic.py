import hashlib
import json
import math
import os

import httpx2
from openai import OpenAI, OpenAIError

BASE_URL = "https://api.euron.one/api/v1/euri"

MODEL = "euri-embedding"
DIM = 1024



class Unavailable(Exception):
    pass


def embed(texts):
    key = os.getenv("EURI_API_KEY")
    if not key:
        raise Unavailable("Missing EURI_API_KEY")
    try:
        with OpenAI(api_key=key, base_url=BASE_URL, max_retries=0, timeout=60,
                    http_client=httpx2.Client(follow_redirects=False)) as client:
            response = client.embeddings.create(model=MODEL, input=texts, dimensions=DIM,
                                                encoding_format="float")
        payload = response.model_dump()
        rows = sorted(payload["data"], key=lambda row: row["index"])
        if payload["model"] != MODEL or [r["index"] for r in rows] != list(range(len(texts))):
            raise ValueError
        vectors = [row["embedding"] for row in rows]
        for v in vectors:
            if (not isinstance(v, list) or len(v) != DIM or
                    not all(type(x) in (int, float) and math.isfinite(x) for x in v)
                    or not 0.99 < math.hypot(*v) < 1.01):
                raise ValueError
        return vectors
    except (OpenAIError, httpx2.HTTPError, AttributeError, ValueError, TypeError, KeyError, OverflowError):
        raise Unavailable("Embedding request failed or response invalid") from None


def identity(case):
    text = "\n".join([case["area"], case["title"], ", ".join(case["tags"]),
                      *case["steps"], case["expected"]])
    return (case["id"], case["revision"], hashlib.sha256(text.encode()).hexdigest()), text


def missing(db, cases):
    stored = set(db.execute("""
        SELECT case_id, revision, content_hash FROM qa_embeddings
        WHERE model=%s AND dimensions=%s
    """, (MODEL, DIM)))
    return [(key, text) for key, text in map(identity, cases) if key not in stored]


def index(db, cases):
    pending = missing(db, cases)
    if pending:
        vectors = embed([text for _, text in pending])
        with db.cursor() as cur:
            cur.executemany("""
                INSERT INTO qa_embeddings (case_id, revision, content_hash, model, dimensions, embedding)
                VALUES (%s,%s,%s,%s,%s,%s::vector)
                ON CONFLICT (case_id, model, dimensions) DO UPDATE SET
                revision=excluded.revision, content_hash=excluded.content_hash, embedding=excluded.embedding
            """, [(*key, MODEL, DIM, json.dumps(v)) for (key, _), v in zip(pending, vectors, strict=True)])
    return len(pending)


def rank(db, cases, vector, limit=5):
    by_id = {c["id"]: c for c in cases}
    keys = [identity(c)[0] for c in cases]
    rows = db.execute("""
        SELECT case_id, 1 - (embedding <=> %s::vector) AS score
        FROM qa_embeddings JOIN unnest(%s::text[], %s::int[], %s::text[])
          AS current_cases(case_id, revision, content_hash)
          USING (case_id, revision, content_hash)
        WHERE model=%s AND dimensions=%s
        ORDER BY score DESC, case_id
    """, (json.dumps(vector), *[list(col) for col in zip(*keys)], MODEL, DIM)).fetchall()
    if len(rows) != len(cases):
        raise Unavailable("Incomplete index")
    return [{**by_id[key], "score": score} for key, score in rows[:limit]]


def search(cases, text):
    from ..catalog.store import connect
    if os.getenv("QA_FIXTURES") == "1" or os.getenv("QA_ENABLE_EURI") != "1":
        raise Unavailable("Disabled")
    with connect() as db:
        if missing(db, cases):
            raise Unavailable("Reindex required")
        return rank(db, cases, embed([text])[0], len(cases))
