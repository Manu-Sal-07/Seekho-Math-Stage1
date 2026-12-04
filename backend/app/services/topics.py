"""Which Class 10 topic a question belongs to, and how a student is doing in each.

The topic is guessed from the question's words by plain rules (no model), so it is repeatable and
free. A topic gets a verdict only after MIN_TRIES pages, so one bad day never labels a student.
"""

from __future__ import annotations

import re

from app.services.tutor.policy import TutorState

MIN_TRIES = 3

TOPICS: list[tuple[str, str]] = [
    ("Quadratic equations", r"x\s*(\^2|²)|\bquadratic\b|\bdiscriminant\b|\broots?\b|\bfactoris|\bfactoriz"),
    ("Arithmetic progressions", r"\bA\.?P\.?\b|\barithmetic\b|\bcommon difference\b|\bnth term\b|\bterms?\b.*\bsum\b|\bS_?n\b|\ba_?n\b"),
    ("Trigonometry", r"\bsin\b|\bcos\b|\btan\b|\bsec\b|\bcosec\b|\bcot\b|\bangle of (elevation|depression)\b"),
    ("Coordinate geometry", r"\bdistance between\b|\bmid-?point\b|\bsection formula\b|\bcoordinates?\b|\bcentroid\b"),
    ("Circles and triangles", r"\btangent\b|\bchord\b|\bcircle\b|\bsimilar\b|\btriangle\b|\bradius\b"),
    ("Mensuration", r"\bvolume\b|\bsurface area\b|\bcylinder\b|\bcone\b|\bsphere\b|\bfrustum\b"),
    ("Statistics and probability", r"\bmean\b|\bmedian\b|\bmode\b|\bprobability\b|\bfrequency\b"),
    ("Real numbers", r"\bHCF\b|\bLCM\b|\birrational\b|\brational\b|\bprime\b"),
    ("Polynomials", r"\bpolynomial\b|\bzeroes\b|\bzeros\b"),
    ("Linear equations", r"[xy]\s*[+-]\s*[xy]|\bpair of linear\b|\bsimultaneous\b|\b\d*x\s*[-+]\s*\d+\s*="),
]
LINEAR = "Linear equations"
OTHER = "Other"


def topic_of(question: str | None) -> str:
    q = question or ""
    for name, pattern in TOPICS:
        if re.search(pattern, q, re.I):
            return name
    return LINEAR if re.search(r"\d\s*x|x\s*[-+=]", q, re.I) else OTHER


def _clean(st: TutorState) -> bool:
    """A page that needed no help: nothing wrong, or the student fixed it with at most a nudge."""
    return not st.break_line or (st.status == "resolved" and st.level <= 2)


def verdict(tries: int, clean: int) -> tuple[str, str]:
    if tries < MIN_TRIES:
        return "new", f"Try {MIN_TRIES - tries} more to see how you are doing"
    share = clean / tries
    if share >= 0.7:
        return "strong", "You are good at this"
    if share >= 0.4:
        return "building", "Getting there. A little more practice will do it"
    return "practise", "Needs more practice. Start here"


def summarise(rows: list[tuple[str | None, TutorState]]) -> list[dict]:
    stats: dict[str, dict] = {}
    for question, st in rows:
        t = topic_of(question)
        if t == OTHER or st.kind == "unchecked":
            continue  # a page nobody could check says nothing about the student
        s = stats.setdefault(t, {"topic": t, "tries": 0, "clean": 0, "slips": 0})
        s["tries"] += 1
        s["clean"] += _clean(st)
        s["slips"] += bool(st.break_line)
    out = []
    for s in stats.values():
        s["status"], s["advice"] = verdict(s["tries"], s["clean"])
        out.append(s)
    order = {"practise": 0, "building": 1, "new": 2, "strong": 3}
    return sorted(out, key=lambda s: (order[s["status"]], -s["tries"]))
