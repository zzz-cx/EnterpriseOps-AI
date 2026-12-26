from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app.agents.graph import get_compiled_graph
from app.api.v1 import router as v1_router
from app.core.config import get_settings

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Initialize LangGraph PostgresSaver before any request opens a DB transaction
    # (prevents CREATE INDEX CONCURRENTLY self-deadlock on first chat request).
    get_compiled_graph()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="EnterpriseOps AI API",
        version="0.1.0",
        description="智能运维 Agent 编排服务",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(v1_router, prefix="/api/v1")

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {
            "service": "enterpriseops-api",
            "docs": "/docs",
            "health": "/api/v1/health",
            "web": "http://localhost:3000",
        }

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon() -> Response:
        return Response(status_code=204)

    return app


app = create_app()
