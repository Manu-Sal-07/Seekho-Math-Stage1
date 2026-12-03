"""ModelRouter: role -> ordered candidates, with fallback and a circuit breaker.

The rest of the app asks for a *role* ("reader_primary"), never a model. Which
model serves it, and what happens when it fails, is configuration.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Protocol

from pydantic import BaseModel

from app.core.settings import Settings
from app.providers.base import Candidate, ProviderError
from app.providers.gemini import GeminiProvider
from app.providers.openai_compat import OpenAICompatProvider

log = logging.getLogger(__name__)

BREAKER_FAILURES = 3
BREAKER_COOLDOWN_S = 60.0
# Overload is usually model-specific, so one quick retry then fail over to the next model.
TRANSIENT_RETRIES = 1
BACKOFF_S = 1.0
NON_MODEL_PROVIDERS = {"template", "heuristic"}  # offline fallbacks, handled by their own services


class AllProvidersFailed(ProviderError):
    def __init__(self, role: str, errors: list[str]) -> None:
        super().__init__(f"all providers failed for role '{role}': " + " | ".join(errors))
        self.errors = errors


class Provider(Protocol):
    def generate_json(self, **kwargs: Any) -> BaseModel: ...


class ModelRouter:
    def __init__(self, settings: Settings, providers: dict[str, Provider] | None = None) -> None:
        self._cfg = settings.config.get("models", {})
        self._timeouts = settings.config.get("timeouts_s", {})
        self._providers: dict[str, Provider] = providers if providers is not None else {}
        if providers is None:
            if settings.gemini_api_key and settings.gemini_api_key.get_secret_value():
                self._providers["gemini"] = GeminiProvider(
                    settings.gemini_api_key.get_secret_value()
                )
            if settings.openai_compat_base_url:
                key = settings.openai_compat_api_key
                self._providers["openai_compatible"] = OpenAICompatProvider(
                    settings.openai_compat_base_url, key.get_secret_value() if key else None
                )
        self._failures: dict[str, int] = {}
        self._tripped_until: dict[str, float] = {}

    # -- candidate selection -------------------------------------------------
    def candidates(self, role: str) -> list[Candidate]:
        """Usable candidates for a role, in priority order."""
        spec = self._cfg.get(role)
        if not spec:
            raise KeyError(f"unknown model role '{role}'")
        raw = [spec["primary"], *spec.get("fallbacks", [])]
        out = []
        for c in raw:
            cand = Candidate(c["provider"], c["id"])
            if cand.provider in NON_MODEL_PROVIDERS or cand.provider not in self._providers:
                continue
            if self._tripped_until.get(cand.label, 0) > time.monotonic():
                continue
            out.append(cand)
        return out

    def first_available(self, role: str) -> Candidate | None:
        cands = self.candidates(role)
        return cands[0] if cands else None

    # -- calling ---------------------------------------------------------------
    def generate_json[T: BaseModel](
        self,
        role: str,
        *,
        prompt: str,
        schema: type[T],
        system: str | None = None,
        image: bytes | None = None,
        timeout_key: str = "read",
    ) -> tuple[T, Candidate]:
        errors: list[str] = []
        for cand in self.candidates(role):
            result = None
            for attempt in range(TRANSIENT_RETRIES + 1):
                try:
                    result = self._providers[cand.provider].generate_json(
                        model=cand.id,
                        prompt=prompt,
                        schema=schema,
                        system=system,
                        image=image,
                        timeout_s=self._timeouts.get(timeout_key, 30),
                    )
                    break
                except ProviderError as exc:
                    if exc.transient and attempt < TRANSIENT_RETRIES:
                        log.info(
                            "transient error on %s, retry %d: %s", cand.label, attempt + 1, exc
                        )
                        time.sleep(BACKOFF_S * (attempt + 1))
                        continue
                    self._record_failure(cand)
                    errors.append(f"{cand.label}: {exc}")
                    log.warning("provider failed role=%s %s", role, exc)
                    break
            if result is not None:
                self._failures[cand.label] = 0
                return result, cand  # type: ignore[return-value]
        raise AllProvidersFailed(role, errors or ["no configured provider available"])

    def _record_failure(self, cand: Candidate) -> None:
        n = self._failures.get(cand.label, 0) + 1
        self._failures[cand.label] = n
        if n >= BREAKER_FAILURES:
            self._tripped_until[cand.label] = time.monotonic() + BREAKER_COOLDOWN_S
            self._failures[cand.label] = 0
            log.warning("circuit open for %s for %.0fs", cand.label, BREAKER_COOLDOWN_S)
