from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from ..catalog.store import read_catalog
from ..retrieval import ranking, semantic
from ..retrieval.keyword import rank

router = APIRouter()


def lookup(items, key):
    for item in items:
        if item["id"] == key:
            return item
    raise HTTPException(404, "not_found")


@router.get("/health/ready")
def ready(data=Depends(read_catalog)):
    return {"status": "ready", "cases": len(data["cases"])}


@router.get("/api/v1/requirements")
def requirements(offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=50),
                 data=Depends(read_catalog)):
    items = data["requirements"]
    return {"items": items[offset:offset + limit], "total": len(items)}


@router.get("/api/v1/test-cases/{case_id}")
def detail(case_id: str, data=Depends(read_catalog)):
    return lookup(data["cases"], case_id)


class Search(BaseModel):
    method: Literal["keyword", "semantic", "hybrid"] = "keyword"
    requirement_id: str = Field(min_length=1, max_length=32)
    query: str = Field(default="", max_length=80)
    limit: int = Field(default=5, ge=1, le=30)


@router.post("/api/v1/recommendations")
def recommend(search: Search, data=Depends(read_catalog)):
    requirement = lookup(data["requirements"], search.requirement_id)
    if search.method != "keyword":
        text = search.query.strip() or requirement["title"] + " " + requirement["description"]
        lex = ranking.lexical(text, data["cases"])
        try:
            dense = semantic.search(data["cases"], text)
        except (semantic.Unavailable, psycopg.Error):
            return {"method": "keyword", "fallback": True, "matches": lex[:search.limit]}
        matches = ranking.select(search.method, lex, dense, *ranking.settings(), search.limit)
        return {"method": search.method, "matches": matches}
    return {"method": "keyword", "matches": rank(requirement, data["cases"], search.query, search.limit)}
