from app.services.reader_schema import ReadLine, ReadResult
from app.services.reconcile import lines_agree, normalize_expr, reconcile


def line(n, expr, conf=0.95, **kw):
    return ReadLine(line_no=n, latex=expr, plain_expr=expr, confidence=conf, **kw)


def result(*exprs):
    return ReadResult(question_text="q", lines=[line(i + 1, e) for i, e in enumerate(exprs)])


def test_formatting_differences_agree():
    assert lines_agree("x^2 - 5x + 6 = 0", "x**2-5*x+6=0".replace("*x", "x"), 0.92)
    assert normalize_expr("2×x − 3") == normalize_expr("2x-3") == "2x-3"


def test_over_correction_is_disputed():
    # The classic failure: one reader "fixes" the student's wrong expansion.
    assert not lines_agree("x^2 + 9 = 2x + 15", "x^2 + 6x + 9 = 2x + 15", 0.92)


def test_single_changed_digit_is_never_agreement_even_in_a_long_line():
    long_a = "3x^2 + 12x - 45 + 7 = 2x^2 + 5x + 100"
    long_b = "3x^2 + 12x - 45 + 7 = 2x^2 + 5x + 180"
    assert not lines_agree(long_a, long_b, 0.92)


def test_agreed_lines_need_no_confirmation_when_confident():
    lines, warnings = reconcile(result("x+1=2", "x=1"), result("x + 1 = 2", "x = 1"))
    assert [ln.status for ln in lines] == ["agreed", "agreed"]
    assert not any(ln.needs_confirmation for ln in lines)
    assert warnings == []


def test_disputed_line_keeps_both_readings_and_asks_student():
    lines, warnings = reconcile(
        result("2x = 18", "x = 8"), result("2x = 18", "x = 9"),
    )  # fmt: skip
    assert lines[0].status == "agreed"
    assert lines[1].status == "disputed"
    assert lines[1].needs_confirmation
    assert lines[1].plain_expr == "x = 8"  # primary reading kept
    assert lines[1].alt_plain_expr == "x = 9"  # other reading offered
    assert any("disagree" in w for w in warnings)


def test_low_confidence_line_is_flagged_even_if_agreed():
    p = ReadResult(lines=[line(1, "x=1", conf=0.4)])
    lines, _ = reconcile(p, ReadResult(lines=[line(1, "x=1")]))
    assert lines[0].status == "agreed" and lines[0].needs_confirmation


def test_single_reader_is_flagged_not_trusted():
    lines, warnings = reconcile(result("x=1"), None)
    assert lines[0].status == "single_reader"
    assert any("one reader" in w.lower() for w in warnings)


def test_different_line_counts_warn_and_align_by_similarity():
    lines, warnings = reconcile(result("a=1", "b=2", "c=3"), result("a=1", "c=3"))
    assert any("different numbers of lines" in w for w in warnings)
    by_expr = {ln.plain_expr: ln.status for ln in lines}
    assert by_expr["a=1"] == "agreed" and by_expr["c=3"] == "agreed"
    assert by_expr["b=2"] == "single_reader"
