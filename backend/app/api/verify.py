from __future__ import annotations

import asyncio
from functools import lru_cache

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.settings import get_settings
from app.services.verifier.models import LineVerdict, VerifyResult
from app.services.verifier.sandbox import Sandbox, SandboxError, SandboxTimeout

router = APIRouter(prefix="/api", tags=["verify"])


class VerifyRequest(BaseModel):
    question: str | None = Field(default=None, max_length=500)
    lines: list[str] = Field(min_length=1, max_length=40)


@lru_cache
def get_sandbox() -> Sandbox:
    cfg = get_settings().config["timeouts_s"]
    return Sandbox(timeout_s=float(cfg.get("sympy_step", 3)) * 4)


def _cannot_check(req: VerifyRequest, why: str) -> VerifyResult:
    return VerifyResult(
        overall="cannot_check",
        question_understood=False,
        lines=[LineVerdict(line_no=i, status="unverifiable") for i in range(1, len(req.lines) + 1)],
        notes=[why],
    )


@router.post(
    "/verify", response_model=VerifyResult, response_model_exclude={"first_break": {"internal"}}
)
async def verify_lines(req: VerifyRequest) -> VerifyResult:
    """Check the student's (confirmed) lines. Never blames the student when it is unsure."""
    limit = get_settings().config["limits"]["max_expr_chars"]
    if any(len(line) > limit for line in req.lines):
        return _cannot_check(req, "A line is too long to check.")
    try:
        data = await asyncio.to_thread(
            get_sandbox().run, {"question": req.question, "lines": req.lines}
        )
    except SandboxTimeout:
        return _cannot_check(req, "Checking took too long, so no judgement was made.")
    except SandboxError:
        return _cannot_check(req, "The checker had a problem, so no judgement was made.")
    return VerifyResult.model_validate(data)
