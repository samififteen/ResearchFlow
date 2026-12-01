"""OpenAI-compatible chat completion client with JSON mode + retries."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

import httpx

from app.core.config import settings
from app.llm.base import LLMError, LLMResponse

_JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)


class OpenAICompatibleClient:
    provider = "openai"

    def __init__(self, model: str | None = None) -> None:
        self.model = model or settings.llm_model
        self.is_demo = False

    async def complete_json(
        self,
        *,
        role: str,
        system: str,
        user: str,
        context: dict[str, Any] | None = None,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> LLMResponse:
        if not settings.openai_api_key:
            raise LLMError("OPENAI_API_KEY is not configured")

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system
                    + "\n\nAlways reply with a single valid JSON object and nothing else.",
                },
                {"role": "user", "content": user},
            ],
            "temperature": settings.llm_temperature if temperature is None else temperature,
            "max_tokens": max_tokens or settings.llm_max_tokens,
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        }
        url = f"{settings.openai_base_url.rstrip('/')}/chat/completions"

        last_error: Exception | None = None
        for attempt in range(settings.llm_max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as client:
                    response = await client.post(url, headers=headers, json=payload)
                if response.status_code == 429 or response.status_code >= 500:
                    raise httpx.HTTPStatusError(
                        f"LLM provider returned {response.status_code}",
                        request=response.request,
                        response=response,
                    )
                if response.status_code >= 400:
                    raise LLMError(
                        f"LLM provider rejected the request ({response.status_code}): "
                        f"{response.text[:300]}"
                    )
                body = response.json()
                content = body["choices"][0]["message"]["content"] or ""
                usage = body.get("usage", {}) or {}
                data = self._parse_json(content)
                return LLMResponse(
                    data=data,
                    text=content,
                    prompt_tokens=int(usage.get("prompt_tokens", 0)),
                    completion_tokens=int(usage.get("completion_tokens", 0)),
                    model=body.get("model", self.model),
                    provider=self.provider,
                    meta={"role": role},
                )
            except (httpx.HTTPError, LLMError, KeyError, ValueError) as exc:
                last_error = exc
                if attempt >= settings.llm_max_retries:
                    break
                await asyncio.sleep(1.5 * (attempt + 1))

        raise LLMError(f"LLM request failed after retries: {last_error}")

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            match = _JSON_BLOCK.search(content)
            if not match:
                raise LLMError("LLM did not return JSON") from None
            try:
                parsed = json.loads(match.group(0))
            except json.JSONDecodeError as exc:
                raise LLMError("LLM returned malformed JSON") from exc
        if not isinstance(parsed, dict):
            raise LLMError("LLM returned JSON that is not an object")
        return parsed
