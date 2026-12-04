"""Cases taken from real handwritten pages (the photos themselves are not in the repo)."""

from app.services.verifier.engine import verify

AP_Q = "Find the 20th term of 3, 8, 13"
QUAD_Q = "Solve x^2 - 5*x + 6 = 0"


def test_defining_a_new_value_is_not_a_mistake():
    r = verify(AP_Q, ["a = 3", "d = 8 - 3 = 5", "n = 20", "a_n = a + (n-1)*d"])
    assert r.first_break is None


def test_ap_formula_without_n_minus_1_is_found_on_its_own_line():
    r = verify(AP_Q, ["a = 3", "d = 8 - 3 = 5", "n = 20", "a_n = a + n*d", "a_20 = 3 + 20*(5)"])
    assert r.first_break and r.first_break.line_no == 4 and r.first_break.kind == "formula_wrong"


def test_factors_listed_with_a_comma_are_checked_as_roots():
    lines = ["x^2 - 5*x + 6 = 0", "(x - 2)*(x - 3) = 0", "x - 2 = 0, x - 3 = 0", "x = 2, x = 3"]
    assert verify(QUAD_Q, lines).overall == "all_steps_check_out"


def test_a_wrong_factor_in_a_comma_list_is_found():
    lines = ["x^2 - 5*x + 6 = 0", "(x - 2)*(x - 3) = 0", "x - 2 = 0, x - 4 = 0"]
    r = verify(QUAD_Q, lines)
    assert r.first_break and r.first_break.line_no == 3


def test_reader_response_carries_other_questions():
    from app.services.reader_schema import ReadResult

    r = ReadResult(question_text="Solve x+y=14", other_questions=["Eval 2 sin 30"])
    assert r.other_questions == ["Eval 2 sin 30"]


def test_after_the_step_is_shown_the_tutor_asks_for_the_line():
    from app.services.tutor.policy import TutorState, next_move

    st = TutorState(break_line=5, kind="not_equivalent", level=5)
    first = next_move(st, "other")
    assert first.reveals_step and first.retry and st.status == "tutoring"
    assert next_move(st, "other").action == "handover"
