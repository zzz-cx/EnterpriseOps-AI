from fastapi import APIRouter

router = APIRouter()


@router.get("/{trace_id}")
async def get_trace(trace_id: str) -> dict:
    return {
        "trace_id": trace_id,
        "nodes": [],
        "note": "Phase 2+: LangGraph timeline + OTel correlation",
    }
