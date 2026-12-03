import pytest

from app.services.tutor import wording
from app.services.tutor.lang import detect_lang, local_draft
from app.services.tutor.policy import Move, classify_reply
from app.services.verifier import algebra
from app.services.verifier.engine import verify


def test_single_wrong_number_is_labelled_a_slip():
    r = verify("Solve x + y = 14, x - y = 4", ["x + y = 14", "x - y = 4", "2x = 18", "x = 8"])
    assert r.first_break.line_no == 4
    assert r.first_break.internal["misconception_id"] == "ARITH_SLIP"


def test_adding_fractions_top_and_bottom_is_caught():
    r = verify("Evaluate 1/2 + 1/3", ["1/2 + 1/3", "= 2/5"])
    assert r.first_break.internal["misconception_id"] == "FRACTION_ADD"
    assert verify("Evaluate 1/2 + 1/3", ["1/2 + 1/3", "= 5/6"]).first_break is None


def test_two_equations_with_no_real_roots_are_not_assumed_equal():
    # (x+6)^2 = 5x+5 and x^2 + 36 = 5x+5 both have no real solution; they are not the same line
    r = verify("Solve (x + 6)^2 = 5x + 5", ["(x + 6)^2 = 5x + 5", "x^2 + 36 = 5x + 5"])
    assert r.first_break and r.first_break.line_no == 2
    ok = verify("Solve (x + 6)^2 = 5x + 5", ["(x + 6)^2 = 5x + 5", "x^2 + 12x + 36 = 5x + 5"])
    assert ok.first_break is None


def test_library_entries_are_complete_and_typed():
    lib = algebra.misconceptions()
    assert len(lib) >= 9
    for m in lib.values():
        assert m["error_type"] in {"slip", "procedural", "misconception", "prerequisite"}
        assert m["counter_check"] and m["probe_question"]


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("मुझे समझ नहीं आया", "hi"),
        ("mujhe samajh nahi aaya", "hinglish"),
        ("I am not sure what to do here", "en"),
    ],
)
def test_language_detection(text, lang):
    assert detect_lang(text) == lang


def test_maths_only_reply_keeps_the_previous_language():
    assert detect_lang("3x = 1", "hi") == "hi"


def test_hindi_and_hinglish_replies_are_understood():
    assert classify_reply("मुझे समझ नहीं आया", None) == "stuck"
    assert classify_reply("answer bata do", None) == "asks_answer"
    assert classify_reply("उत्तर बता दो", None) == "asks_answer"


@pytest.mark.parametrize("lang", ["hi", "hinglish"])
def test_local_templates_exist_for_every_move_and_never_leak(lang):
    secrets = ["3x=15", "x=5"]
    for level in (1, 2, 3, 4, 5):
        move = Move("hint", level, reveals_step=level == 5)
        msg, source = wording.render(
            None, move, break_line=2, prev_line=1, kind="not_equivalent",
            misconception=None, correct_step="3x = 15", secrets=secrets, lang=lang,
        )  # fmt: skip
        assert source == "template" and "{" not in msg
        if level < 5:
            assert not wording.leaks(msg, secrets, allow_step=False, step="3x = 15")
        else:
            assert "3x = 15" in msg and "x = 5" not in msg
    for action in ("decline", "handover", "resolve"):
        assert local_draft(lang, action, 1, 2, 1, None)


def test_synthetic_eval_smoke():
    from eval.synthetic import run

    out = run(3, seed=1)
    for s in out["stats"].values():
        assert s["false_accusations"] == 0
    assert out["failures"] == []
