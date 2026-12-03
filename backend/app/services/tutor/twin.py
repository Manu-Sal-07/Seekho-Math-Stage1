"""Twin problems: same mistake-trap, new numbers. Code-generated and checked with SymPy.

No model is involved, so a twin can never be unsolvable or leak the original answer.
"""

from __future__ import annotations

import random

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


GENERATORS = {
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
