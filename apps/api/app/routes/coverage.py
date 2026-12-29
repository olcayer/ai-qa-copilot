"""Only the review endpoint can write. Pending drafts live in one local worker."""
import os
from collections import OrderedDict
from threading import Lock, Semaphore
from time import monotonic
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, StrictBool

from .. import coverage
from ..catalog import store
from .catalog import lookup

router = APIRouter(prefix="/api/v1")
pending = OrderedDict()
lock = Lock()
capacity = Semaphore(2)
SCHEMA = """CREATE TABLE IF NOT EXISTS qa_approved_cases (
    id uuid PRIMARY KEY, requirement_id text NOT NULL, content jsonb NOT NULL,
    approved_at timestamptz NOT NULL DEFAULT now(), UNIQUE(requirement_id, fingerprint),
    fingerprint text GENERATED ALWAYS AS (md5(content::text)) STORED
)"""


def local_write(request: Request):
    if request.headers.get("origin") not in (None, "http://localhost:3000", "http://127.0.0.1:3000",
                                              "http://localhost:8000", "http://127.0.0.1:8000"):
        raise HTTPException(403, "invalid_origin")
    if request.headers.get("x-qa-review") != "1":
        raise HTTPException(403, "review_header_required")


@router.get("/requirements/{requirement_id}/coverage")
def saved(requirement_id: str, data=Depends(store.read_catalog)):
    lookup(data["requirements"], requirement_id)
    if os.getenv("QA_FIXTURES") == "1":
        return {"approved": []}
    with store.connect() as db:
        rows = db.execute("""SELECT id, content FROM qa_approved_cases
            WHERE requirement_id=%s ORDER BY approved_at DESC""", (requirement_id,))
        return {"approved": [{"id": key, **content} for key, content in rows]}


@router.post("/requirements/{requirement_id}/coverage", dependencies=[Depends(local_write)])
def analyse(requirement_id: str, data=Depends(store.read_catalog)):
    requirement = lookup(data["requirements"], requirement_id)
    if not capacity.acquire(blocking=False):
        raise HTTPException(429, "analysis_busy")
    try:
        approved = saved(requirement_id, data)["approved"]
        report = coverage.analyse_test_coverage(requirement, data["cases"], approved)
    finally:
        capacity.release()
    with lock:
        for draft in report["drafts"]:
            token = uuid4()
            pending[token] = (monotonic() + 900, requirement_id, draft.copy(), report["existing"])
            draft["id"] = token
            if len(pending) > 150:
                pending.popitem(last=False)
    return report


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requirement_id: str
    approved: StrictBool


@router.post("/recommendations/{draft_id}/accept", dependencies=[Depends(local_write)])
def accept(draft_id: UUID, review: Approval, data=Depends(store.read_catalog)):
    if not review.approved or os.getenv("QA_FIXTURES") == "1":
        raise HTTPException(403, "approval_or_database_required")
    with lock:
        entry = pending.get(draft_id)
    if not entry or entry[1] != review.requirement_id or entry[0] <= monotonic():
        raise HTTPException(404, "draft_unavailable")
    _, requirement_id, draft, sources = entry
    if draft.get("classification") != "evidence_supported":
        raise HTTPException(409, "unresolved_draft")
    current = {case["id"]: case for case in data["cases"]}
    for source in sources:
        if any(current.get(source["id"], {}).get(k) != v for k, v in source.items()):
            raise HTTPException(409, "stale_evidence")
    with store.connect() as db:
        key = db.execute("""INSERT INTO qa_approved_cases(id, requirement_id, content)
            VALUES (%s,%s,%s) ON CONFLICT (requirement_id, fingerprint)
            DO UPDATE SET content=excluded.content RETURNING id""",
                         (draft_id, requirement_id, Jsonb(draft))).fetchone()[0]
    return {"id": key, "approved": True}


if __name__ == "__main__":
    with store.connect() as db:
        db.execute(SCHEMA)
