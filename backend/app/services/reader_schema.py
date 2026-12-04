from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ReadLine(BaseModel):
    """One line as a single model read it."""

    line_no: int
    latex: str
    plain_expr: str
    bbox: list[int] = Field(default_factory=list, description="[ymin,xmin,ymax,xmax], 0-1000")
    confidence: float = 0.5
    is_crossed_out: bool = False
    script: Literal["latin", "devanagari", "mixed"] = "latin"


class ReadResult(BaseModel):
    """What a reader model returns (also the JSON schema it must follow)."""

    question_text: str = ""
    lines: list[ReadLine] = Field(default_factory=list)
    non_math_text: list[str] = Field(default_factory=list)
    other_questions: list[str] = Field(default_factory=list)


LineStatus = Literal["agreed", "disputed", "single_reader"]


class ReconciledLine(BaseModel):
    """A line after comparing the two readers, as the confirm screen needs it."""

    line_no: int
    latex: str
    plain_expr: str
    bbox: list[int] = Field(default_factory=list)
    confidence: float
    is_crossed_out: bool = False
    script: str = "latin"
    status: LineStatus
    needs_confirmation: bool
    alt_latex: str | None = None  # the other reader's version, when they disagree
    alt_plain_expr: str | None = None


class ReaderInfo(BaseModel):
    primary: str
    secondary: str | None = None
    notes: list[str] = Field(default_factory=list)


class ReadResponse(BaseModel):
    image_sha256: str
    width: int
    height: int
    question_text: str
    lines: list[ReconciledLine]
    non_math_text: list[str] = Field(default_factory=list)
    other_questions: list[str] = Field(default_factory=list)
    readers: ReaderInfo
    warnings: list[str] = Field(default_factory=list)
    cached: bool = False
