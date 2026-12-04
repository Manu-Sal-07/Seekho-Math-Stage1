import pytest
import sympy as sp
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import session as session_api
from app.db.models import Base
from app.db.session import get_db
from app.main import app
from app.providers.base import ProviderError
from app.services.tutor import wording
from app.services.tutor.policy import Move, TutorState, classify_reply, next_move
from app.services.tutor.twin import GENERATORS, make_twin
from app.services.verifier import algebra
from app.services.verifier.engine import verify_job
from app.services.verifier.parse import parse_question

Q = "Solve 5x - 7 = 2x + 8"
LINES = ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1", "x = 1/3"]


# ---- policy


def test_levels_escalate_one_at_a_time_and_cap_at_five():
    st = TutorState(break_line=2, kind="not_equivalent")
    levels = [next_move(st, "attempt_wrong").level for _ in range(4)]
    assert levels == [2, 3, 4, 5]
    assert next_move(st, "attempt_wrong").action == "hint"  # still trying: stay and help


def test_a_student_who_keeps_trying_is_not_handed_over_early_but_not_kept_forever():
    st = TutorState(break_line=2, kind="not_equivalent")
    for _ in range(4):
        next_move(st, "attempt_wrong")
    moves = [next_move(st, "attempt_wrong") for _ in range(7)]
    assert all(m.action == "hint" and m.attempt for m in moves)
    assert next_move(st, "attempt_wrong").action == "handover"  # the 8th reply since the step
    assert st.status == "needs_teacher"


def test_three_replies_in_a_row_with_nothing_new_hand_over():
    st = TutorState(break_line=2, kind="x")
    for _ in range(4):
        next_move(st, "stuck")
    assert next_move(st, "stuck").action == "hint"
    assert next_move(st, "stuck").action == "hint"
    assert next_move(st, "stuck").action == "handover"


def test_explaining_in_words_resets_the_run():
    st = TutorState(break_line=2, kind="x")
    for _ in range(4):
        next_move(st, "stuck")
    next_move(st, "stuck")
    next_move(st, "stuck")
    assert next_move(st, "explains").action == "hint"
    assert next_move(st, "stuck").action == "hint"


def test_only_level_five_may_reveal_the_step():
    st = TutorState(break_line=2, kind="x")
    moves = [next_move(st, "stuck") for _ in range(4)]
    assert [m.reveals_step for m in moves] == [False, False, False, True]


def test_asking_for_the_answer_is_not_rewarded_with_a_bigger_hint():
    st = TutorState(break_line=2, kind="x")
    first = next_move(st, "asks_answer")
    assert first.action == "decline" and st.level == 1
    assert next_move(st, "asks_answer").level == 2  # persistent asking is treated as stuck


def test_resolution_ends_tutoring():
    st = TutorState(break_line=2, kind="x")
    assert next_move(st, "resolved").action == "resolve" and st.status == "resolved"


@pytest.mark.parametrize(
    ("text", "attempt", "expected"),
    [
        ("5x - 2x = 8 + 7", True, "resolved"),
        ("3x = 1", False, "attempt_wrong"),
        ("just tell me the answer", None, "asks_answer"),
        ("mujhe samajh nahi aaya", None, "stuck"),
        ("I think I moved it wrongly", None, "explains"),
    ],
)
def test_reply_classification(text, attempt, expected):
    assert classify_reply(text, attempt) == expected


# ---- leak guard and wording


class FakeRouter:
    def __init__(self, message=None, fail=False):
        self.message, self.fail = message, fail

    def candidates(self, role):
        return [object()]

    def generate_json(self, role, **kw):
        from app.providers.base import Candidate

        if self.fail:
            from app.providers.router import AllProvidersFailed

            raise AllProvidersFailed(role, ["down"])
        return wording.TutorText(message=self.message), Candidate("gemini", "fake")


def _render(router, level, step="3x = 15", secrets=("3x=15", "x=5")):
    move = Move("hint", level, reveals_step=level == 5)
    return wording.render(
        router, move, break_line=2, prev_line=1, kind="not_equivalent",
        misconception=None, correct_step=step, secrets=list(secrets),
    )  # fmt: skip


def test_leaky_model_output_is_replaced_by_the_template():
    msg, source = _render(FakeRouter("Easy: the answer is x = 5!"), level=2)
    assert source == "template" and "x = 5" not in msg
    msg, source = _render(FakeRouter("Write 3x = 15 here."), level=3)
    assert source == "template"


def test_clean_model_output_is_used_and_level5_may_show_the_step_but_not_the_answer():
    msg, source = _render(FakeRouter("Look at line 2 again, gently."), level=2)
    assert source == "gemini:fake"
    msg, source = _render(FakeRouter("Here is the step: 3x = 15. Continue."), level=5)
    assert source == "gemini:fake"
    msg, source = _render(FakeRouter("So x = 5."), level=5)
    assert source == "template" and "x = 5" not in msg


def test_templates_never_contain_the_secrets_before_level_five():
    for level in (1, 2, 3, 4):
        msg, _ = _render(None, level)
        assert not wording.leaks(msg, ["3x=15", "x=5"], allow_step=False, step="3x = 15")


