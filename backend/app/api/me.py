from __future__ import annotations

import secrets
import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta

from app.core.security import client_key
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.db.models import LinkCode, TutorSession
from app.db.session import get_db
from app.services import revision
from app.services.tutor.policy import TutorState

router = APIRouter(prefix="/api/me", tags=["me"])

CODE_TTL = timedelta(minutes=10)
_FAILS: dict[str, list[float]] = defaultdict(list)  # client -> times of wrong codes
MAX_FAILS_PER_MIN = 5


def _student(x_student_id: str | None = Header(default=None)) -> str:
    sid = revision.valid_student_id(x_student_id)
    if sid is None:
        raise HTTPException(400, "Missing or invalid X-Student-Id.")
    return sid


@router.get("/mistakes")
def mistakes(student: str = Depends(_student), db: Session = Depends(get_db)) -> dict:
    return revision.build_notebook(db, student)


@router.get("/sessions")
def sessions(student: str = Depends(_student), db: Session = Depends(get_db)) -> list[dict]:
    """The latest pages, so the student can carry on from any device."""
    rows = db.scalars(
        select(TutorSession)
        .where(TutorSession.student_id == student)
        .order_by(TutorSession.created_at.desc())
        .limit(8)
    ).all()
    out = []
    for s in rows:
        st = TutorState.from_json(s.state)
        out.append(
            {
                "id": s.id,
                "question": s.question,
                "status": st.status,
                "has_slip": bool(st.break_line),
                "photo": bool(s.photo_sha),
                "updated_at": (s.turns[-1].created_at if s.turns else s.created_at).isoformat(),
            }
        )
    return out


@router.get("/photo/{sha}")
def photo(sha: str, student: str = Depends(_student), db: Session = Depends(get_db)) -> Response:
    """The page photo, only for the student whose session used it."""
    own = db.scalar(
        select(TutorSession.id).where(
            TutorSession.student_id == student, TutorSession.photo_sha == sha
        )
    )
    path = get_settings().storage_path / "photos" / f"{sha}.jpg"
    if own is None or not sha.isalnum() or not path.exists():
        raise HTTPException(404, "No such photo.")
    return Response(path.read_bytes(), media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


@router.delete("")
def forget_me(student: str = Depends(_student), db: Session = Depends(get_db)) -> dict:
    return {"deleted": revision.forget(db, student)}


# ---- linking a second device


class RedeemRequest(BaseModel):
    code: str = Field(min_length=6, max_length=8)


@router.post("/link")
def make_code(student: str = Depends(_student), db: Session = Depends(get_db)) -> dict:
    now = datetime.now(UTC)
    db.execute(delete(LinkCode).where(LinkCode.expires_at < now))
    db.execute(delete(LinkCode).where(LinkCode.student_id == student))  # one live code at a time
    for _ in range(10):
        code = f"{secrets.randbelow(1_000_000):06d}"
        if db.get(LinkCode, code) is None:
            break
    db.add(LinkCode(code=code, student_id=student, expires_at=now + CODE_TTL))
    db.commit()
    return {"code": code, "expires_in": int(CODE_TTL.total_seconds())}


@router.post("/link/redeem")
def redeem(
    req: RedeemRequest,
    request: Request,
    x_student_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """Join the student who made the code. This device's own earlier pages move across with it."""
    who = client_key(request, get_settings().config.get("security", {}).get("trust_proxy", False))
    now = time.monotonic()
    _FAILS[who] = [t for t in _FAILS[who] if now - t < 60]
    if len(_FAILS[who]) >= MAX_FAILS_PER_MIN:
        raise HTTPException(429, "Too many wrong codes. Wait a minute and try again.")
    row = db.get(LinkCode, req.code)
    if row is None or row.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
        _FAILS[who].append(now)
        raise HTTPException(404, "That code is wrong or has run out. Make a new one.")
    target = row.student_id
    db.delete(row)  # single use
    mine = revision.valid_student_id(x_student_id)
    if mine and mine != target:
        db.execute(update(TutorSession).where(TutorSession.student_id == mine).values(student_id=target))
    db.commit()
    return {"student_id": target}
