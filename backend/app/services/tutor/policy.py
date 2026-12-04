"""The tutoring policy. Pure code: decides WHAT to say; the model only decides HOW to word it.

Levels (each reveals a little more; none gives the answer until L5, and L5 gives one step only):
  1 point    : "look again at line n"
  2 focus    : what operation/rule that step used
  3 check    : a numeric or substitution check the student can run
  4 analogy  : a simpler parallel case / guiding question
  5 reveal   : the corrected version of that ONE step (never later steps, never the final answer)
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Literal

MAX_LEVEL = 5
GIVE_UP_AFTER_L5 = 2  # failed replies at level 5 before we hand over to a teacher

Reply = Literal["resolved", "attempt_wrong", "stuck", "asks_answer", "other"]

_STUCK = re.compile(
    r"don'?t know|dont know|no idea|not sure|stuck|confus|help|nahi pata|samajh nahi|pata nahi|"
    r"समझ नहीं|पता नहीं|समझ नही|मदद|कन्फ्यूज",
    re.IGNORECASE,
)
_ASKS = re.compile(
    r"(tell|give|show) (me )?(the )?(answer|solution)|just tell|what'?s the answer|"
    r"answer (bata|batao)|bata do|batao|jawab bata|उत्तर बता|जवाब बता|बता दो|बताओ",
    re.IGNORECASE,
)


def classify_reply(text: str, attempt_ok: bool | None) -> Reply:
    """attempt_ok: True if the text was a maths line that fixes the step, False if it was a
    maths line that does not, None if it was not a maths line at all."""
    if attempt_ok is True:
        return "resolved"
    if attempt_ok is False:
        return "attempt_wrong"
    if _ASKS.search(text):
        return "asks_answer"
    if _STUCK.search(text):
        return "stuck"
    return "other"


@dataclass
class TutorState:
    break_line: int
    kind: str
    misconception_id: str | None = None
    level: int = 1
    failed_at_max: int = 0
    asks: int = 0
    turns: int = 0
    status: Literal["tutoring", "resolved", "needs_teacher"] = "tutoring"
    history: list[dict] = field(default_factory=list)

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, d: dict) -> TutorState:
        return cls(**d)


@dataclass(frozen=True)
class Move:
    action: Literal["hint", "resolve", "handover", "decline"]
    level: int
    reveals_step: bool = False
    retry: bool = False  # the step was already shown; now the student must write the line


def next_move(state: TutorState, reply: Reply) -> Move:
    """Advance the state for one student reply and return what to do next."""
    state.turns += 1
    if reply == "resolved":
        state.status = "resolved"
        return Move("resolve", state.level)
    if reply == "asks_answer":
        state.asks += 1
        if state.asks < 2:  # first request: stay put, don't reward asking with a bigger hint
            return Move("decline", state.level)
    else:
        state.asks = 0
    if state.level < MAX_LEVEL:
        state.level += 1
        return Move("hint", state.level, reveals_step=state.level == MAX_LEVEL)
    state.failed_at_max += 1
    if state.failed_at_max >= GIVE_UP_AFTER_L5:
        state.status = "needs_teacher"
        return Move("handover", state.level)
    return Move("hint", state.level, reveals_step=True, retry=True)


def opening_move(state: TutorState) -> Move:
    return Move("hint", 1)
