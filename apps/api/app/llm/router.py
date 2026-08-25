"""LLM OpenAI-compatible router — default provider: SiliconFlow."""

from __future__ import annotations

from typing import Any, Literal

from openai import OpenAI

from app.core.config import get_settings

Role = Literal["intent", "planner", "report"]


class LLMRouter:
    """Thin OpenAI-compatible client with role-based model routing."""

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.llm_api_key:
            raise RuntimeError("LLM_API_KEY is empty — set it in repo-root .env")
        self._settings = settings
        self._client = OpenAI(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
        )
        self._models: dict[Role, str] = {
            "intent": settings.llm_model_intent,
            "planner": settings.llm_model_planner,
            "report": settings.llm_model_report,
        }

    @property
    def provider(self) -> str:
        return self._settings.llm_provider

    def model_for(self, role: Role) -> str:
        return self._models[role]

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        role: Role = "planner",
        temperature: float = 0.2,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> str:
        resp = self._client.chat.completions.create(
            model=self.model_for(role),
            messages=messages,  # type: ignore[arg-type]
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs,
        )
        content = resp.choices[0].message.content
        return content or ""

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = self._client.embeddings.create(
            model=self._settings.embedding_model,
            input=texts,
        )
        return [item.embedding for item in resp.data]


_router: LLMRouter | None = None


def get_llm_router() -> LLMRouter:
    global _router
    if _router is None:
        _router = LLMRouter()
    return _router
