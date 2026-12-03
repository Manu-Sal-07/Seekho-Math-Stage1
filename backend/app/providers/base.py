from __future__ import annotations

from dataclasses import dataclass


class ProviderError(RuntimeError):
    """A provider call failed (network, quota, refusal, or unparseable output).

    `transient` marks errors worth retrying on the same model (overload, rate limit,
    timeout). Hard errors (404, bad schema, blocked) go straight to the next candidate.
    """

    def __init__(self, message: str, *, transient: bool = False) -> None:
        super().__init__(message)
        self.transient = transient


@dataclass(frozen=True)
class Candidate:
    provider: str  # gemini | openai_compatible | template | heuristic
    id: str

    @property
    def label(self) -> str:
        return f"{self.provider}:{self.id}"
