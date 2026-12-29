import json
import os
from contextlib import nullcontext
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient

from apps.api.app import coverage
from apps.api.app.catalog import store
from apps.api.app.main import app
from apps.api.app.routes import coverage as routes

client = TestClient(app)
path = "/api/v1/requirements/REQ-001/coverage"
headers = {"X-QA-Review": "1"}


def proposals():
    return {"drafts": [
        dict(kind=kind, scenario=scenario, steps=[step], expected=expected, risk="high",
             recommendation="Verify lock timing to reduce accidental denial of access.", sources=["TC-001"])
        for kind, scenario, step, expected in [
            ("positive", "Sign in after an idle interval", "Wait before a valid login", "Allow access"),
            ("negative", "Retry from a second browser", "Retry during lockout", "Reject access"),
            ("boundary", "Concurrent final attempts", "Submit two attempts together", "Lock once"),
        ]]}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("QA_FIXTURES", "1")
    monkeypatch.setenv("QA_ENABLE_CHAT", "1")
    monkeypatch.setenv("EURI_API_KEY", "mock")
    monkeypatch.setenv("QA_ENABLE_EURI", "0")
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request",
                        lambda *a, **kw: pytest.fail("Unexpected network access"))
    routes.pending.clear()


def test_chat_contract(monkeypatch):
    def reply(self, request, **kwargs):
        assert str(request.url) == "https://api.euron.one/api/v1/euri/chat/completions"
        body = json.loads(request.content)
        assert body["model"] == "gpt-4.1-mini"
        context = json.loads(body["messages"][1]["content"])
        assert 1 <= len(context["cases"]) <= 5
        assert all(c["id"] <= "TC-005" for c in context["cases"])
        assert "tools" not in body
        return httpx2.Response(200, request=request, json={"choices": [
            {"index": 0, "finish_reason": "stop",
             "message": {"role": "assistant", "content": json.dumps(proposals())}}]})
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", reply)
    result = client.post(path, headers=headers).json()
    assert result["status"] == "ready" and result["method"] == "keyword"
    assert len(result["drafts"]) == 3
    assert client.get(path).json() == {"approved": []}


def test_tools_and_insufficient_context():
    assert client.post(path).status_code == 403
    assert client.post(path, headers={**headers, "Origin": "https://example.org"}).status_code == 403
    assert client.post(path.replace("001", "999"), headers=headers).status_code == 404
    assert client.post(path.replace("001", "009"), headers=headers).json()["status"] == "insufficient_context"
    with pytest.raises(ValueError):
        coverage.get_test_case_details("TC-002", [{"id": "TC-001"}])


def test_provider_failure(monkeypatch):
    def unavailable(*a, **kw):
        return httpx2.Response(503, json={"error": {"message": "internal"}})
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", unavailable)
    result = client.post(path, headers=headers).json()
    assert result["status"] == "provider_unavailable" and result["existing"] and not result["drafts"]
    monkeypatch.setenv("QA_ENABLE_CHAT", "0")
    assert client.post(path, headers=headers).json()["status"] == "disabled"


@pytest.mark.parametrize("fault", ["unknown", "outside", "claim", "malformed", "invalid_kind",
                                  "embedded", "extra", "empty"])
def test_ai_evaluation_rejects_unsafe_drafts(monkeypatch, fault):
    payload = proposals()
    draft = payload["drafts"][0]
    changes = {
        "unknown": {"sources": ["TC-999"]}, "outside": {"sources": ["TC-030"]},
        "claim": {"recommendation": "Confirmed defect in login"},
        "invalid_kind": {"kind": "other"},
        "embedded": {"expected": "See TC-030"}, "extra": {"approved": True}, "empty": {"steps": []}}
    draft.update(changes.get(fault, {}))
    monkeypatch.setattr(coverage, "generate", lambda *a: "{" if fault == "malformed" else json.dumps(payload))
    report = client.post(path, headers=headers).json()
    assert report["status"] == "invalid_response" and not report["drafts"] and not routes.pending


@pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Requires Docker")
def test_approval(monkeypatch):
    monkeypatch.delenv("QA_FIXTURES")
    payload = proposals()
    payload["drafts"][0] = pair()
    monkeypatch.setattr(coverage, "generate", lambda *a: json.dumps(payload))
    with store.connect() as db:
        db.execute(routes.SCHEMA.replace("CREATE TABLE IF NOT EXISTS", "CREATE TEMP TABLE"))
        monkeypatch.setattr(store, "connect", lambda: nullcontext(db))
        report = client.post(path, headers=headers).json()
        assert report["status"] == "ready"
        assert report["drafts"][0]["classification"] == "evidence_supported"
        blocked = report["drafts"][1]["id"]
        assert client.post(f"/api/v1/recommendations/{blocked}/accept", headers=headers,
                           json={"approved": True, "requirement_id": "REQ-001"}).status_code == 409
        key = report["drafts"][0]["id"]
        url = f"/api/v1/recommendations/{key}/accept"
        body = {"approved": True, "requirement_id": "REQ-001"}

        def save(**changes):
            return client.post(url, headers=headers, json={**body, **changes})

        assert save(approved=False).status_code == 403
        assert save(requirement_id="REQ-002").status_code == 404
        assert save(scenario="tampered").status_code == 422
        assert client.post(url.replace(key, str(uuid4())), headers=headers, json=body).status_code == 404
        assert client.get(path).json()["approved"] == []
        assert save().json() == save().json() == {"approved": True, "id": key}
        assert client.get(path).json()["approved"] == [report["drafts"][0]]
        assert len(store.read_catalog()["cases"]) == 30


