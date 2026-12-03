"""Algebra helpers: solution sets, proportionality, linear span, misconception mutations."""

from __future__ import annotations

import itertools
import json
import re
from functools import lru_cache
from pathlib import Path

import sympy as sp

from app.services.verifier.parse import EqP, Parsed, ParseError, parse_line

KNOWLEDGE = Path(__file__).resolve().parents[2] / "knowledge"
MAX_TERMS_FOR_SIGN_MUTATION = 8


@lru_cache
def misconceptions() -> dict[str, dict]:
    data = json.loads((KNOWLEDGE / "misconceptions.json").read_text(encoding="utf-8"))
    return {m["id"]: m for m in data}


@lru_cache
def formulas() -> list[dict]:
    return json.loads((KNOWLEDGE / "formulas.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ solution sets


def symbols_of(p: Parsed) -> set[sp.Symbol]:
    out: set[sp.Symbol] = set()
    for q in p.eqs:
        out |= q.d.free_symbols
    return out


def solution_set(p: Parsed) -> list[sp.Expr] | None:
    """Real solutions of a one-unknown equation (or an 'or' list). None if not computable."""
    syms = symbols_of(p)
    if len(syms) != 1 or p.kind not in ("eq", "or") or not p.eqs:
        return None
    (x,) = syms
    found: list[sp.Expr] = []
    for q in p.eqs:
        try:
            sols = sp.solve(q.d, x)
        except (NotImplementedError, ValueError, TypeError):
            return None
        for s in sols:
            if not isinstance(s, sp.Expr) or s.is_real is False or s.has(sp.I):
                continue
            if not any(_same(s, f) for f in found):
                found.append(s)
    return found


def _same(a: sp.Expr, b: sp.Expr) -> bool:
    return bool(sp.simplify(a - b) == 0)


def compare_sets(prev: list[sp.Expr], cur: list[sp.Expr]) -> str:
    """'equal' | 'lost' (cur is a strict subset) | 'different'."""
    cur_in_prev = all(any(_same(c, p) for p in prev) for c in cur)
    prev_in_cur = all(any(_same(p, c) for c in cur) for p in prev)
    if cur_in_prev and prev_in_cur:
        return "equal"
    if cur_in_prev and cur:
        return "lost"
    return "different"


# ------------------------------------------------------------------ proportionality / span


def proportional(a: sp.Expr, b: sp.Expr) -> bool:
    """True when a = k*b for some non-zero constant k (so the two equations a=0, b=0 agree)."""
    a, b = sp.expand(a), sp.expand(b)
    if a == 0 or b == 0:
        return False
    syms = sorted(a.free_symbols | b.free_symbols, key=str)
    try:
        pa, pb = sp.Poly(a, *syms), sp.Poly(b, *syms)
    except sp.PolynomialError:
        return bool(sp.simplify(a / b).is_number)
    mon = next((m for m in pb.monoms() if pb.coeff_monomial(m) != 0), None)
    if mon is None or pa.coeff_monomial(mon) == 0:
        return False
    k = sp.nsimplify(pa.coeff_monomial(mon) / pb.coeff_monomial(mon))
    return sp.expand(a - k * b) == 0


def in_linear_span(cur: sp.Expr, pool: list[sp.Expr]) -> bool | None:
    """Is `cur` a linear combination of the pool equations (all must be linear)? None if unsure."""
    if not pool:
        return None
    syms = sorted(set().union(*(e.free_symbols for e in [cur, *pool])), key=str)
    if not syms:
        return None
    rows = []
    for e in [*pool, cur]:
        try:
            poly = sp.Poly(sp.expand(e), *syms)
        except sp.PolynomialError:
            return None
        if poly.total_degree() > 1:
            return None
        rows.append([poly.coeff_monomial(s) for s in syms] + [poly.coeff_monomial(1)])
    m_pool = sp.Matrix(rows[:-1])
    return m_pool.rank() == sp.Matrix(rows).rank()


# ------------------------------------------------------------------ mutations


def _sq_of_sum(e: sp.Expr) -> tuple[sp.Expr, bool, bool]:
    changed = {"neg": False, "any": False}

    def cond(x):
        return x.is_Pow and x.exp == 2 and x.base.is_Add

    def swap(x):
        changed["any"] = True
        if any(t.could_extract_minus_sign() for t in x.base.args):
            changed["neg"] = True
        return sum((t**2 for t in x.base.args), sp.Integer(0))

    out = e.replace(cond, swap)
    return out, changed["any"], changed["neg"]


def _sqrt_of_sum(e: sp.Expr) -> tuple[sp.Expr, bool]:
    hit = {"any": False}

    def cond(x):
        return x.is_Pow and x.exp == sp.Rational(1, 2) and x.base.is_Add

    def swap(x):
        hit["any"] = True
        return sum((sp.sqrt(t) for t in x.base.args), sp.Integer(0))

    return e.replace(cond, swap), hit["any"]


def equation_mutations(prev: EqP) -> list[tuple[str, sp.Expr]]:
    """Wrong-but-common rewrites of an equation, each as (misconception id, d = lhs - rhs)."""
    out: list[tuple[str, sp.Expr]] = []
    nl, a1, neg1 = _sq_of_sum(prev.lhs)
    nr, a2, neg2 = _sq_of_sum(prev.rhs)
    if a1 or a2:
        out.append(("SQ_OF_DIFF" if (neg1 or neg2) else "SQ_OF_SUM", nl - nr))
    sl, b1 = _sqrt_of_sum(prev.lhs)
    sr, b2 = _sqrt_of_sum(prev.rhs)
    if b1 or b2:
        out.append(("SQRT_OF_SUM", sl - sr))
    lt, rt = prev.lterms, prev.rterms
    if 0 < len(lt) + len(rt) <= MAX_TERMS_FOR_SIGN_MUTATION:
        # Moving a term across '=' without flipping its sign changes d by -2*t (from the left)
        # or +2*t (from the right). Try every non-empty subset of the terms.
        signed = [(-2 * t) for t in lt] + [(2 * t) for t in rt]
        for r in range(1, len(signed) + 1):
            for combo in itertools.combinations(signed, r):
                out.append(("SIGN_ON_TRANSPOSE", prev.d + sum(combo, sp.Integer(0))))
    return out


def single_number_slip(ref_d: sp.Expr, cur_d: sp.Expr) -> bool:
    """Same equation shape, but exactly one coefficient differs (after scaling to monic).

    Covers x = 8 where 2x = 18 gives x = 9, or a quadratic with one wrong middle term.
    """
    ref_d, cur_d = sp.expand(ref_d), sp.expand(cur_d)
    syms = sorted(ref_d.free_symbols | cur_d.free_symbols, key=str)
    if not syms or ref_d == 0 or cur_d == 0:
        return False
    try:
        pr, pc = sp.Poly(ref_d, *syms), sp.Poly(cur_d, *syms)
    except sp.PolynomialError:
        return False
    if pr.total_degree() != pc.total_degree():
        return False
    pr, pc = pr.monic(), pc.monic()
    diff = (pr - pc).as_expr()
    if diff == 0:
        return False
    return len(sp.Poly(diff, *syms).terms()) == 1


_FRACTION_SUM = re.compile(r"(\d+)\s*/\s*(\d+)\s*\+\s*(\d+)\s*/\s*(\d+)")
_TRIG_CALL = re.compile(r"\b(sin|cos|tan)\s*(\d+)", re.IGNORECASE)
_COFUNCTION = {"sin": "cos", "cos": "sin", "tan": "cot"}


def value_mutations(prev_text: str) -> list[tuple[str, sp.Expr]]:
    """Numeric expressions where one standard trig value was swapped for its co-function's."""
    out: list[tuple[str, sp.Expr]] = []
    for m in _FRACTION_SUM.finditer(prev_text):
        a, b, c, d = m.groups()
        text = prev_text[: m.start()] + f"({a}+{c})/({b}+{d})" + prev_text[m.end() :]
        try:
            p = parse_line(text)
        except ParseError:
            continue
        if p.kind == "expr":
            out.append(("FRACTION_ADD", p.exprs[0]))
    for m in _TRIG_CALL.finditer(prev_text):
        swapped = f"{_COFUNCTION[m.group(1).lower()]} {m.group(2)}"
        text = prev_text[: m.start()] + swapped + prev_text[m.end() :]
        try:
            p = parse_line(text)
        except ParseError:
            continue
        if p.kind == "expr":
            out.append(("TRIG_SIN_COS_SWAP", p.exprs[0]))
    return out
