import argparse
import os
from pathlib import Path

from ..catalog.store import connect, read_catalog
from . import semantic
from .evaluation import evaluate

SCHEMA = Path(__file__).with_name("schema.sql").read_text()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["init", "index", "baseline", "compare"])
    parser.add_argument("--approve-euri", action="store_true")
    args = parser.parse_args()
    if args.action == "index" and not args.approve_euri:
        parser.error("Live EURI operation requires --approve-euri")
    if os.getenv("QA_FIXTURES") == "1":
        parser.error("Unset QA_FIXTURES to use PostgreSQL")
    with connect() as db:
        if args.action in ("init", "index"):
            db.execute(SCHEMA)
            if args.action == "index":
                print("Indexed", semantic.index(db, read_catalog()["cases"]))
        else:
            evaluate(db, read_catalog(), args.action == "compare", args.approve_euri)


if __name__ == "__main__":
    try:
        main()
    except semantic.Unavailable as error:
        raise SystemExit(str(error)) from None
