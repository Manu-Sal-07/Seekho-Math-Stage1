"""Large synthetic evaluation of the verifier (no photos, no model calls, runs offline).

It generates students' working with a KNOWN first mistake (or none), runs the verifier and
reports: exact first-break accuracy, false accusations on correct work (including different
valid methods), and misconception-label accuracy. It tests the checking logic only: it says
nothing about handwriting reading, which needs real photos.

    uv run python -m eval.synthetic [--n 60] [--seed 7]
"""

from __future__ import annotations

import argparse
import random
from collections import defaultdict
from dataclasses import dataclass

from app.services.verifier.engine import verify


@dataclass
class Case:
    family: str
    question: str
    lines: list[str]
    first_break: int | None
    misconception: str | None = None


def _s(v: int, var: str = "x") -> str:
    return f"{'+' if v >= 0 else '-'} {abs(v)}{var}"


def linear(rng: random.Random) -> list[Case]:
    x = rng.randint(2, 9)
    a, c = rng.randint(5, 9), rng.randint(2, 4)
    b = rng.randint(2, 9)
    d = a * x - b - c * x
    q = f"Solve {a}x - {b} = {c}x {'+' if d >= 0 else '-'} {abs(d)}"
    first = q.removeprefix("Solve ")
    k, rhs = a - c, d + b
    ok = [first, f"{a}x - {c}x = {d} + {b}", f"{k}x = {rhs}", f"x = {x}"]
    sign = [first, f"{a}x - {c}x = {d} - {b}", f"{k}x = {d - b}", f"x = {rng.randint(10, 20)}"]
    slip = [*ok[:3], f"x = {x + rng.choice([-2, -1, 1, 2])}"]
    return [
        Case("linear", q, ok, None),
        Case("linear", q, sign, 2, "SIGN_ON_TRANSPOSE"),
        Case("linear", q, slip, 4, "ARITH_SLIP"),
    ]


def quadratic(rng: random.Random) -> list[Case]:
    p, r = rng.sample([v for v in range(-7, 8) if v], 2)
    b, c = -(p + r), p * r
    q = f"Solve x^2 {_s(b).replace(' x', 'x')} {'+' if c >= 0 else '-'} {abs(c)} = 0"
    first = q.removeprefix("Solve ")
    fp = f"(x {'-' if p > 0 else '+'} {abs(p)})"
    fr = f"(x {'-' if r > 0 else '+'} {abs(r)})"
    ok = [
        first,
        f"{fp}{fr} = 0",
        f"x {'-' if p > 0 else '+'} {abs(p)} = 0 or x {'-' if r > 0 else '+'} {abs(r)} = 0",
        f"x = {p}, x = {r}",
    ]
    lost = [*ok[:3], f"x = {p}"]
    wrong_sign = [first, f"(x {'+' if p > 0 else '-'} {abs(p)}){fr} = 0"]
    formula = [first, f"x = {p} or x = {r}"]  # different valid route: jump to the roots
    return [
        Case("quadratic", q, ok, None),
        Case("quadratic", q, formula, None),
        Case("quadratic", q, lost, 4, "LOST_ROOT"),
        Case("quadratic", q, wrong_sign, 2, None),
    ]


def square_of_sum(rng: random.Random) -> list[Case]:
    a = rng.randint(2, 6)
    m, n = rng.randint(1, 6), rng.randint(5, 40)
    q = f"Solve (x + {a})^2 = {m}x + {n}"
    first = q.removeprefix("Solve ")
    ok = [first, f"x^2 + {2 * a}x + {a * a} = {m}x + {n}"]
    bad = [first, f"x^2 + {a * a} = {m}x + {n}"]
    return [Case("sq_of_sum", q, ok, None), Case("sq_of_sum", q, bad, 2, "SQ_OF_SUM")]


def ap(rng: random.Random) -> list[Case]:
    a0, d, n = rng.randint(2, 9), rng.randint(2, 7), rng.randint(10, 25)
    terms = ", ".join(str(a0 + i * d) for i in range(3))
    q = f"Find the {n}th term of {terms}, ..."
    given = f"a = {a0}, d = {d}, n = {n}"
    ok = [given, "a_n = a + (n - 1)d", f"a_{n} = {a0} + {n - 1}*{d}", f"a_{n} = {a0 + (n - 1) * d}"]
    bad = [given, "a_n = a + nd"]
    return [Case("ap", q, ok, None), Case("ap", q, bad, 2, "AP_NTH_N_NOT_N_MINUS_1")]


def trig(rng: random.Random) -> list[Case]:
    a, b = rng.randint(2, 5), rng.randint(2, 5)
    q = f"Evaluate {a} sin 30 deg + {b} cos 60 deg"
    first = f"{a} sin 30 + {b} cos 60"
    val = f"({a + b})/2"
    ok = [first, f"= {a}(1/2) + {b}(1/2)", f"= {val}"]
    bad = [first, f"= {a}(sqrt(3)/2) + {b}(1/2)"]
    return [Case("trig", q, ok, None), Case("trig", q, bad, 2, "TRIG_SIN_COS_SWAP")]


FAMILIES = [linear, quadratic, square_of_sum, ap, trig]


def run(n: int, seed: int) -> dict:
    rng = random.Random(seed)  # noqa: S311
    stats: dict = defaultdict(lambda: defaultdict(int))
    failures: list[str] = []
    for _ in range(n):
        for fam in FAMILIES:
            for case in fam(rng):
                r = verify(case.question, case.lines)
                got = r.first_break.line_no if r.first_break else None
                s = stats[case.family]
                if case.first_break is None:
                    s["correct_cases"] += 1
                    if got is not None:
                        s["false_accusations"] += 1
                        failures.append(f"FALSE ACCUSATION {case.question} {case.lines} -> {got}")
                else:
                    s["wrong_cases"] += 1
                    if got == case.first_break:
                        s["exact"] += 1
                        mid = r.first_break.internal.get("misconception_id")
                        if mid == case.misconception:
                            s["labelled"] += 1
                    else:
                        failures.append(
                            f"MISS {case.question} {case.lines} want {case.first_break} got {got}"
                        )
    return {"stats": stats, "failures": failures}


def main() -> None:
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("--n", type=int, default=60)
    ap_.add_argument("--seed", type=int, default=7)
    args = ap_.parse_args()
    out = run(args.n, args.seed)
    tot = defaultdict(int)
    print(f"{'family':<12}{'wrong':>7}{'exact':>8}{'label ok':>10}{'correct':>9}{'false acc':>11}")
    for fam, s in out["stats"].items():
        print(
            f"{fam:<12}{s['wrong_cases']:>7}{s['exact']:>8}{s['labelled']:>10}"
            f"{s['correct_cases']:>9}{s['false_accusations']:>11}"
        )
        for k, v in s.items():
            tot[k] += v
    print(
        f"{'TOTAL':<12}{tot['wrong_cases']:>7}{tot['exact']:>8}{tot['labelled']:>10}"
        f"{tot['correct_cases']:>9}{tot['false_accusations']:>11}"
    )
    if tot["wrong_cases"]:
        print(
            f"\nexact first-break: {100 * tot['exact'] / tot['wrong_cases']:.1f}%   "
            f"misconception label: {100 * tot['labelled'] / tot['wrong_cases']:.1f}%   "
            f"false accusations: {tot['false_accusations']}/{tot['correct_cases']}"
        )
    for f in out["failures"][:15]:
        print(f)
    print(f"({len(out['failures'])} failures total)")


if __name__ == "__main__":
    main()
