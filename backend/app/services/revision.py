"""The student's mistake notebook: everything one anonymous student got wrong, grouped by kind.

All of the maths (the rule, the quick check, the corrected step, the practice problem) comes from
the knowledge base and the verifier, never from a model, so a revision sheet cannot teach
something wrong. A student is a random id made in their browser: no name, no account.
"""

from __future__ import annotations

import re
import zlib

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.db.models import TutorSession
from app.services.tutor.policy import TutorState
from app.services.tutor.twin import make_twin
from app.services import topics
from app.services.verifier.algebra import misconceptions

_UUID = re.compile(r"^[0-9a-fA-F-]{36}$")
OTHER = "OTHER"


def valid_student_id(raw: str | None) -> str | None:
    return raw if raw and _UUID.match(raw) else None


def _outcome(st: TutorState) -> tuple[str, str]:
    if st.status == "resolved":
        return ("alone", "Fixed it on your own") if st.level <= 2 else ("hints", "Fixed it with hints")
    if st.status == "needs_teacher":
        return "teacher", "Ask your teacher about this one"
    return "open", "Not finished yet"


def build_notebook(db: Session, student_id: str) -> dict:
    sessions = db.scalars(
        select(TutorSession)
        .where(TutorSession.student_id == student_id)
        .order_by(TutorSession.created_at)
    ).all()
    book = misconceptions()
    groups: dict[str, dict] = {}
    mistakes = 0
    alone = 0
    for s in sessions:
        st = TutorState.from_json(s.state)
        if not st.break_line:
            continue  # a page with nothing wrong
        mistakes += 1
        code, label = _outcome(st)
        alone += code == "alone"
        gid = st.misconception_id if st.misconception_id in book else OTHER
        info = book.get(gid, {})
        g = groups.setdefault(
            gid,
            {
                "id": gid,
                "name": info.get("name", "Other slips"),
                "belief": info.get("student_belief"),
                "rule": info.get(
                    "rule", "Check each step against the one before it, one operation at a time."
                ),
                "check": info.get("counter_check"),
                "tip": info.get("tip", "Read your last line against the previous one before you move on."),
                "count": 0,
                "last_seen": None,
                "examples": [],
                "practice": None,
            },
        )
        g["count"] += 1
        g["last_seen"] = s.created_at.isoformat()
        ended = st.status in ("resolved", "needs_teacher")
        g["examples"].append(
            {
                "question": s.question,
                "wrote": s.lines[st.break_line - 1] if st.break_line <= len(s.lines) else None,
                "fixed": s.private.get("correct_step") if ended else None,  # never before the end
                "outcome": code,
                "outcome_label": label,
                "when": s.created_at.isoformat(),
            }
        )
        if gid != OTHER:
            seed = zlib.crc32(f"{student_id}{gid}{g['count']}".encode())
            g["practice"] = make_twin(gid, s.question, seed) or g["practice"]
    ordered = sorted(groups.values(), key=lambda g: g["count"], reverse=True)
    for g in ordered:
        g["examples"] = g["examples"][-3:][::-1]  # the three latest, newest first
    return {
        "sessions": len(sessions),
        "mistakes": mistakes,
        "fixed_alone": alone,
        "groups": ordered,
        "checklist": [g["tip"] for g in ordered[:5]],
        "topics": topics.summarise([(s.question, TutorState.from_json(s.state)) for s in sessions]),
    }


def forget(db: Session, student_id: str) -> int:
    shas = {
        x
        for x in db.scalars(
            select(TutorSession.photo_sha).where(TutorSession.student_id == student_id)
        )
        if x
    }
    res = db.execute(delete(TutorSession).where(TutorSession.student_id == student_id))
    db.commit()
    for sha in shas:  # a photo goes too, unless some other session still uses it
        if db.scalar(select(TutorSession.id).where(TutorSession.photo_sha == sha).limit(1)) is None:
            (get_settings().storage_path / "photos" / f"{sha}.jpg").unlink(missing_ok=True)
    return res.rowcount or 0
