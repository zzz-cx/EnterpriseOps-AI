from fastapi import APIRouter

from app.api.v1 import approvals, chat, health, knowledge, traces

router = APIRouter()
router.include_router(health.router, tags=["health"])
router.include_router(chat.router, prefix="/chat", tags=["chat"])
router.include_router(knowledge.router, prefix="/knowledge", tags=["knowledge"])
router.include_router(approvals.router, prefix="/approvals", tags=["approvals"])
router.include_router(traces.router, prefix="/traces", tags=["traces"])
