"""Prepare the minimal synthetic staging snapshot. Invoke from the repository root."""
import sys
from pathlib import Path

from apps.api.app.catalog.store import connect, fixture
from apps.api.app.retrieval import evaluation, semantic


def export(dest):
    catalog = fixture()
    queries = {q for group in evaluation.examples(catalog).values() for q, _ in group}
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        rows = db.execute("SELECT id, content FROM qa_catalog").fetchall()
        if rows != [(1, catalog)] or semantic.missing(db, catalog["cases"]):
            raise ValueError("Expected synthetic fixture and current vectors")
        if db.execute("SELECT count(*) FROM qa_embeddings").fetchone()[0] != 30:
            raise ValueError("Unexpected case vectors")
        cached = db.execute("SELECT query,model,dimensions FROM qa_eval_vectors").fetchall()
        if len(cached) != 40 or set(cached) != {(q, semantic.MODEL, semantic.DIM) for q in queries}:
            raise ValueError("Unexpected query vectors")
        for name in ("qa_catalog", "qa_embeddings", "qa_eval_vectors"):
            with (dest / (name + ".csv")).open("wb") as out, db.cursor() as cur:
                with cur.copy(f"COPY {name} TO STDOUT WITH CSV") as stream:
                    for chunk in stream:
                        out.write(chunk)

    compose = Path("infra/compose.yaml").read_text()
    for service in ("backend", "frontend"):
        start = compose.index("    build:", compose.index(f"  {service}:"))
        compose = compose[:start] + f"    image: infra-{service}:latest\n" + compose[compose.index("    init:", start):]
    compose = compose.replace('WEB_PORT: "3001"', 'WEB_PORT: "13001"')
    for key in ("EURI_API_KEY", "QA_ENABLE_EURI", "QA_ENABLE_CHAT", "QA_ENABLE_LIVE", "QA_ENABLE_VOICE"):
        line = next(line for line in compose.splitlines() if line.strip().startswith(key + ":"))
        compose = compose.replace(line, "      " + key + (': ""' if key == "EURI_API_KEY" else ': "0"'))
    (dest / "compose.yaml").write_text(compose, newline="\n")


if __name__ == "__main__":
    export(Path(sys.argv[1]))
