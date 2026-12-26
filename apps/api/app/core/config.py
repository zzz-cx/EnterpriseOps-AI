from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Prefer repo-root .env, then apps/api/.env
_ROOT = Path(__file__).resolve().parents[4]
_API_DIR = Path(__file__).resolve().parents[2]
_ENV_FILES = tuple(
    str(p)
    for p in (_ROOT / ".env", _API_DIR / ".env")
    if p.is_file()
) or (".env",)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "info"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_cors_origins: str = "http://localhost:3000"

    database_url: str = "postgresql+psycopg://enterpriseops:enterpriseops@localhost:5432/enterpriseops"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "change-me-in-production"
    tool_runner_addr: str = "localhost:50051"  # reserved for future gRPC
    tool_runner_http_base: str = "http://127.0.0.1:8081"
    tool_runner_shared_token: str = "dev-tool-token"
    tool_runner_timeout_sec: float = 30.0

    # LangGraph persistence & HITL approval
    langgraph_checkpointer: str = "auto"  # auto | postgres | memory
    approval_ttl_sec: int = 1800
    approval_ticket_ttl_sec: int = 300

    llm_provider: str = "siliconflow"
    llm_base_url: str = "https://api.siliconflow.cn/v1"
    llm_api_key: str = ""
    llm_model_intent: str = "deepseek-ai/DeepSeek-V3"
    llm_model_planner: str = "deepseek-ai/DeepSeek-V3"
    llm_model_report: str = "deepseek-ai/DeepSeek-V3"
    llm_fallback_models: str = (
        "deepseek-ai/DeepSeek-V3,deepseek-ai/DeepSeek-V3.2,Qwen/Qwen3-32B,THUDM/GLM-4-9B-0414"
    )
    llm_timeout_sec: float = 20.0
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024
    rerank_model: str = "BAAI/bge-reranker-v2-m3"
    rag_top_k: int = 5
    rag_recall_k: int = 20
    knowledge_dir: str = ""  # empty → <repo>/data/knowledge


    @property
    def cors_origins(self) -> list[str]:
        origins = [o.strip() for o in self.api_cors_origins.split(",") if o.strip()]
        # Local Next.js may be opened as localhost or 127.0.0.1
        if self.app_env == "development":
            for o in ("http://localhost:3000", "http://127.0.0.1:3000"):
                if o not in origins:
                    origins.append(o)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
