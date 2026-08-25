"""Knowledge admin / ops endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db, init_schema
from app.rag.ingest import ingest_path

router = APIRouter()


@router.post("/init-schema")
async def api_init_schema() -> dict:
    try:
        init_schema()
        return {"status": "ok"}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/ingest")
async def api_ingest(db: Session = Depends(get_db)) -> dict:
    try:
        init_schema()
        result = ingest_path(db)
        return {"status": "ok", **result}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise HTTPException(status_code=500, detail=str(exc)) from exc
