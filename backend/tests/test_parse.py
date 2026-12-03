import pytest
import sympy as sp

from app.services.verifier.parse import ParseError, parse_line, parse_question

x, y = sp.symbols("x y", real=True)


def eq(text):
    p = parse_line(text)
    assert p.kind == "eq", p.kind
    return p.eqs[0]


def test_basic_equation_and_implicit_multiplication():
    q = eq("5x - 7 = 2x + 8")
    assert sp.simplify(q.d - (3 * x - 15)) == 0
    assert eq("x(x - 2) - 3(x - 2) = 0").lhs.expand() == x**2 - 5 * x + 6
    assert eq("2(x+3) = 10").lhs.expand() == 2 * x + 6


def test_power_binds_tighter_than_implicit_multiplication():
    assert eq("2x^2 = 8").lhs == 2 * x**2
    assert eq("x² − 5x + 6 = 0").lhs == x**2 - 5 * x + 6  # unicode minus and superscript
    assert eq("x**2 = 4").lhs == x**2


def test_degrees_are_assumed_for_numeric_trig_arguments():
    p = parse_line("2 sin 30 + 3 cos 60")
    assert sp.simplify(p.exprs[0] - sp.Rational(5, 2)) == 0
    assert parse_line("sin 30°").exprs[0] == sp.Rational(1, 2)
    assert parse_line("tan 45").exprs[0] == 1
    assert sp.simplify(parse_line("cosec 30").exprs[0] - 2) == 0


def test_square_roots_and_fractions():
    assert parse_line("sqrt(25)").exprs[0] == 5
    assert parse_line("√3/2").exprs[0] == sp.sqrt(3) / 2
    assert parse_line("= 2(sqrt(3)/2) + 3(1/2)").continuation is True
    assert parse_line("(2 sqrt(3) + 3)/2").exprs[0] == sp.sqrt(3) + sp.Rational(3, 2)


def test_label_and_prefix_stripping():
    assert eq("(1) x + y = 14").rhs == 14
    assert eq("Add (1) & (2): 2x = 18").rhs == 18


def test_lists():
    p = parse_line("x - 2 = 0 or x - 3 = 0")
    assert p.kind == "or" and len(p.eqs) == 2
    assert parse_line("x = 2, x = 3").kind == "or"  # solutions of one variable
    assert parse_line("a = 3, d = 5, n = 20").kind == "and"  # different variables
    assert parse_line("x + y = 14, x - y = 4").kind == "and"


def test_subscripted_names_and_dot_as_times():
    q = eq("a_n = a + n.d")
    assert sp.Symbol("a_n", real=True) == q.lhs
    assert (
        sp.simplify(
            q.rhs
            - (sp.Symbol("a", real=True) + sp.Symbol("n", real=True) * sp.Symbol("d", real=True))
        )
        == 0
    )
    assert eq("a_20 = 3 + 20.5").rhs == sp.Rational(47, 2)  # a decimal point, as written


def test_terms_are_kept_as_written_for_sign_checks():
    q = eq("5x - 7 = 2x + 8")
    assert sorted(map(str, q.lterms)) == sorted(["5*x", "-7"])
    assert sorted(map(str, q.rterms)) == sorted(["2*x", "8"])


@pytest.mark.parametrize(
    "bad",
    [
        "__import__('os').system('echo hi')",
        "open('secrets.txt').read()",
        "().__class__.__bases__",
        "lambda",
        "x = ...",
        "x = …",
        "5x - 8 - ?",
        "इसलिए 5x - 8 - 7",
        "x ± 5 = 0",
        "x < 5",
        "2 3",
        "sin",
        "(x + 1",
        "x + ",
        "1/0",
        "x^x",
        "x^1000000",
        "9^9^9^9",
        "sqrt(-4)",
        "x" * 400,
        "(" * 60 + "x" + ")" * 60,
        "+".join(["x"] * 200),
    ],
)
def test_hostile_or_unreadable_input_raises_parse_error_never_executes(bad):
    with pytest.raises(ParseError):
        parse_line(bad)


def test_no_code_is_executed(tmp_path, monkeypatch):
    marker = tmp_path / "pwned"
    payload = f"__import__('pathlib').Path(r'{marker}').write_text('x')"
    with pytest.raises(ParseError):
        parse_line(payload)
    assert not marker.exists()


def test_question_parsing():
    q = parse_question("Solve 2x^2 - 7x + 3 = 0 by formula")
    assert q is not None and q.kind == "eq"
    q = parse_question("Evaluate 2 sin 30 deg + 3 cos 60 deg")
    assert q is not None and q.kind == "expr" and sp.simplify(q.exprs[0] - sp.Rational(5, 2)) == 0
    assert parse_question("Solve x + y = 14, x - y = 4").kind == "and"
    assert parse_question("Find the 20th term of 3, 8, 13, ...") is None
    assert parse_question("") is None
