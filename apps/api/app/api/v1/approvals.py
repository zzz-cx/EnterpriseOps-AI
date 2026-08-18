from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class ApprovalDecision(BaseModel):
    reason: str | None = None


@router.get("/{approval_id}")
async def get_approval(approval_id: str) -> dict:
    return {"id": approval_id, "status": "pending", "note": "Phase 4"}


@router.post("/{approval_id}/approve")
async def approve(approval_id: str, _body: ApprovalDecision) -> dict:
    return {"id": approval_id, "status": "approved"}


@router.post("/{approval_id}/reject")
async def reject(approval_id: str, body: ApprovalDecision) -> dict:
    return {"id": approval_id, "status": "rejected", "reason": body.reason}
