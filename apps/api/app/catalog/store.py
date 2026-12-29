import json
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[4]
load_dotenv(ROOT / ".env")


def fixture():
    return json.loads((ROOT / "data/synthetic/catalog.json").read_text(encoding="utf8"))


def connect():
    return psycopg.connect(host=os.getenv("POSTGRES_HOST", "127.0.0.1"), port=os.getenv("POSTGRES_PORT", "5433"),
                           dbname="copilot", user="qa", password=os.getenv("POSTGRES_PASSWORD"),
                           connect_timeout=3)


def read_catalog():
    if os.getenv("QA_FIXTURES") == "1":
        return fixture()
    with connect() as db:
        row = db.execute("SELECT content FROM qa_catalog WHERE id = 1").fetchone()
        if not row:
            raise psycopg.Error("Missing seed")
        return row[0]


if __name__ == "__main__":
    # One versioned snapshot keeps the small read-only catalog atomic.
    with connect() as db:
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")
        db.execute("CREATE TABLE IF NOT EXISTS qa_catalog (id int PRIMARY KEY, content jsonb NOT NULL)")
        db.execute("""INSERT INTO qa_catalog VALUES (1, %s)
                      ON CONFLICT (id) DO UPDATE SET content = excluded.content""", (Jsonb(fixture()),))
