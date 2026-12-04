from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import revision

router = APIRouter(prefix="/api/me", tags=["me"])


def _student(x_student_id: str | None = Header(default=None)) -> str:
    sid = revision.valid_student_id(x_student_id)
    if sid is None:
        raise HTTPException(400, "Missing or invalid X-Student-Id.")
    return sid


@router.get("/mistakes")
def mistakes(student: str = Depends(_student), db: Session = Depends(get_db)) -> dict:
    return revision.build_notebook(db, student)


@router.delete("")
def forget_me(student: str = Depends(_student), db: Session = Depends(get_db)) -> dict:
    return {"deleted": revision.forget(db, student)}
