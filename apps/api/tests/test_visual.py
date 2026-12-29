import json

import pytest

from apps.api.app.catalog.store import ROOT
from apps.api.app.live.validation import evaluate

RECORDED = json.loads((ROOT / "evals/phase4-vision.json").read_text())


@pytest.mark.parametrize("name,count,status,verdict,case", [
    ("four", 4, "Active", "Expected behaviour", "TC-002"),
    ("five", 5, "Locked", "Expected behaviour", "TC-003"),
    ("defect", 5, "Active", "Potential defect", "TC-003"),
])
def test_replay(name, count, status, verdict, case):
    result = evaluate(RECORDED[name])
    assert result == evaluate({"attempts": count, "status": status})
    assert result["classification"] == verdict
    assert case in result["next"]
    assert RECORDED[name]["concern"] not in str(result)


@pytest.mark.parametrize("data", [
    None, {}, {"attempts": 5}, {"status": "Active"},
    {"attempts": True, "status": "Active"}, {"attempts": 5, "status": None},
    {"attempts": 6, "status": "Locked"}, {"attempts": "4 or 5", "status": "Active"},
    {"attempts": 4, "status": "Active or Locked"},
    {"attempts": 5, "status": "Active", "other_status": "Locked"},
    {**RECORDED["five"], "observation": "The count may be 5. Status unclear."},
    {**RECORDED["five"], "observation": RECORDED["five"]["observation"].replace("Locked", "Active")},
])
def test_ambiguous(data):
    result = evaluate(data)
    assert result["classification"] == "Insufficient evidence"
    assert "new image" in result["next"]


def test_early_lock_and_boundary():
    assert evaluate({"attempts": 4, "status": "Locked"})["classification"] == "Potential defect"
    assert "TC-001" in evaluate(RECORDED["four"], "boundary")["next"]
