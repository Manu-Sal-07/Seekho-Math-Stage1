from app.services.tutor.twin import make_practice
from app.services.verifier.engine import verify
from app.services.verifier.parse import parse_line

B = chr(92)  # handwriting often gives +\- for the plus-minus sign
PM = f" +{B}- "
Q = "Solve 2x^2 - 7x + 3 = 0 by formula"


def working(*, wrong_sign: bool = False) -> list[str]:
    seven = "-7" if wrong_sign else "7"
    return [
        "a = 2, b = -7, c = 3",
        f"x = (-b{PM}sqrt(b^2 - 4*a*c))/(2*a)",
        f"x = (-(-7){PM}sqrt((-7)^2 - 4*(2)*(3)))/(2*(2))",
        f"x = (7{PM}sqrt(49 - 24))/4",
        f"x = ({seven}{PM}sqrt(25))/4",
        f"x = ({seven}{PM}5)/4",
    ]


def test_plus_minus_is_two_roots():
    for text in (f"x = (7{PM}5)/4", "x = (7 ± 5)/4", "x = (7 +/- 5)/4"):
        p = parse_line(text)
        assert p.kind == "or" and sorted(map(str, (q.rhs for q in p.eqs))) == ["1/2", "3"]


def test_correct_formula_working_is_all_clear():
    r = verify(Q, working())
    assert r.overall == "all_steps_check_out" and r.first_break is None


def test_sign_slip_after_plus_minus_is_found():
    r = verify(Q, working(wrong_sign=True))
    assert r.first_break is not None and r.first_break.line_no == 5


def test_practice_problem_has_the_same_shape_and_is_new():
    text = make_practice(Q, 7)
    assert text and text != Q and text.startswith("Solve") and text.endswith("by formula")


def test_photo_case_forgot_the_sign_of_b_is_found_and_named():
    # "using quadratic formula" in the question, a "= ..." line under the formula, b = -7 used as -7
    from app.services.verifier.engine import verify_job

    lines = [
        "2x^2 - 7x + 3",
        "ax^2 + bx + c = 0",
        "a = 2, b = -7, c = 3",
        "x = (-b ± sqrt(b^2 - 4ac))/(2a)",
        "= (-7 ± sqrt(49 - 24))/4",
        "x = (-7 ± 5)/4",
    ]
    out = verify_job({"question": "Solve 2x^2 - 7x + 3 = 0 using quadratic formula", "lines": lines, "want_private": True})
    brk = out["first_break"]
    assert brk["line_no"] == 5 and brk["internal"]["misconception_id"] == "QF_NEG_B_SIGN"
    assert brk["internal"]["ref_line"] == 4
    assert out["private"]["correct_step"].startswith("x = (7")
