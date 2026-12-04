"""Session orchestration: verify -> pick a move -> word it -> persist. One call per student turn."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Turn, TutorSession
from app.providers.router import ModelRouter
from app.services.tutor import wording
from app.services.tutor.lang import detect_lang, detect_question_lang, outcome_message, twin_intro
from app.services.tutor.policy import TutorState, classify_reply, next_move, opening_move
from app.services.tutor.spoken import spoken_to_math
from app.services.tutor.twin import make_practice, make_twin
from app.services.verifier.algebra import misconceptions


class SessionClosed(Exception):
    pass


class TurnLimit(Exception):
    pass


@dataclass
class Checker:
    """Runs a verification job (in the sandbox in production, a fake in unit tests)."""

    run: callable  # (payload: dict) -> dict


def _twin_seed(session_id: str, turns: int) -> int:
    return int(hashlib.sha256(f"{session_id}:{turns}".encode()).hexdigest()[:8], 16)


def _add_turn(db: Session, s: TutorSession, role: str, text: str, **kw) -> None:
    db.add(Turn(session_id=s.id, idx=len(s.turns), role=role, text=text, **kw))
    db.flush()
    db.refresh(s)


def _tutor_words(router, s: TutorSession, move, student_text: str = "") -> tuple[str, str]:
    st = TutorState.from_json(s.state)
    private = s.private
    return wording.render(
        router,
        move,
        break_line=st.break_line,
        prev_line=private.get("ref_line") or max(st.break_line - 1, 0),
        kind=st.kind,
        misconception=misconceptions().get(st.misconception_id or ""),
        correct_step=private.get("correct_step"),
        secrets=private.get("secrets", []),
        student_text=student_text,
        lang=private.get("lang", "en"),
    )


def start_session(
    db: Session,
    checker: Checker,
    router: ModelRouter | None,
    question: str | None,
    lines: list[str],
    student_id: str | None = None,
) -> tuple[TutorSession, dict]:
    result = checker.run({"question": question, "lines": lines, "want_private": True})
    brk = result.get("first_break")
    s = TutorSession(question=question, lines=lines, state={}, private={}, student_id=student_id)
    if brk is None:
        checked = result["overall"] in ("all_steps_check_out", "partly_checked")
        # "unchecked" keeps a page the checker could not read out of any score or progress count
        s.state = TutorState(
            break_line=0, kind="none" if checked else "unchecked", status="resolved"
        ).to_json()
        db.add(s)
        db.flush()
        db.refresh(s)
        lang = detect_question_lang(question, lines)
        s.private = {"lang": lang}
        key = {"all_steps_check_out": "all_ok", "partly_checked": "partly"}.get(result["overall"], "cannot")
        msg = outcome_message(lang, key)
        if result["overall"] in ("all_steps_check_out", "partly_checked"):
            s.twin_problem = make_practice(question, _twin_seed(s.id, 0))
        _add_turn(db, s, "tutor", msg, source="template")
        db.commit()
        return s, result
    internal = brk["internal"]
    st = TutorState(
        break_line=brk["line_no"],
        kind=brk["kind"],
        misconception_id=internal.get("misconception_id"),
    )
    s.state = st.to_json()
    s.private = {
        **result.get("private", {}),
        "ref_line": internal.get("ref_line", 0),
        "lang": detect_question_lang(question, lines),
    }
    db.add(s)
    db.flush()
    db.refresh(s)
    text, source = _tutor_words(router, s, opening_move(st))
    _add_turn(db, s, "tutor", text, level=1, source=source)
    db.commit()
    return s, result


def handle_reply(
    db: Session,
    checker: Checker,
    router: ModelRouter | None,
    session_id: str,
    text: str,
    key: str | None,
    max_turns: int,
) -> TutorSession:
    s = db.get(TutorSession, session_id)
    if s is None:
        raise KeyError(session_id)
    if key:
        seen = db.scalar(select(Turn).where(Turn.session_id == s.id, Turn.idempotency_key == key))
        if seen is not None:
            return s  # a retried request: return the stored outcome, do nothing twice
    st = TutorState.from_json(s.state)
    if st.status != "tutoring":
        raise SessionClosed(st.status)
    if len(s.turns) >= max_turns:
        raise TurnLimit()

    # Is the reply a maths line that repairs the broken step?
    attempt_ok: bool | None = None
    probe = checker.run({"question": s.question, "lines": [*s.lines[: st.break_line - 1], text]})
    last = probe["lines"][-1] if probe["lines"] else None
    if last and last["status"] == "ok":
        attempt_ok = True
    elif last and last["status"] == "break":
        attempt_ok = False
    else:
        # said aloud: "five x minus two x equals eight plus seven" is a line of maths too
        said = spoken_to_math(text)
        if said:
            probe = checker.run({"question": s.question, "lines": [*s.lines[: st.break_line - 1], said]})
            last = probe["lines"][-1] if probe["lines"] else None
            if last and last["status"] in ("ok", "break"):
                attempt_ok = last["status"] == "ok"
                text = said

    s.private = {**s.private, "lang": detect_lang(text, s.private.get("lang", "en"))}
    reply = classify_reply(text, attempt_ok)
    _add_turn(db, s, "student", text, idempotency_key=key)
    move = next_move(st, reply)
    msg, source = _tutor_words(router, s, move, text)
    if move.action == "resolve":
        s.twin_problem = make_twin(st.misconception_id, s.question, _twin_seed(s.id, st.turns))
        if s.twin_problem:
            msg += f"{twin_intro(s.private.get('lang', 'en'))} {s.twin_problem}"
    s.state = st.to_json()
    _add_turn(db, s, "tutor", msg, level=st.level, source=source)
    db.commit()  # StaleDataError here means a concurrent reply won; the API turns it into 409
    return s
