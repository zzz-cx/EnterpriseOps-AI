"""CLI: python -m app.rag.cli init|ingest"""

from __future__ import annotations

import argparse
import json

from app.db.session import SessionLocal, init_schema
from app.rag.ingest import ingest_path


def main() -> None:
    parser = argparse.ArgumentParser(description="EnterpriseOps RAG / DB utilities")
    parser.add_argument("command", choices=["init", "ingest"])
    args = parser.parse_args()

    if args.command == "init":
        init_schema()
        print(json.dumps({"status": "ok", "action": "init"}))
        return

    init_schema()
    db = SessionLocal()
    try:
        result = ingest_path(db)
        print(json.dumps({"status": "ok", **result}, ensure_ascii=False, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
