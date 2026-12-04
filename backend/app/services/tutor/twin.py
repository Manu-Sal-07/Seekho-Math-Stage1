"""Twin problems: same mistake-trap, new numbers. Code-generated and checked with SymPy.

No model is involved, so a twin can never be unsolvable or leak the original answer.
"""

from __future__ import annotations

import random
import re

import sympy as sp

from app.services.verifier import algebra
from app.services.verifier.parse import parse_question


def _signed(coef: int, var: str = "x") -> str:
    return f"{'+' if coef >= 0 else '-'} {abs(coef)}{var}"


def _quad_from_roots(p: int, q: int) -> tuple[int, int]:
    return -(p + q), p * q  # x^2 + b x + c


def _sq_of_sum(rng: random.Random, sign: int) -> str:
    a = rng.randint(2, 6) * sign  # (x + a)^2 or (x - a)^2
    p, q = rng.sample([r for r in range(-6, 7) if r != 0], 2)
    b, c = _quad_from_roots(p, q)
    # (x+a)^2 = m x + n  <=>  x^2 + (2a - m) x + (a^2 - n) = 0
    m, n = 2 * a - b, a * a - c
    left = f"(x {'+' if a > 0 else '-'} {abs(a)})^2"
    right = f"{m}x {'+' if n >= 0 else '-'} {abs(n)}" if m else f"{n}"
    return f"Solve {left} = {right}"


def _sign_transpose(rng: random.Random) -> str:
    x = rng.randint(2, 9)
    a, c = rng.randint(5, 9), rng.randint(2, 4)
    b = rng.randint(2, 9)
    # a x - b = c x + d with solution x
    d = a * x - b - c * x
    return f"Solve {a}x - {b} = {c}x {'+' if d >= 0 else '-'} {abs(d)}"


def _lost_root(rng: random.Random) -> str:
    k = rng.randint(2, 9)
    return f"Solve x^2 = {k}x"


def _ap(rng: random.Random) -> str:
    a, d, n = rng.randint(2, 9), rng.randint(2, 7), rng.randint(10, 25)
    terms = ", ".join(str(a + i * d) for i in range(3))
    suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10 if n % 100 not in (11, 12, 13) else 0, "th")
    return f"Find the {n}{suffix} term of {terms}, ..."


def _trig(rng: random.Random) -> str:
    return f"Evaluate {rng.randint(2, 5)} sin 30 deg + {rng.randint(2, 5)} cos 60 deg"


def _qf_neg_b(rng: random.Random) -> str:
    """A x^2 - B x + C = 0 with positive A, B, C and rational roots, to be solved by the formula."""
    for _ in range(40):
        a, r, m = rng.choice([1, 2, 3]), rng.randint(1, 4), rng.randint(1, 6)
        if a > 1 and m % a == 0:
            continue
        if a == 1 and m == r:
            continue
        return f"Solve {_poly_text([a, -(m + a * r), m * r])} = 0 using the quadratic formula"
    return "Solve x^2 - 5x + 6 = 0 using the quadratic formula"


GENERATORS = {
    "QF_NEG_B_SIGN": _qf_neg_b,
    "SQ_OF_SUM": lambda r: _sq_of_sum(r, 1),
    "SQ_OF_DIFF": lambda r: _sq_of_sum(r, -1),
    "SIGN_ON_TRANSPOSE": _sign_transpose,
    "LOST_ROOT": _lost_root,
    "AP_NTH_N_NOT_N_MINUS_1": _ap,
    "TRIG_SIN_COS_SWAP": _trig,
}


def make_twin(misconception_id: str | None, original: str | None, seed: int) -> str | None:
    gen = GENERATORS.get(misconception_id or "")
    if gen is None:
        return None
    rng = random.Random(seed)  # noqa: S311 - not security related
    for _ in range(20):
        text = gen(rng)
        if original and text.strip().lower() == original.strip().lower():
            continue
        parsed = parse_question(text)
        if parsed is None:
            if misconception_id == "AP_NTH_N_NOT_N_MINUS_1":
                return text  # word-style question, nothing for SymPy to solve
            continue
        if parsed.kind == "eq":
            sols = algebra.solution_set(parsed)
            if not sols or not all(isinstance(s, sp.Rational) for s in sols):
                continue  # only keep problems with clean rational answers
        return text
    return None


def _poly_text(coeffs: list[int]) -> str:
    """[2, -7, 3] -> '2x^2 - 7x + 3'"""
    out, deg = "", len(coeffs) - 1
    for i, c in enumerate(coeffs):
        if c == 0:
            continue
        power = deg - i
        body = ("x" if power == 1 else f"x^{power}" if power > 1 else "")
        mag = "" if abs(c) == 1 and body else str(abs(c))
        sign = "-" if c < 0 else "+"
        out += (f"{'-' if c < 0 else ''}{mag}{body}" if not out else f" {sign} {mag}{body}")
    return out


def make_practice(original: str | None, seed: int) -> str | None:
    """A fresh problem of the same shape as the question, for a student whose working was right.

    Same degree and the same 'by ...' method wording; clean rational answers; never the original."""
    parsed = parse_question(original or "")
    if parsed is None or parsed.kind != "eq":
        return None
    syms = list(parsed.symbols())
    if len(syms) != 1:
        return None
    try:
        degree = sp.Poly(parsed.eqs[0].d, syms[0]).degree()
    except sp.PolynomialError:
        return None
    rng = random.Random(seed)  # noqa: S311 - not security related
    method = re.search(r"\bby\b[^.?]*", original or "", flags=re.IGNORECASE)
    tail = f" {method.group(0).strip()}" if method else ""
    for _ in range(30):
        if degree == 1:
            x = rng.randint(2, 9)
            a, c = rng.randint(3, 7), rng.randint(1, 2)
            b = rng.randint(1, 9)
            d = (a - c) * x + b
            text = f"Solve {_poly_text([a, b])} = {_poly_text([c, d])}"
        elif degree == 2:
            # (x - r)(lead*x - m): clean rational roots r and m/lead, coefficients without a common factor
            lead, r, m = rng.choice([1, 2, 3]), rng.randint(1, 4), rng.randint(1, 6)
            if lead == 1 and m == r:
                continue
            if lead > 1 and m % lead == 0:
                continue
            text = f"Solve {_poly_text([lead, -(m + lead * r), m * r])} = 0"
        else:
            return None
        text += tail
        if original and text.strip().lower() == original.strip().lower():
            continue
        return text
    return None
