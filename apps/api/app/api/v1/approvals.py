"""HITL Approval APIs — inspect, approve (issue Redis one-time ticket + resume), or reject."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.runner import resume_ops_agent, timeline_from_state
from app.db.session import get_db
from app.services import approvals as approval_svc
from app.services import chat_store

router = APIRouter()


class ApprovalDecision(BaseModel):
    approver: str = "sre-admin"
    reason: str | None = None


@router.get("")
async def list_approvals(status: str | None = None, limit: int = 50, db: Session = Depends(get_db)) -> dict:
    rows = approval_svc.list_approvals(db, status=status, limit=min(max(limit, 1), 200))
    return {"items": [approval_svc.serialize_approval(r) for r in rows]}


@router.get("/{approval_id}")
async def get_approval(approval_id: str, db: Session = Depends(get_db)) -> dict:
    rec = approval_svc.get_approval(db, approval_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="approval not found")
    return approval_svc.serialize_approval(rec)


@router.post("/{approval_id}/approve")
async def approve(approval_id: str, body: ApprovalDecision, db: Session = Depends(get_db)) -> dict:
    rec = approval_svc.get_approval(db, approval_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="approval not found")
    if rec.status != "pending":
        raise HTTPException(status_code=409, detail=f"approval is already {rec.status}")

    now = datetime.now(timezone.utc)
    if rec.expires_at and rec.expires_at.replace(tzinfo=timezone.utc) < now:
        rec.status = "expired"
        db.commit()
        raise HTTPException(status_code=410, detail="approval expired")

    ticket, expires_unix = approval_svc.issue_one_time_ticket(rec, approver=body.approver)
    rec.status = "approved"
    rec.approver = body.approver
    rec.reason = body.reason
    rec.decided_at = now
    db.commit()

    resumed_state = await asyncio.to_thread(
        resume_ops_agent,
        db=db,
        thread_id=rec.thread_id,
        decision={
            "approved": True,
            "approver": body.approver,
            "reason": body.reason,
            "ticket": ticket,
        },
    )

    report = resumed_state.get("final_report") or ""
    if report and rec.session_id:
        chat_store.add_message(
            db,
            session_id=rec.session_id,
            role="assistant",
            content=report,
            trace_id=rec.trace_id,
            model=resumed_state.get("model") or "unknown",
            citations={"node_trace": timeline_from_state(resumed_state)},
        )
        db.commit()

    db.refresh(rec)
    out = approval_svc.serialize_approval(rec)
    out["ticket_expires_at"] = expires_unix
    out["final_report"] = report
    out["node_trace"] = timeline_from_state(resumed_state)
    return out


@router.post("/{approval_id}/reject")
async def reject(approval_id: str, body: ApprovalDecision, db: Session = Depends(get_db)) -> dict:
    rec = approval_svc.get_approval(db, approval_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="approval not found")
    if rec.status != "pending":
        raise HTTPException(status_code=409, detail=f"approval is already {rec.status}")

    rec.status = "rejected"
    rec.approver = body.approver
    rec.reason = body.reason or "rejected by approver"
    rec.decided_at = datetime.now(timezone.utc)
    db.commit()

    resumed_state = await asyncio.to_thread(
        resume_ops_agent,
        db=db,
        thread_id=rec.thread_id,
        decision={
            "approved": False,
            "approver": body.approver,
            "reason": rec.reason,
        },
    )

    report = resumed_state.get("final_report") or ""
    if report and rec.session_id:
        chat_store.add_message(
            db,
            session_id=rec.session_id,
            role="assistant",
            content=report,
            trace_id=rec.trace_id,
            model=resumed_state.get("model") or "unknown",
            citations={"node_trace": timeline_from_state(resumed_state)},
        )
        db.commit()

    db.refresh(rec)
    out = approval_svc.serialize_approval(rec)
    out["final_report"] = report
    out["node_trace"] = timeline_from_state(resumed_state)
    return out
