from __future__ import annotations

from pydantic import BaseModel, ValidationError

from app.providers.base import ProviderError

# 429 is deliberately absent: it is mostly an exhausted quota, which a 1 s retry never fixes,
# so fail over to the next model at once.
TRANSIENT_CODES = {408, 500, 502, 503, 504}


class GeminiProvider:
    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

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
        # Imported lazily so tests that fake the provider don't need the SDK configured.
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=self._api_key,
            http_options=types.HttpOptions(timeout=int(timeout_s * 1000)),
        )
        parts: list = []
        if image is not None:
            parts.append(types.Part.from_bytes(data=image, mime_type=image_mime))
        parts.append(prompt)
        try:
            resp = client.models.generate_content(
                model=model,
                contents=parts,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=0,
                ),
            )
            text = resp.text
        except Exception as exc:  # SDK raises many types; all mean "this candidate failed"
            code = getattr(exc, "code", None)
            transient = code in TRANSIENT_CODES or "timeout" in type(exc).__name__.lower()
            raise ProviderError(
                f"gemini {model}: {type(exc).__name__}: {exc}"[:300], transient=transient
            ) from exc
        if not text:
            raise ProviderError(f"gemini {model}: empty response (possibly blocked)")
        try:
            return schema.model_validate_json(text)
        except ValidationError as exc:
            raise ProviderError(
                f"gemini {model}: output did not match schema: {exc}"[:300]
            ) from exc
