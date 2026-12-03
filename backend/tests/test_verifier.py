import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.verifier.engine import verify
from app.services.verifier.sandbox import Sandbox, SandboxTimeout

GOLDEN = json.loads(
    (Path(__file__).parents[1] / "eval" / "golden" / "labels.json").read_text(encoding="utf-8")
)
client = TestClient(app)


@pytest.mark.parametrize("label", GOLDEN, ids=[g["image"] for g in GOLDEN])
def test_golden_first_break_is_found_exactly(label):
    r = verify(label["question"], label["lines"])
    got = r.first_break.line_no if r.first_break else None
    assert got == label["first_break_line"]
    if label.get("misconception_id") and r.first_break:
        assert r.first_break.internal.get("misconception_id") == label["misconception_id"]


def test_correct_work_is_never_flagged():
    r = verify("Solve x^2 - 5x + 6 = 0", ["x^2 - 5x + 6 = 0", "(x - 2)(x - 3) = 0", "x = 2, x = 3"])
    assert r.first_break is None and r.overall == "all_steps_check_out"


def test_a_different_valid_method_is_not_flagged():
    # quadratic formula route to the same roots, written as an 'or' list
    r = verify("Solve x^2 - 5x + 6 = 0", ["x^2 - 5x + 6 = 0", "x = 2 or x = 3"])
    assert r.first_break is None


def test_scaling_and_rearranging_are_fine():
    r = verify("Solve 5x - 7 = 2x + 8", ["5x - 7 = 2x + 8", "5x - 2x = 8 + 7", "3x = 15", "x = 5"])
    assert r.first_break is None and r.overall == "all_steps_check_out"
    r = verify("Solve 2x + 4 = 10", ["2x + 4 = 10", "4x + 8 = 20"])
    assert r.first_break is None


def test_dividing_by_the_unknown_loses_a_root():
    r = verify("Solve x^2 = 3x", ["x^2 = 3x", "x = 3"])
    assert r.first_break and r.first_break.kind == "lost_root"
    assert r.first_break.internal["misconception_id"] == "LOST_ROOT"


def test_square_of_difference_is_named():
    r = verify("Solve (x - 3)^2 = 4", ["(x - 3)^2 = 4", "x^2 + 9 = 4"])
    assert r.first_break and r.first_break.internal["misconception_id"] == "SQ_OF_DIFF"


def test_only_the_first_break_is_reported_and_consistent_carry_forward_is_not_blamed():
    r = verify("Solve 5x - 7 = 2x + 8", ["5x - 7 = 2x + 8", "3x = 1", "x = 1/3"])
    assert r.first_break.line_no == 2
    assert len(r.lines) == 2  # stops at the first break; nothing after is judged


def test_first_line_that_is_not_the_question_is_a_copy_mismatch():
    r = verify("Solve 5x - 7 = 2x + 8", ["5x - 7 = 2x + 9"])
    assert r.first_break.kind == "copy_mismatch"


def test_ap_formula_correct_and_substitution_checked():
    ok = ["a = 3, d = 5, n = 20", "a_n = a + (n - 1)d", "a_20 = 3 + 19*5", "a_20 = 98"]
    r = verify("Find the 20th term of 3, 8, 13, ...", ok)
    assert r.first_break is None
    bad = ["a = 3, d = 5, n = 20", "a_n = a + (n - 1)d", "a_20 = 3 + 20*5"]
    r = verify("Find the 20th term of 3, 8, 13, ...", bad)
    assert r.first_break.line_no == 3 and r.first_break.kind == "substitution_wrong"


# ---- never accuse when unsure


def test_unreadable_line_is_unverifiable_not_wrong_and_blocks_blame_after_it():
    r = verify("Solve 5x - 7 = 2x + 8", ["5x - 7 = 2x + 8", "इसलिए 5x - 8", "3x = 1"])
    assert r.first_break is None
    assert [v.status for v in r.lines] == ["ok", "unverifiable", "unverifiable"]
    assert r.overall == "partly_checked"


def test_unknown_question_still_checks_the_steps_between_lines():
    r = verify("Prove that the sum of two odd numbers is even", ["x + 1 = 2", "x = 5"])
    assert r.first_break is not None and r.first_break.line_no == 2


def test_nothing_checkable_says_cannot_check():
    r = verify(None, ["x = ...", "?"])
    assert r.overall == "cannot_check" and r.first_break is None


def test_hostile_lines_never_execute_and_never_blame():
    r = verify("Solve x + 1 = 2", ["x + 1 = 2", "__import__('os').system('echo hi')", "x = 1"])
    assert r.first_break is None


# ---- sandbox


def test_sandbox_kills_an_overrunning_job_and_recovers():
    import time

    sb = Sandbox(target=time.sleep, timeout_s=1.0)
    try:
        with pytest.raises(SandboxTimeout):
            sb.run(30)
        assert sb.restarts == 1
        assert sb.run(0) is None  # the replacement worker works
    finally:
        sb.close()


# ---- API


def test_api_verify_hides_internal_and_finds_break():
    resp = client.post(
        "/api/verify",
        json={"question": "Solve 5x - 7 = 2x + 8", "lines": ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7"]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["overall"] == "break_found" and body["first_break"]["line_no"] == 2
    assert "internal" not in body["first_break"]
    assert "SIGN_ON_TRANSPOSE" not in resp.text


def test_api_rejects_oversize_input():
    assert client.post("/api/verify", json={"lines": []}).status_code == 422
    assert client.post("/api/verify", json={"lines": ["x"] * 41}).status_code == 422
    r = client.post("/api/verify", json={"lines": ["x=" + "1" * 400]})
    assert r.status_code == 200 and r.json()["overall"] == "cannot_check"
