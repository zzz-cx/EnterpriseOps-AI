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
    tool_runner_addr: str = "localhost:50051"
    tool_runner_shared_token: str = "dev-tool-token"

    llm_provider: str = "siliconflow"
    llm_base_url: str = "https://api.siliconflow.cn/v1"
    llm_api_key: str = ""
    llm_model_intent: str = "Qwen/Qwen2.5-14B-Instruct"
    llm_model_planner: str = "Qwen/Qwen2.5-72B-Instruct"
    llm_model_report: str = "deepseek-ai/DeepSeek-V3"
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024
    rerank_model: str = "BAAI/bge-reranker-v2-m3"
    rag_top_k: int = 5
    rag_recall_k: int = 20
    knowledge_dir: str = ""  # empty → <repo>/data/knowledge


    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.api_cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
