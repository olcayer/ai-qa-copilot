import hashlib
import math
import os
from contextlib import nullcontext

import json
import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from apps.api.app.catalog import store
from apps.api.app.main import app
from apps.api.app.retrieval import evaluation, manage, ranking, semantic
from apps.api.app.retrieval.keyword import words


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("QA_MIN_COSINE", "0.30")
    monkeypatch.setenv("QA_FIXTURES", "1")
    monkeypatch.setenv("QA_ENABLE_EURI", "1")
    monkeypatch.setenv("EURI_API_KEY", "mock")
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", lambda *a, **kw: pytest.fail("Unexpected request"))


def request(**params):
    return TestClient(app).post("/api/v1/recommendations", json={
        "requirement_id": "REQ-001", "method": "semantic", **params})


def test_disabled_and_validation():
    result = request(query="email aliases").json()
    assert result["fallback"] and result["method"] == "keyword"
    assert result["matches"][0]["area"] == "Validation"
    assert request(method="unknown").status_code == 422


@pytest.mark.parametrize("status", [429, 500, 200])
def test_bad_provider(monkeypatch, status):
    def post(self, request, **kwargs):
        return httpx.Response(status, request=request,
                              json={"model": semantic.MODEL, "data": [{"index": 0, "embedding": [0]}]})
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", post)
    with pytest.raises(semantic.Unavailable):
        semantic.embed(["demo"])


def mock_vector(text):
    # Deterministic token overlap for plumbing tests only.
    vector = [0] * semantic.DIM
    for word in words(text):
        vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % semantic.DIM] += 1
    length = math.hypot(*vector)
    return [v / length for v in vector]


@pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Requires Docker")
def test_pgvector(monkeypatch, capsys):
    batches = []

    def post(self, request, **kwargs):
        assert str(request.url) == "https://api.euron.one/api/v1/euri/embeddings"
        assert request.headers["authorization"] == "Bearer mock"
        body = json.loads(request.content)
        assert body["dimensions"] == 1024 and body["model"] == "euri-embedding"
        batches.append(len(body["input"]))
        data = [{"index": i, "embedding": mock_vector(t)} for i, t in enumerate(body["input"])]
        return httpx.Response(200, request=request,
                              json={"model": semantic.MODEL, "data": data[::-1]})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", post)
    monkeypatch.delenv("QA_FIXTURES")
    with store.connect() as db:
        db.execute(manage.SCHEMA.replace("CREATE TABLE IF NOT EXISTS", "CREATE TEMP TABLE"))
        monkeypatch.setattr(store, "connect", lambda: nullcontext(db))
        catalog = store.read_catalog()
        cases = catalog["cases"]
        assert request().json()["fallback"] and not batches
        assert semantic.index(db, cases) == 30
        assert semantic.index(db, cases) == 0
        assert batches == [30]
        db.execute(evaluation.CACHE.replace("CREATE TABLE IF NOT EXISTS", "CREATE TEMP TABLE"))
        with pytest.raises(semantic.Unavailable):
            manage.evaluate(db, catalog, True)
        manage.evaluate(db, catalog, True, approve=True)
        manage.evaluate(db, catalog, True)
        report = capsys.readouterr().out
        print("MOCK ONLY", report)
        assert report.count("held hybrid Recall@5") == 2
        assert report.count("semantic Recall@5") == 4
        assert batches == [30, 40]
        result = request(query=cases[0]["title"], limit=1).json()
        assert result["method"] == "semantic"
        assert [m["id"] for m in result["matches"]] == ["TC-001"]
        assert request(query="zzyzx").json() == {"method": "semantic", "matches": []}
        cases[0]["revision"] += 1
        cases[1]["expected"] = "Changed"
        assert semantic.index(db, cases) == 2
        assert request().json()["fallback"]
        assert batches[-1] == 2
        semantic.index(db, store.fixture()["cases"])

        def timeout(*args, **kwargs):
            raise httpx.ReadTimeout("offline")
        monkeypatch.setattr(httpx.HTTPTransport, "handle_request", timeout)
        assert request().json()["matches"] == request(method="keyword").json()["matches"]
        assert request(method="hybrid").json()["fallback"]


def test_rrf_and_filtering():
    a, b, c = [{"id": key, "score": score} for key, score in zip("ABC", [2, 1, 0.8])]
    results = ranking.fuse([a, b], [c, b])
    assert [r["id"] for r in results] == ["B", "A", "C"]
    assert results[0]["score"] == pytest.approx(2 / 62)
    assert ranking.select("hybrid", [b], [c], 0.81, 2) == []
    assert ranking.select("semantic", [], [c], 0.8, 1) == [c]


def test_hybrid_api(monkeypatch):
    monkeypatch.setattr(semantic, "search", lambda cases, text: [{**cases[0], "score": 0.7}])
    monkeypatch.setenv("QA_MIN_COSINE", "0.71")
    assert request(method="hybrid", query="zzyzx").json() == {"method": "hybrid", "matches": []}
    monkeypatch.setenv("QA_MIN_COSINE", "0.70")
    result = request(method="hybrid", limit=1).json()
    assert result["method"] == "hybrid" and len(result["matches"]) == 1
    assert result["matches"][0]["id"] == "TC-001"


def test_metrics_and_splits():
    groups = evaluation.examples(store.fixture())
    assert len({q for group in groups.values() for q, _ in group}) == 40
    rows = [(["A", "B"], [{"id": "C"}, {"id": "A"}], []), ([], [{"id": "C"}], [])]
    assert evaluation.metrics(rows, "keyword", 0, 1) == (0.25, 1, 0.5, 0.2, 0.5)
