from __future__ import annotations

import asyncio
from functools import lru_cache

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.api.verify import get_sandbox
from app.core.settings import get_settings
from app.db.models import TutorSession
from app.db.session import get_db
from app.providers.router import ModelRouter
from app.services.revision import valid_student_id
from app.services.tutor import service
from app.services.tutor.policy import TutorState
from app.services.verifier.sandbox import SandboxError, SandboxTimeout

router = APIRouter(prefix="/api", tags=["session"])


class StartRequest(BaseModel):
    question: str | None = Field(default=None, max_length=500)
    lines: list[str] = Field(min_length=1, max_length=40)
    photo_sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    boxes: list[list[int] | None] | None = Field(default=None, max_length=40)
    doubt_code: str | None = Field(default=None, max_length=12)


class ReplyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=300)


class MessageOut(BaseModel):
    role: str
    text: str
    level: int | None = None
    source: str | None = None  # 'template' or the model that worded it


class SessionView(BaseModel):
    id: str
    status: str
    break_line: int | None
    level: int | None
    messages: list[MessageOut]
    twin_problem: str | None = None
    lang: str = "en"
    question: str | None = None
    lines: list[str] = []
    boxes: list[list[int] | None] | None = None
    photo_sha: str | None = None
    updated_at: str | None = None


@lru_cache
def get_router() -> ModelRouter:
    return ModelRouter(get_settings())


def get_checker() -> service.Checker:
    def run(payload: dict) -> dict:
        try:
            return get_sandbox().run(payload)
        except (SandboxTimeout, SandboxError) as exc:
            raise HTTPException(503, "The checker is busy; please try again.") from exc

    return service.Checker(run=run)


def _view(s: TutorSession) -> SessionView:
    st = TutorState.from_json(s.state)
    return SessionView(
        id=s.id,
        status=st.status,
        break_line=st.break_line or None,
        level=st.level if st.break_line else None,
        messages=[MessageOut(role=t.role, text=t.text, level=t.level, source=t.source) for t in s.turns],
        twin_problem=s.twin_problem,
        lang=s.private.get("lang", "en"),
        question=s.question,
        lines=s.lines,
        boxes=s.boxes,
        photo_sha=s.photo_sha,
        updated_at=(s.turns[-1].created_at if s.turns else s.created_at).isoformat(),
    )


def _owned(db: Session, session_id: str, student: str | None) -> None:
    """A session that belongs to a student is only theirs. Anonymous ones stay open."""
    s = db.get(TutorSession, session_id)
    if s is not None and s.student_id and s.student_id != student:
        raise HTTPException(404, "No such session.")


@router.post("/session", response_model=SessionView)
async def start(
    req: StartRequest,
    x_student_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
    checker: service.Checker = Depends(get_checker),
    models: ModelRouter | None = Depends(get_router),
) -> SessionView:
    limit = get_settings().config["limits"]["max_expr_chars"]
    if any(len(x) > limit for x in req.lines):
        raise HTTPException(422, "A line is too long.")
    s, _ = await asyncio.to_thread(
        service.start_session, db, checker, models, req.question, req.lines,
        valid_student_id(x_student_id),
    )
    if req.photo_sha or req.boxes:
        s.photo_sha, s.boxes = req.photo_sha, req.boxes
        db.commit()
    if req.doubt_code:
        from app.services import doubts

        d = doubts.live(db, req.doubt_code)
        if d is not None:
            s.doubt_id = d.id
            db.commit()
    return _view(s)


@router.post("/session/{session_id}/reply", response_model=SessionView)
async def reply(
    session_id: str,
    req: ReplyRequest,
    idempotency_key: str | None = Header(default=None, max_length=64),
    x_student_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
    checker: service.Checker = Depends(get_checker),
    models: ModelRouter | None = Depends(get_router),
) -> SessionView:
    _owned(db, session_id, valid_student_id(x_student_id))
    max_turns = get_settings().config["limits"]["max_turns_per_session"]
    try:
        s = await asyncio.to_thread(
            service.handle_reply,
            db, checker, models, session_id, req.text, idempotency_key, max_turns,
        )  # fmt: skip
    except KeyError:
        raise HTTPException(404, "No such session.") from None
    except service.SessionClosed:
        raise HTTPException(409, "This session has finished.") from None
    except service.TurnLimit:
        raise HTTPException(429, "This session has reached its turn limit.") from None
    except StaleDataError:
        db.rollback()
        raise HTTPException(409, "Another reply was processed first; reload.") from None
    return _view(s)


@router.get("/session/{session_id}", response_model=SessionView)
def get_session(
    session_id: str,
    x_student_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> SessionView:
    _owned(db, session_id, valid_student_id(x_student_id))
    s = db.get(TutorSession, session_id)
    if s is None:
        raise HTTPException(404, "No such session.")
    return _view(s)
