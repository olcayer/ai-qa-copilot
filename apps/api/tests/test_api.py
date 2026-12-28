import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from apps.api.app.main import app
from apps.api.app.catalog.store import read_catalog, fixture, ROOT

client = TestClient(app)
base = "/api/v1/"


@pytest.fixture(autouse=True)
def catalog(monkeypatch):
    if os.getenv("TEST_POSTGRES") != "1":
        monkeypatch.setenv("QA_FIXTURES", "1")
    else:
        monkeypatch.delenv("QA_FIXTURES", raising=False)
        assert read_catalog() == fixture()


def search(**kwargs):
    return client.post(base + "recommendations", json={"requirement_id": "REQ-001", **kwargs})


def test_health():
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").json()["cases"] == 30


def test_outage():
    def offline():
        raise psycopg.Error()
    app.dependency_overrides[read_catalog] = offline
    try:
        assert client.get("/health/ready").status_code == 503
        assert client.get("/health/live").status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_catalog():
    page = client.get(base + "requirements?offset=1&limit=1").json()
    assert page["total"] == 9 and page["items"][0]["id"] == "REQ-002"
    cases = fixture()["cases"]
    assert len({case["id"] for case in cases}) == 30
    for case in cases:
        assert client.get(base + "test-cases/" + case["id"]).json() == case
    assert client.get(base + "test-cases/missing").status_code == 404


def test_ranking():
    matches = search().json()["matches"]
    assert matches == sorted(matches, key=lambda m: (-m["score"], m["id"]))
    assert search(limit=1).json()["matches"] == matches[:1]
    assert search(query="FOUR failures").json()["matches"][0]["id"] == "TC-002"
    assert not search(query="banana").json()["matches"]
    assert not search(requirement_id="REQ-009").json()["matches"]


def test_validation():
    assert search(limit=31).status_code == 422
    assert search(query="x" * 81).status_code == 422
    assert search(requirement_id="missing").status_code == 404


def test_baseline():
    import json
    labels = json.loads((ROOT / "evals/labels.json").read_text())
    recalls, ranks = [], []
    for key, relevant in labels.items():
        results = search(requirement_id=key).json()["matches"]
        ids = [m["id"] for m in results]
        if not relevant:
            assert not ids
            continue
        recalls.append(len(set(ids) & set(relevant)) / len(relevant))
        ranks.append(next(i for i, item in enumerate(ids, 1) if item in relevant))
    print("Mean Recall@5", sum(recalls)/len(recalls), "First relevant ranks", ranks)
    assert min(recalls) >= 0.6
