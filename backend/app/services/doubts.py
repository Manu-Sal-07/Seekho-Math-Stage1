"""Shared doubts: a student posts a question, friends try it, the owner sees how it went.

What travels: the question text only. A friend's working and chat stay with the friend; the owner
sees "Friend 1 fixed it on their own", never what was written. Codes expire, and the owner can
delete a doubt at any time.
"""

from __future__ import annotations

import re
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Doubt, TutorSession
from app.services.tutor.policy import TutorState

ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # no 0/O/1/I to misread
TTL = timedelta(days=7)
MAX_OPEN_PER_STUDENT = 20
_CODE = re.compile(r"^[A-Z0-9]{6,12}$")


class DoubtRefused(ValueError):
    pass


def normalise_code(raw: str) -> str:
    return re.sub(r"[\s-]", "", raw or "").upper()


def check_question(q: str) -> str:
    q = " ".join((q or "").split())
    if len(q) < 5 or not re.search(r"\d", q) or not re.search(r"[=+\-*/^√x-z]|\bfind\b|\bsolve\b", q, re.I):
        raise DoubtRefused("Write the maths question itself, with its numbers.")
    if len(q) > 300:
        raise DoubtRefused("Keep the question under 300 characters.")
    if re.search(r"https?://|www\.|@\w+\.\w+", q, re.I):
        raise DoubtRefused("Links and addresses can't be shared here.")
    return q


def create(db: Session, owner: str, question: str) -> Doubt:
    q = check_question(question)
    now = datetime.now(UTC)
    open_ones = db.scalars(select(Doubt).where(Doubt.owner_id == owner)).all()
    if sum(1 for d in open_ones if _aware(d.expires_at) > now) >= MAX_OPEN_PER_STUDENT:
        raise DoubtRefused("You have many shared doubts open. Delete one first.")
    while True:
        code = "".join(secrets.choice(ALPHABET) for _ in range(8))
        if db.scalar(select(Doubt).where(Doubt.code == code)) is None:
            break
    d = Doubt(code=code, owner_id=owner, question=q, expires_at=now + TTL)
    db.add(d)
    db.commit()
    return d


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def live(db: Session, code: str) -> Doubt | None:
    code = normalise_code(code)
    if not _CODE.match(code):
        return None
    d = db.scalar(select(Doubt).where(Doubt.code == code))
    return d if d and _aware(d.expires_at) > datetime.now(UTC) else None


def _label(st: TutorState) -> tuple[str, str]:
    if st.kind == "unchecked":
        return "open", "tried it, but the page could not be checked"
    if st.status == "resolved":
        return ("alone", "fixed it on their own") if st.level <= 2 else ("hints", "got there with hints")
    if st.status == "needs_teacher":
        return "stuck", "got stuck"
    if not st.break_line and st.status != "tutoring":
        return "clean", "worked it with no slips"
    return "open", "still working"


def mine(db: Session, owner: str) -> list[dict]:
    now = datetime.now(UTC)
    out = []
    for d in db.scalars(
        select(Doubt).where(Doubt.owner_id == owner).order_by(Doubt.created_at.desc())
    ):
        tries = db.scalars(
            select(TutorSession).where(TutorSession.doubt_id == d.id).order_by(TutorSession.created_at)
        ).all()
        friends: dict[str, int] = {}
        attempts = []
        for s in tries:
            if s.student_id == owner:
                continue  # the owner trying their own doubt is not a friend
            n = friends.setdefault(s.student_id or s.id, len(friends) + 1)
            code, label = _label(TutorState.from_json(s.state))
            attempts.append({"who": f"Friend {n}", "outcome": code, "label": label})
        out.append(
            {
                "code": d.code,
                "question": d.question,
                "expired": _aware(d.expires_at) <= now,
                "expires_at": _aware(d.expires_at).isoformat(),
                "friends": len(friends),
                "attempts": attempts,
            }
        )
    return out


def remove(db: Session, owner: str, code: str) -> bool:
    d = db.scalar(select(Doubt).where(Doubt.code == normalise_code(code), Doubt.owner_id == owner))
    if d is None:
        return False
    for s in db.scalars(select(TutorSession).where(TutorSession.doubt_id == d.id)):
        s.doubt_id = None  # friends keep their own sessions; the link to the doubt goes
    db.delete(d)
    db.commit()
    return True
