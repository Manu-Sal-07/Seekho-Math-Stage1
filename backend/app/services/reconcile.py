"""Compare two independent reads of the same page.

Why: vision models tend to silently "correct" a student's mistake while
transcribing it (documented in the literature). A second, independent read lets us
spot lines where the readers disagree, and those lines go to the student for
confirmation. This is a text-level comparison; checking whether a disagreement is
mathematically significant (SymPy equivalence) is added with the verifier in P2.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from app.services.reader_schema import ReadLine, ReadResult, ReconciledLine

_REPLACEMENTS = {
    "−": "-", "–": "-", "×": "*", "·": "*", "÷": "/", "²": "^2", "³": "^3", "√": "sqrt",
    "\\cdot": "*", "\\times": "*", "\\left": "", "\\right": "", "\\,": "", "\\ ": "",
}  # fmt: skip


def normalize_expr(s: str) -> str:
    s = s.lower()
    for old, new in _REPLACEMENTS.items():
        s = s.replace(old, new)
    s = re.sub(r"\s+", "", s)
    s = s.replace("**", "^")
    # Multiplication may be written 2x, 2*x or n.d; for comparing transcriptions they are the same.
    s = re.sub(r"(?<!\d)\.|\.(?!\d)", "", s)
    s = s.replace("*", "")
    return s


def _digits(s: str) -> list[str]:
    return re.findall(r"\d+(?:\.\d+)?", s)


def lines_agree(a: str, b: str, min_similarity: float) -> bool:
    """Same line? Equal after normalisation, or only formatting differs.

    "Only formatting differs" requires IDENTICAL numbers: a changed digit is a
    real disagreement even when the strings look 95% alike.
    """
    na, nb = normalize_expr(a), normalize_expr(b)
    if na == nb:
        return True
    if _digits(na) != _digits(nb):
        return False
    return SequenceMatcher(None, na, nb).ratio() >= min_similarity


def _align(primary: list[ReadLine], secondary: list[ReadLine]) -> dict[int, ReadLine | None]:
    """Map index in `primary` -> matching line in `secondary`."""
    if len(primary) == len(secondary):
        return dict(enumerate(secondary))
    # Different line counts: greedy best-similarity match, each secondary line used once.
    used: set[int] = set()
    mapping: dict[int, ReadLine | None] = {}
    for i, p in enumerate(primary):
        best, best_score = None, 0.0
        for j, s in enumerate(secondary):
            if j in used:
                continue
            score = SequenceMatcher(
                None, normalize_expr(p.plain_expr), normalize_expr(s.plain_expr)
            ).ratio()
            if score > best_score:
                best, best_score = j, score
        if best is not None and best_score >= 0.5:
            used.add(best)
            mapping[i] = secondary[best]
        else:
            mapping[i] = None
    return mapping


def reconcile(
    primary: ReadResult,
    secondary: ReadResult | None,
    *,
    agree_similarity: float = 0.92,
    min_confidence: float = 0.70,
) -> tuple[list[ReconciledLine], list[str]]:
    warnings: list[str] = []
    if secondary is None:
        out = [
            ReconciledLine(
                line_no=p.line_no, latex=p.latex, plain_expr=p.plain_expr, bbox=p.bbox,
                confidence=p.confidence, is_crossed_out=p.is_crossed_out, script=p.script,
                status="single_reader",
                needs_confirmation=p.confidence < min_confidence,
            )
            for p in primary.lines
        ]  # fmt: skip
        return out, ["Only one reader was available, so disagreements could not be checked."]

    if len(primary.lines) != len(secondary.lines):
        warnings.append(
            f"The two readers found different numbers of lines "
            f"({len(primary.lines)} vs {len(secondary.lines)}); please check the transcript."
        )
    mapping = _align(primary.lines, secondary.lines)

    out: list[ReconciledLine] = []
    for i, p in enumerate(primary.lines):
        other = mapping.get(i)
        if other is None:
            status, alt_latex, alt_plain = "single_reader", None, None
        elif lines_agree(p.plain_expr, other.plain_expr, agree_similarity):
            status, alt_latex, alt_plain = "agreed", None, None
        else:
            status, alt_latex, alt_plain = "disputed", other.latex, other.plain_expr
        out.append(
            ReconciledLine(
                line_no=p.line_no, latex=p.latex, plain_expr=p.plain_expr, bbox=p.bbox,
                confidence=p.confidence, is_crossed_out=p.is_crossed_out, script=p.script,
                status=status,
                needs_confirmation=status != "agreed" or p.confidence < min_confidence,
                alt_latex=alt_latex, alt_plain_expr=alt_plain,
            )
        )  # fmt: skip
    if any(line.status == "disputed" for line in out):
        warnings.append(
            "The readers disagree on some lines; please confirm those against your page."
        )
    return out, warnings
