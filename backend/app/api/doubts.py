from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import doubts
from app.services.revision import valid_student_id

router = APIRouter(prefix="/api/doubts", tags=["doubts"])


def _student(x_student_id: str | None = Header(default=None)) -> str:
    sid = valid_student_id(x_student_id)
    if sid is None:
        raise HTTPException(400, "Missing or invalid X-Student-Id.")
    return sid


class NewDoubt(BaseModel):
    question: str = Field(min_length=1, max_length=400)


@router.post("")
def share(req: NewDoubt, student: str = Depends(_student), db: Session = Depends(get_db)) -> dict:
    try:
        d = doubts.create(db, student, req.question)
    except doubts.DoubtRefused as e:
        raise HTTPException(422, str(e)) from None
    return {"code": d.code, "question": d.question, "expires_at": d.expires_at.isoformat()}


@router.get("/mine")
def mine(student: str = Depends(_student), db: Session = Depends(get_db)) -> list[dict]:
    return doubts.mine(db, student)


@router.get("/{code}")
def look(code: str, student: str = Depends(_student), db: Session = Depends(get_db)) -> dict:
    d = doubts.live(db, code)
    if d is None:
        raise HTTPException(404, "That doubt was not found or has expired.")
    return {"code": d.code, "question": d.question, "mine": d.owner_id == student}


@router.delete("/{code}")
def delete(code: str, student: str = Depends(_student), db: Session = Depends(get_db)) -> dict:
    if not doubts.remove(db, student, code):
        raise HTTPException(404, "Not found.")
    return {"deleted": True}
