"""LLM OpenAI-compatible router with role-based routing, streaming, and automatic model fallback."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any, Literal

from openai import OpenAI

from app.core.config import get_settings

logger = logging.getLogger(__name__)

Role = Literal["intent", "planner", "report"]


class LLMRouter:
    """Thin OpenAI-compatible client with role-based model routing and fallback chain."""

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.llm_api_key:
            raise RuntimeError("LLM_API_KEY is empty — set it in repo-root .env")
        self._settings = settings
        self._client = OpenAI(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            timeout=float(settings.llm_timeout_sec),
            max_retries=0,
        )
        self._models: dict[Role, str] = {
            "intent": settings.llm_model_intent,
            "planner": settings.llm_model_planner,
            "report": settings.llm_model_report,
        }
        self._fallbacks: list[str] = [
            m.strip() for m in (settings.llm_fallback_models or "").split(",") if m.strip()
        ]
        self._last_model: dict[Role, str] = {}

    @property
    def provider(self) -> str:
        return self._settings.llm_provider

    def model_for(self, role: Role) -> str:
        return self._last_model.get(role) or self._models[role]

    def _candidates(self, role: Role) -> list[str]:
        seen: list[str] = []
        for m in [self._models[role], *self._fallbacks]:
            if m and m not in seen:
                seen.append(m)
        return seen

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        role: Role = "planner",
        temperature: float = 0.2,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> str:
        last_err: Exception | None = None
        for model in self._candidates(role):
            try:
                resp = self._client.chat.completions.create(
                    model=model,
                    messages=messages,  # type: ignore[arg-type]
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
                self._last_model[role] = model
                content = resp.choices[0].message.content
                return content or ""
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                logger.warning("LLM chat failed on model=%s (%s); trying fallback", model, exc)
        assert last_err is not None
        raise last_err

    def chat_stream(
        self,
        messages: list[dict[str, str]],
        *,
        role: Role = "report",
        temperature: float = 0.2,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> Iterator[str]:
        last_err: Exception | None = None
        for model in self._candidates(role):
            yielded = False
            try:
                stream = self._client.chat.completions.create(
                    model=model,
                    messages=messages,  # type: ignore[arg-type]
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=True,
                    **kwargs,
                )
                for chunk in stream:
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta.content
                    if delta:
                        if not yielded:
                            self._last_model[role] = model
                        yielded = True
                        yield delta
                if yielded:
                    return
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                if yielded:
                    raise
                logger.warning("LLM stream failed before first token on model=%s (%s); trying fallback", model, exc)
        if last_err is not None:
            raise last_err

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
