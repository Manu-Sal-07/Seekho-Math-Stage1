from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

LineStatus = Literal["start", "ok", "break", "unverifiable"]
Overall = Literal["break_found", "all_steps_check_out", "partly_checked", "cannot_check"]


class LineVerdict(BaseModel):
    line_no: int
    status: LineStatus
    note: str = ""


class FirstBreak(BaseModel):
    line_no: int
    kind: str  # not_equivalent | lost_root | copy_mismatch | formula_wrong | ...
    summary: str  # safe to show a student: says where, never what the right answer is
    # Teacher-side only (misconception id, what the mutation matched). Never sent to the client.
    internal: dict = Field(default_factory=dict)


class VerifyResult(BaseModel):
    overall: Overall
    question_understood: bool
    first_break: FirstBreak | None = None
    lines: list[LineVerdict]
    notes: list[str] = Field(default_factory=list)
