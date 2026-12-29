"""Initialize a new local database without replacing an existing catalog or index."""
from psycopg.types.json import Jsonb

from .catalog.store import connect, fixture
from .retrieval.evaluation import CACHE
from .retrieval.manage import SCHEMA
from .routes.coverage import SCHEMA as APPROVALS


def initialize():
    with connect() as db:
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")
        db.execute("CREATE TABLE IF NOT EXISTS qa_catalog (id int PRIMARY KEY, content jsonb NOT NULL)")
        db.execute("INSERT INTO qa_catalog VALUES (1, %s) ON CONFLICT (id) DO NOTHING", (Jsonb(fixture()),))
        if not db.execute("SELECT to_regclass('qa_embeddings')").fetchone()[0]:
            db.execute(SCHEMA)
        db.execute(CACHE)
        db.execute(APPROVALS)


if __name__ == "__main__":
    initialize()