def test_ai_evaluation_grounding_across_catalog(monkeypatch):
    """Score the evidence and every generated citation against independent labels."""
    data = store.fixture()
    labels = json.loads((store.ROOT / "evals/labels.json").read_text())
    def mock_chat(requirement, sources):
        payload = proposals()
        for draft in payload["drafts"]:
            draft["sources"] = [sources[0]["id"]]
            draft["scenario"] = requirement["title"] + " " + draft["kind"]
        return json.dumps(payload)

    monkeypatch.setattr(coverage, "generate", mock_chat)
    citations = 0
    for requirement in data["requirements"]:
        result = coverage.analyse_test_coverage(requirement, data["cases"])
        retrieved = {case["id"] for case in result["existing"]}
        relevant = set(labels[requirement["id"]])
        assert retrieved <= relevant
        if not relevant:
            assert result["status"] == "insufficient_context" and not result["drafts"]
            continue
        assert len(result["drafts"]) == 3
        for draft in result["drafts"]:
            assert set(draft["sources"]) <= retrieved
            citations += len(draft["sources"])
    assert citations == 24

def pair():
    a, b = store.fixture()["cases"][:2]
    return dict(kind="boundary", scenario=a["title"] + " + " + b["title"],
                steps=a["steps"] + b["steps"], expected=a["expected"] + " | " + b["expected"],
                recommendation="Verify each cited case independently.", risk="high",
                sources=[a["id"], b["id"]])


def test_variable_count_and_support(monkeypatch):
    monkeypatch.setattr(coverage, "generate", lambda *a: '{"drafts":[]}')
    assert client.post(path, headers=headers).json()["status"] == "no_gaps"
    cases = store.fixture()["cases"]
    for field in ("expected", "scenario", "steps", "recommendation"):
        draft = pair()
        draft[field] = ["Wait 64 hours"] if field == "steps" else "Wait 64 hours"
        checked = coverage.validate(json.dumps({"drafts": [draft]}), cases[:2])[0]
        assert checked["classification"] == "requires_clarification"
        assert "64" in checked["reasons"][0]
    result = coverage.validate(json.dumps({"drafts": [pair(), pair()]}), cases[:2])
    assert all(d["classification"] == "potential_duplicate" for d in result)
    approved = dict(pair(), id="saved")
    assert coverage.validate(json.dumps({"drafts": [pair()]}), cases[:2], cases, [approved])[0]["duplicates"]


@pytest.mark.parametrize("index,expected,match", [
    (0, "potential_duplicate", "TC-005"), (1, "requires_clarification", None),
    (2, "potential_duplicate", "TC-005"), (3, "requires_clarification", None),
    (4, "requires_clarification", None), (5, "unsupported_or_contradictory", None),
    (6, "requires_clarification", None), (7, "requires_clarification", None),
    (8, "potential_duplicate", "TC-027"),
])
def test_phase3_replay(index, expected, match):
    records = (store.ROOT / "evals/phase3-live.jsonl").read_text().splitlines()
    r = json.loads(records[index // 3])
    draft = coverage.validate(r["response"], r["context"], store.fixture()["cases"])[index % 3]
    assert draft["classification"] == expected
    if match:
        assert any(match in ref for ref in draft["duplicates"])
    if index == 0:
        assert any("Draft 3" in ref for ref in draft["duplicates"])


def test_phase31_live_grounding():
    records = (store.ROOT / "evals/phase31-live.jsonl").read_text().splitlines()
    assert len(records) == 3
    count = 0
    for record in map(json.loads, records):
        sources = {s["id"]: s for s in record["context"]}
        for draft in coverage.validate(record["response"], record["context"], store.fixture()["cases"]):
            expected = [sources[key]["expected"] for key in draft["sources"]]
            assert draft["expected"].split(" | ") == expected
            if draft["classification"] == "evidence_supported":
                assert draft["regression_pair"] and not draft["reasons"] and not draft["duplicates"]
                count += 1
    assert count == 5


def test_unsupported_outcome_and_intent_paraphrase():
    from apps.api.app.grounding import duplicate, signature

    cases = store.fixture()["cases"]
    draft = dict(pair(), sources=["TC-003"], expected="Access is allowed")
    result = coverage.validate(json.dumps({"drafts": [draft]}), cases)[0]
    assert result["classification"] == "unsupported_or_contradictory"
    paraphrase = dict(scenario="Withdraw a join request", steps=["Rescind it"], expected="Link stops working")
    assert duplicate(signature(cases[15]), signature(paraphrase)) == "similar intent"
