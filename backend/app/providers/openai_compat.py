"""Any OpenAI-compatible chat endpoint (Groq, OpenRouter, NVIDIA NIM, Ollama, ...)."""

from __future__ import annotations

import base64
import json

import httpx
from pydantic import BaseModel, ValidationError

from app.providers.base import ProviderError


def _extract_json(text: str) -> str:
    """Models sometimes wrap JSON in ```fences``` or add a sentence; take the outer {...}."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ProviderError("no JSON object in model output")
    return text[start : end + 1]


class OpenAICompatProvider:
    def __init__(self, base_url: str, api_key: str | None) -> None:
        self._base = base_url.rstrip("/")
        self._key = api_key

    def generate_json[T: BaseModel](
        self,
        *,
        model: str,
        prompt: str,
        schema: type[T],
        system: str | None = None,
        image: bytes | None = None,
        image_mime: str = "image/jpeg",
        timeout_s: float = 30,
    ) -> T:
        # Not every host supports response_format/json_schema, so the schema goes in the prompt.
        schema_text = json.dumps(schema.model_json_schema())
        instructions = (
            f"{prompt}\n\nReply with ONLY a JSON object matching this JSON Schema:\n{schema_text}"
        )
        content: list[dict] | str
        if image is not None:
            b64 = base64.b64encode(image).decode()
            content = [
                {"type": "text", "text": instructions},
                {"type": "image_url", "image_url": {"url": f"data:{image_mime};base64,{b64}"}},
            ]
        else:
            content = instructions
        messages = ([{"role": "system", "content": system}] if system else []) + [
            {"role": "user", "content": content}
        ]
        headers = {"Authorization": f"Bearer {self._key}"} if self._key else {}
        try:
            r = httpx.post(
                f"{self._base}/chat/completions",
                headers=headers,
                json={"model": model, "messages": messages, "temperature": 0},
                timeout=timeout_s,
            )
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"]
        except Exception as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            transient = status in (408, 429, 500, 502, 503, 504) or isinstance(
                exc, httpx.TimeoutException
            )
            raise ProviderError(
                f"openai_compatible {model}: {type(exc).__name__}: {exc}"[:300], transient=transient
            ) from exc
        try:
            return schema.model_validate_json(_extract_json(text))
        except (ValidationError, ProviderError) as exc:
            raise ProviderError(f"openai_compatible {model}: bad output: {exc}"[:300]) from exc