def test_no_models_available_falls_back_to_template():
    msg, source = _render(FakeRouter(fail=True), level=1)
    assert source == "template" and "line 2" in msg


def test_every_misconception_has_the_fields_the_tutor_uses():
    for m in algebra.misconceptions().values():
        assert m["counter_check"] and m["probe_question"]


# ---- twin problems


@pytest.mark.parametrize("mid", sorted(GENERATORS))
def test_twins_are_new_parseable_and_have_clean_answers(mid):
    for seed in range(15):
        text = make_twin(mid, "original question", seed)
        assert text, (mid, seed)
        p = parse_question(text)
        if p is not None and p.kind == "eq":
            sols = algebra.solution_set(p)
            assert sols and all(isinstance(s, sp.Rational) for s in sols)


def test_twin_is_deterministic_per_seed_and_differs_from_original():
    assert make_twin("LOST_ROOT", None, 3) == make_twin("LOST_ROOT", None, 3)
    assert make_twin("LOST_ROOT", "Solve x^2 = 4x", 1) != "Solve x^2 = 4x"
    assert make_twin("UNKNOWN", None, 1) is None


# ---- full session flow (real verifier job, in-memory DB, no network)


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    maker = sessionmaker(engine, expire_on_commit=False)

    def db():
        with maker() as s:
            yield s

    class Direct:  # run the verifier in-process: same code, no subprocess
        run = staticmethod(verify_job)

    app.dependency_overrides[get_db] = db
    app.dependency_overrides[session_api.get_checker] = lambda: Direct
    session_api.get_router.cache_clear()
    app.dependency_overrides[session_api.get_router] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_full_flow_hints_then_fix_then_twin(client):
    r = client.post("/api/session", json={"question": Q, "lines": LINES}).json()
    sid = r["id"]
    assert r["status"] == "tutoring" and r["break_line"] == 2 and r["level"] == 1
    assert "line 2" in r["messages"][-1]["text"]
    dump = str(r)
    assert "SIGN_ON_TRANSPOSE" not in dump and "private" not in dump

    wrong = client.post(f"/api/session/{sid}/reply", json={"text": "3x = 1"}).json()
    assert wrong["level"] == 2 and wrong["status"] == "tutoring"

    fixed = client.post(f"/api/session/{sid}/reply", json={"text": "5x - 2x = 8 + 7"}).json()
    assert fixed["status"] == "resolved"
    assert fixed["twin_problem"] and fixed["twin_problem"] in fixed["messages"][-1]["text"]
    assert "x = 5" not in " ".join(m["text"] for m in fixed["messages"])  # never given the answer

    assert client.post(f"/api/session/{sid}/reply", json={"text": "hi"}).status_code == 409


def test_level_five_shows_the_step_but_not_the_final_answer(client):
    sid = client.post("/api/session", json={"question": Q, "lines": LINES}).json()["id"]
    for _ in range(4):
        r = client.post(f"/api/session/{sid}/reply", json={"text": "I don't know"}).json()
    assert r["level"] == 5
    last = r["messages"][-1]["text"]
    assert "3x = 15" in last and "x = 5" not in last


def test_stalling_at_level_five_hands_over_to_a_teacher(client):
    sid = client.post("/api/session", json={"question": Q, "lines": LINES}).json()["id"]
    for _ in range(7):
        r = client.post(f"/api/session/{sid}/reply", json={"text": "no idea"}).json()
    assert r["status"] == "needs_teacher"


def test_retried_request_with_same_key_is_not_processed_twice(client):
    sid = client.post("/api/session", json={"question": Q, "lines": LINES}).json()["id"]
    h = {"Idempotency-Key": "abc"}
    a = client.post(f"/api/session/{sid}/reply", json={"text": "3x = 1"}, headers=h).json()
    b = client.post(f"/api/session/{sid}/reply", json={"text": "3x = 1"}, headers=h).json()
    assert a == b and len(b["messages"]) == 3  # opening hint + student + tutor, once


def test_correct_work_gets_no_tutoring_and_missing_session_is_404(client):
    ok = client.post(
        "/api/session",
        json={"question": Q, "lines": ["5x - 7 = 2x + 8", "5x - 2x = 8 + 7", "3x = 15", "x = 5"]},
    ).json()
    assert ok["status"] == "resolved" and ok["break_line"] is None
    assert client.get("/api/session/nope").status_code == 404


def test_turn_limit(client, monkeypatch):
    from app.core.settings import get_settings

    get_settings().config["limits"]["max_turns_per_session"] = 3
    try:
        sid = client.post("/api/session", json={"question": Q, "lines": LINES}).json()["id"]
        client.post(f"/api/session/{sid}/reply", json={"text": "hmm"})
        assert client.post(f"/api/session/{sid}/reply", json={"text": "hmm"}).status_code == 429
    finally:
        get_settings().config["limits"]["max_turns_per_session"] = 40


def test_provider_error_class_still_importable():
    assert issubclass(ProviderError, RuntimeError)
