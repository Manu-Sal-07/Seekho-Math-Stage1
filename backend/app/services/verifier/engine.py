"""The verifier: walks a student's lines and finds the FIRST one that does not follow.

Principles
- It follows the student's own path. Line n is checked against the last line that was itself
  fine, so a wrong line is reported once, and later lines that are consistent with it are not.
- Equations are compared by solution set (a valid step neither loses nor adds a root).
  Linear systems are checked by linear span of the earlier equations.
- Never accuse when unsure. A line we cannot parse or compute is "unverifiable", and a
  mismatch right after such a gap is also "unverifiable" (the gap line may hold the real slip).
- Misconception ids stay in `internal`; the student-facing summary names the line, not the fix.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import sympy as sp

from app.services.verifier import algebra
from app.services.verifier.models import FirstBreak, LineVerdict, Overall, VerifyResult
from app.services.verifier.parse import EqP, Parsed, ParseError, parse_line, parse_question

_SUBSCRIPT_NUM = re.compile(r"^([A-Za-z])_(\d+)$")


@dataclass
class _Ctx:
    ref: Parsed | None = None
    ref_no: int = 0
    pool: list[sp.Expr] = field(default_factory=list)
    known: dict[sp.Symbol, sp.Expr] = field(default_factory=dict)
    gap: bool = False
    question: Parsed | None = None
    qf_line: int = 0  # line number of a confirmed 'x = (-b ± sqrt(b^2-4ac))/(2a)'


def _add_to_pool(ctx: _Ctx, p: Parsed) -> None:
    if p.kind in ("eq", "and"):
        for q in p.eqs:
            if q.d.free_symbols:
                ctx.pool.append(q.d)
            if q.lhs.is_Symbol and q.rhs.is_number:
                ctx.known[q.lhs] = q.rhs


@dataclass
class _Outcome:
    status: str  # ok | break | unverifiable | start
    note: str = ""
    kind: str = ""
    summary: str = ""
    internal: dict = field(default_factory=dict)
    keep_ref: bool = False  # fine, but the next line is still compared with the line before it


def _is_zero(expr: sp.Expr) -> bool | None:
    try:
        return sp.simplify(expr).equals(0)
    except (TypeError, ValueError):
        return None


def _formula_check(cur: Parsed, ctx: _Ctx, n: int) -> _Outcome | None:
    """Lines that state a standard formula (a_n = ...) are checked against the formula book."""
    if cur.kind != "eq" or not cur.eqs[0].lhs.is_Symbol:
        return None
    q = cur.eqs[0]
    for f in algebra.formulas():
        if q.lhs.name != f["lhs"]:
            continue
        allowed = {sp.Symbol(s, real=True) for s in f["symbols"]}
        if not q.rhs.free_symbols or not q.rhs.free_symbols <= allowed:
            return None
        correct = parse_line(f"{f['lhs']} = {f['correct']}").eqs[0].rhs
        if _is_zero(q.rhs - correct):
            return _Outcome("ok")
        internal = {}
        for w in f["wrong"]:
            wrong = parse_line(f"{f['lhs']} = {w['expr']}").eqs[0].rhs
            if _is_zero(q.rhs - wrong):
                internal = {"misconception_id": w["misconception_id"], "formula": f["id"]}
        return _Outcome(
            "break",
            kind="formula_wrong",
            summary=f"The formula written in line {n} is not quite right.",
            internal=internal or {"formula": f["id"]},
        )
    return None


def _substitution_check(cur: Parsed, ctx: _Ctx, n: int) -> _Outcome | None:
    """a_20 = ... right after the formula a_n = ...: put the known values into the formula."""
    ref = ctx.ref
    if cur.kind != "eq" or ref is None or ref.kind != "eq":
        return None
    q, r = cur.eqs[0], ref.eqs[0]
    m = _SUBSCRIPT_NUM.match(q.lhs.name) if q.lhs.is_Symbol else None
    if not m or not r.lhs.is_Symbol or r.lhs.name != f"{m.group(1)}_n":
        return None
    n_sym = sp.Symbol("n", real=True)
    expected = r.rhs.subs({**ctx.known, n_sym: sp.Integer(int(m.group(2)))})
    if expected.free_symbols:
        return _Outcome("unverifiable", note="some values in the formula are not known yet")
    verdict = _is_zero(q.rhs - expected)
    if verdict is None:
        return _Outcome("unverifiable", note="could not compare the numbers")
    if verdict:
        return _Outcome("ok")
    return _Outcome(
        "break",
        kind="substitution_wrong",
        summary=f"Putting the numbers into the formula in line {n} does not give what is written.",
    )


_A, _B, _C = (sp.Symbol(s, real=True) for s in "abc")


def _quadratic_of(q: Parsed | None):
    """(x, a, b, c) for a question like 2x^2 - 7x + 3 = 0, else None."""
    if q is None or q.kind != "eq":
        return None
    xs = [s for s in q.symbols() if s.name not in "abc"]
    if len(xs) != 1:
        return None
    try:
        coeffs = sp.Poly(q.eqs[0].d, xs[0]).all_coeffs()
    except sp.PolynomialError:
        return None
    if len(coeffs) != 3:
        return None
    return xs[0], *coeffs


def _neg_b_slip(cur: Parsed, ctx: _Ctx) -> dict | None:
    """The roots written are those of ax^2 - bx + c: the student used b where the formula needs -b."""
    quad = _quadratic_of(ctx.question)
    if quad is None or cur.kind not in ("eq", "or") or not ctx.qf_line:
        return None
    x, a, b, c = quad
    if b == 0 or {q.lhs for q in cur.eqs} != {x}:
        return None
    flipped = parse_line(f"{a}*{x.name}^2 + {-b}*{x.name} + {c} = 0")
    sol_flipped, sol_cur = algebra.solution_set(flipped), algebra.solution_set(cur)
    if sol_flipped and sol_cur and algebra.compare_sets(sol_flipped, sol_cur) == "equal":
        return {"misconception_id": "QF_NEG_B_SIGN", "ref_line": ctx.qf_line}
    return None


def _quadratic_setup(cur: Parsed, ctx: _Ctx, n: int) -> _Outcome | None:
    """Quadratic-formula working: 'a = 2, b = -7, c = 3' and 'x = (-b ± sqrt(b^2-4ac))/(2a)'.

    Both only ever confirm (never accuse): a mismatch stays 'unverifiable'. They do not become the
    reference line, so the next line is still compared with the question."""
    q = ctx.question
    if q is None or q.kind != "eq" or ctx.ref is not q:
        return None
    xs = [s for s in q.symbols() if s.name not in "abc"]
    if len(xs) != 1:
        return None
    try:
        coeffs = sp.Poly(q.eqs[0].d, xs[0]).all_coeffs()
    except sp.PolynomialError:
        return None
    if len(coeffs) != 3:
        return None
    if cur.kind == "and" and all(e.lhs in (_A, _B, _C) and e.rhs.is_number for e in cur.eqs):
        given = {e.lhs: e.rhs for e in cur.eqs}
        if len(given) == 3 and [given[_A], given[_B], given[_C]] == list(coeffs):
            return _Outcome("ok", keep_ref=True)
        return None
    if cur.kind == "or" and len(cur.eqs) == 2 and cur.eqs[0].lhs == cur.eqs[1].lhs:
        if cur.eqs[0].lhs != xs[0] or not cur.eqs[0].rhs.free_symbols <= {_A, _B, _C}:
            return None
        root = sp.sqrt(_B**2 - 4 * _A * _C)
        want = [(-_B + root) / (2 * _A), (-_B - root) / (2 * _A)]
        got = [e.rhs for e in cur.eqs]
        direct = _is_zero(got[0] - want[0]) and _is_zero(got[1] - want[1])
        swapped = _is_zero(got[0] - want[1]) and _is_zero(got[1] - want[0])
        if direct or swapped:
            ctx.qf_line = n
            return _Outcome("ok", keep_ref=True)
    return None


def _check_equations(cur: Parsed, ctx: _Ctx, n: int) -> _Outcome:
    ref = ctx.ref
    assert ref is not None
    prev_no = ctx.ref_no
    syms_cur = algebra.symbols_of(cur)
    syms_ref = algebra.symbols_of(ref) if ref.kind in ("eq", "or") else None

    # (a) both lines are about one unknown: compare solution sets.
    if len(syms_cur) == 1 and syms_ref is not None and len(syms_ref) == 1 and syms_cur == syms_ref:
        sol_prev, sol_cur = algebra.solution_set(ref), algebra.solution_set(cur)
        if sol_prev is None or sol_cur is None:
            return _Outcome("unverifiable", note="could not solve this line")
        rel = algebra.compare_sets(sol_prev, sol_cur)
        if not sol_prev and not sol_cur and ref.kind == "eq" and cur.kind == "eq":
            # Both have no real solution, so "same solution set" proves nothing. Require
            # the equations themselves to match (a rearrangement or scaling).
            same = algebra.proportional(ref.eqs[0].d, cur.eqs[0].d)
            rel = "equal" if same else "different"
        if rel == "equal":
            return _Outcome("ok")
        kind, internal = "not_equivalent", _neg_b_slip(cur, ctx) or {}
        if rel == "lost":
            kind, internal = "lost_root", {"misconception_id": "LOST_ROOT"}
        elif ref.kind == "eq" and cur.kind == "eq":
            internal = _match_mutation(ref, cur)
        return _break(kind, n, prev_no, internal)

    # (b) otherwise use the earlier equations (linear systems, substitution).
    pool_syms = set().union(*(d.free_symbols for d in ctx.pool)) if ctx.pool else set()
    if cur.kind == "eq" and not syms_cur <= pool_syms:
        # A new unknown is being introduced (n = 20, d = 5): a definition, not a step from the
        # earlier lines, so there is nothing to compare it with. Remember a plain number for later.
        q = cur.eqs[0]
        if q.lhs.is_Symbol and q.rhs.is_number:
            ctx.known[q.lhs] = q.rhs
        return _Outcome("unverifiable", note="introduces a new value, nothing to compare it with")
    if cur.kind == "eq":
        verdict = algebra.in_linear_span(cur.eqs[0].d, ctx.pool)
        if verdict is True:
            return _Outcome("ok")
        if verdict is False:
            return _break("not_entailed", n, prev_no, {})
    return _Outcome("unverifiable", note="this kind of step is not checked yet")


def _match_mutation(ref: Parsed, cur: Parsed) -> dict:
    for mid, cand_d in algebra.equation_mutations(ref.eqs[0]):
        if algebra.proportional(cur.eqs[0].d, cand_d):
            return {"misconception_id": mid}
    if algebra.single_number_slip(ref.eqs[0].d, cur.eqs[0].d):
        return {"misconception_id": "ARITH_SLIP"}
    return {}


def _check_values(cur: Parsed, ctx: _Ctx, n: int) -> _Outcome:
    ref = ctx.ref
    assert ref is not None and ref.kind == "expr"
    verdict = _is_zero(cur.exprs[0] - ref.exprs[0])
    if verdict is None:
        return _Outcome("unverifiable", note="could not compare the two values")
    if verdict:
        return _Outcome("ok")
    internal: dict = {}
    for mid, value in algebra.value_mutations(ref.text):
        if _is_zero(cur.exprs[0] - value):
            internal = {"misconception_id": mid}
            break
    else:
        if ref.exprs[0].is_number and cur.exprs[0].is_number:
            internal = {"misconception_id": "ARITH_SLIP"}  # a wrong number, no known pattern
    return _break("not_equivalent", n, ctx.ref_no, internal)


def _break(kind: str, n: int, prev_no: int, internal: dict) -> _Outcome:
    if kind == "lost_root":
        text = f"Line {n} has lost a solution that line {prev_no} still had."
    elif kind == "copy_mismatch":
        text = "The first line is not the same as the question."
    elif kind == "not_entailed":
        text = f"Line {n} does not follow from the equations before it."
    else:
        text = f"Line {n} does not follow from line {prev_no}."
    return _Outcome("break", kind=kind, summary=text, internal=internal)


def _attach_continuation(cur: Parsed, prev: Parsed | None) -> Parsed:
    """'= (-7 ± 5)/4' under 'x = ...' means x = (-7 + 5)/4 or x = (-7 - 5)/4."""
    if cur.kind != "expr" or not cur.continuation or prev is None or prev.kind not in ("eq", "or"):
        return cur
    lhs = {q.lhs for q in prev.eqs}
    if len(lhs) != 1 or not next(iter(lhs)).is_Symbol:
        return cur
    var = next(iter(lhs))
    eqs = [EqP(var, e, [], []) for e in cur.exprs]
    return Parsed("eq" if len(eqs) == 1 else "or", eqs=eqs, text=cur.text)


def _check_line(cur: Parsed, ctx: _Ctx, n: int) -> _Outcome:
    for check in (_formula_check, _substitution_check, _quadratic_setup):
        out = check(cur, ctx, n)
        if out is not None:
            return out
    ref = ctx.ref
    if ref is None:
        return _Outcome("start", note="starting point (no question to compare with)")
    if cur.kind in ("eq", "or") and ref.kind in ("eq", "or", "and"):
        return _check_equations(cur, ctx, n)
    if cur.kind == "expr" and ref.kind == "expr":
        return _check_values(cur, ctx, n)
    if cur.kind == "and":
        return _Outcome("unverifiable", note="a list of given values is not checked")
    return _Outcome("unverifiable", note="this kind of step is not checked yet")


def verify(question: str | None, lines: list[str]) -> VerifyResult:
    qp = parse_question(question) if question else None
    ctx = _Ctx(ref=qp, ref_no=0, question=qp)
    if qp is not None:
        _add_to_pool(ctx, qp)

    verdicts: list[LineVerdict] = []
    first_break: FirstBreak | None = None
    notes: list[str] = []
    prev: Parsed | None = None

    for n, raw in enumerate(lines, start=1):
        try:
            cur = parse_line(raw)
        except ParseError as exc:
            verdicts.append(LineVerdict(line_no=n, status="unverifiable", note=str(exc)))
            ctx.gap = True
            continue
        cur = _attach_continuation(cur, prev)
        prev = cur
        if cur.kind == "expr" and len(cur.exprs) > 1:
            verdicts.append(LineVerdict(line_no=n, status="unverifiable", note="two values in one line"))
            continue
        out = _check_line(cur, ctx, n)
        if out.status == "break" and ctx.gap:
            out = _Outcome("unverifiable", note="an earlier line could not be read, so not judged")
        if out.status == "break" and n == 1 and qp is not None:
            out = _break("copy_mismatch", n, 0, out.internal)
        if out.status == "break":
            first_break = FirstBreak(
                line_no=n,
                kind=out.kind,
                summary=out.summary,
                internal={"ref_line": ctx.ref_no, **out.internal},
            )
            verdicts.append(LineVerdict(line_no=n, status="break"))
            break
        verdicts.append(LineVerdict(line_no=n, status=out.status, note=out.note))
        if out.status in ("ok", "start") and not out.keep_ref:
            ctx.ref, ctx.ref_no, ctx.gap = cur, n, False
            _add_to_pool(ctx, cur)

    return VerifyResult(
        overall=_overall(verdicts, first_break),
        question_understood=qp is not None,
        first_break=first_break,
        lines=verdicts,
        notes=notes,
    )


def _overall(verdicts: list[LineVerdict], brk: FirstBreak | None) -> Overall:
    if brk is not None:
        return "break_found"
    checked = sum(v.status == "ok" for v in verdicts)
    unchecked = sum(v.status == "unverifiable" for v in verdicts)
    if checked == 0:
        return "cannot_check"
    return "partly_checked" if unchecked else "all_steps_check_out"


def verify_job(payload: dict) -> dict:
    """Entry point for the sandbox worker: plain dict in, plain dict out.

    With `want_private` it also returns teacher-side material for the tutor (the corrected
    step and strings a tutor message must not contain). It is computed here, in the sandbox,
    because it needs SymPy solves.
    """
    question, lines = payload.get("question"), payload["lines"]
    result = verify(question, lines)
    out = result.model_dump()
    if payload.get("want_private") and result.first_break is not None:
        from app.services.tutor.correction import correct_step, secret_strings

        internal = result.first_break.internal
        ref_line = internal.get("ref_line", 0)
        qp = parse_question(question) if question else None
        ref = parse_line(lines[ref_line - 1]) if ref_line else qp
        formula = next((f for f in algebra.formulas() if f["id"] == internal.get("formula")), None)
        step = correct_step(ref, internal, formula, qp)
        out["private"] = {"correct_step": step, "secrets": secret_strings(qp, step)}
    return out
