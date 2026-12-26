"""Approval persistence (Postgres) + one-time approval ticket issuance (Redis)."""

from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.approval import ApprovalRecord

TICKET_KEY_PREFIX = "enterpriseops:approval:ticket:"


def canonical_args_sha256(tool: str, args: dict[str, Any] | None) -> str:
    """Deterministic SHA-256 hex digest matching Go auth.CanonicalArgsSHA256."""
    payload = {"args": args or {}, "tool": tool}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _get_redis_client() -> redis.Redis:
    settings = get_settings()
    return redis.Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=5)


def create_approval(
    db: Session,
    *,
    session_id: str,
    trace_id: str,
    thread_id: str,
    tool: str,
    namespace: str,
    args: dict[str, Any],
    risk_level: str = "high",
    requester: str = "sre-user",
) -> ApprovalRecord:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    rec = ApprovalRecord(
        id=f"appr_{uuid.uuid4().hex[:16]}",
        session_id=session_id,
        trace_id=trace_id,
        thread_id=thread_id,
        tool=tool,
        namespace=namespace,
        args_json=args,
        args_sha256=canonical_args_sha256(tool, args),
        risk_level=risk_level,
        status="pending",
        requester=requester,
        expires_at=now + timedelta(seconds=settings.approval_ttl_sec),
    )
    db.add(rec)
    db.flush()
    return rec


def get_approval(db: Session, approval_id: str) -> ApprovalRecord | None:
    return db.get(ApprovalRecord, approval_id)


def list_approvals(db: Session, status: str | None = None, limit: int = 50) -> list[ApprovalRecord]:
    stmt = select(ApprovalRecord).order_by(ApprovalRecord.created_at.desc()).limit(limit)
    if status:
        stmt = stmt.where(ApprovalRecord.status == status)
    return list(db.scalars(stmt).all())


def issue_one_time_ticket(
    rec: ApprovalRecord,
    *,
    approver: str,
    redis_client: Any | None = None,
) -> tuple[str, int]:
    """Store a short-lived one-time ticket in Redis (consumed via GETDEL by Go tool-runner)."""
    settings = get_settings()
    ttl = int(settings.approval_ticket_ttl_sec)
    ticket = secrets.token_urlsafe(32)
    expires_unix = int((datetime.now(timezone.utc) + timedelta(seconds=ttl)).timestamp())
    payload = {
        "approval_id": rec.id,
        "tool": rec.tool,
        "namespace": rec.namespace,
        "args_sha256": rec.args_sha256,
        "approver": approver,
        "expires_at": expires_unix,
    }
    client = redis_client or _get_redis_client()
    client.set(TICKET_KEY_PREFIX + ticket, json.dumps(payload, separators=(",", ":")), ex=ttl)
    return ticket, expires_unix


def serialize_approval(rec: ApprovalRecord) -> dict[str, Any]:
    return {
        "id": rec.id,
        "session_id": rec.session_id,
        "trace_id": rec.trace_id,
        "thread_id": rec.thread_id,
        "tool": rec.tool,
        "namespace": rec.namespace,
        "args": rec.args_json,
        "args_sha256": rec.args_sha256,
        "risk_level": rec.risk_level,
        "status": rec.status,
        "requester": rec.requester,
        "approver": rec.approver,
        "reason": rec.reason,
        "expires_at": rec.expires_at.isoformat() if rec.expires_at else None,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "decided_at": rec.decided_at.isoformat() if rec.decided_at else None,
        "execution_result": rec.execution_result,
    }
