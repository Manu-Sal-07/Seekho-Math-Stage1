"""What the corrected step looks like. Used only at level 5 and by the leak guard."""

from __future__ import annotations

import sympy as sp

from app.services.verifier.parse import EqP, Parsed, ParseError, parse_line


def pretty(e: sp.Expr) -> str:
    return str(e).replace("**", "^").replace("*", "")


def _eq_text(lhs: sp.Expr, rhs: sp.Expr) -> str:
    return f"{pretty(lhs)} = {pretty(rhs)}"


def _collected(q: EqP) -> str:
    d = sp.expand(q.d)
    syms = sorted(d.free_symbols, key=str)
    if len(syms) == 1:
        poly = sp.Poly(d, syms[0])
        if poly.degree() == 1:  # a x + c = 0  ->  a x = -c
            a, c = poly.all_coeffs()
            return _eq_text(a * syms[0], -c)
    return _eq_text(d, sp.Integer(0))


def _neg_b_step(question: Parsed) -> str | None:
    """x = (-b ± sqrt(b^2 - 4ac))/(2a) with the numbers put in, e.g. x = (7 ± sqrt(49 - 24))/4."""
    from app.services.verifier.engine import _quadratic_of

    quad = _quadratic_of(question)
    if quad is None:
        return None
    x, a, b, c = quad
    return f"{x.name} = ({-b} ± sqrt({b * b} - {4 * a * c}))/{2 * a}"


def correct_step(
    ref: Parsed | None, internal: dict, formula: dict | None = None, question: Parsed | None = None
) -> str | None:
    """The right version of the line the student broke, written as one line. None if unknown."""
    if formula:
        return f"{formula['lhs']} = {formula['correct'].replace('*', '')}"
    if internal.get("misconception_id") == "QF_NEG_B_SIGN" and question is not None:
        return _neg_b_step(question)
    if ref is None:
        return None
    if ref.kind == "expr":
        try:
            return "= " + pretty(sp.simplify(ref.exprs[0]))
        except (TypeError, ValueError):
            return None
    if ref.kind == "eq":
        q = ref.eqs[0]
        if internal.get("misconception_id") in ("SQ_OF_SUM", "SQ_OF_DIFF"):
            return _eq_text(sp.expand(q.lhs), sp.expand(q.rhs))
        return _collected(q)
    return None


def secret_strings(question: Parsed | None, step: str | None) -> list[str]:
    """Normalised strings a tutor message must not contain before level 5."""
    from app.services.reconcile import normalize_expr
    from app.services.verifier import algebra

    out: list[str] = []
    if step:
        out.append(normalize_expr(step.lstrip("= ")))
    if question is not None and question.kind in ("eq", "or"):
        sols = algebra.solution_set(question)
        syms = sorted(algebra.symbols_of(question), key=str)
        if sols and len(syms) == 1:
            for s in sols:
                out.append(normalize_expr(f"{syms[0]} = {pretty(s)}"))
    return [s for s in out if len(s) >= 3]


def safe_parse(text: str) -> Parsed | None:
    try:
        return parse_line(text)
    except ParseError:
        return None
