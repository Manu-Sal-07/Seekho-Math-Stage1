"""Score the verifier against the labelled golden set (no model calls, runs offline).

uv run python -m eval.verify_golden
"""

import json
from pathlib import Path

from app.services.verifier.engine import verify

LABELS = Path(__file__).parent / "golden" / "labels.json"


def main() -> None:
    labels = json.loads(LABELS.read_text(encoding="utf-8"))
    hit = false_accuse = missed = 0
    for lb in labels:
        r = verify(lb["question"], lb["lines"])
        got = r.first_break.line_no if r.first_break else None
        want = lb["first_break_line"]
        verdict = "OK " if got == want else "BAD"
        if got == want:
            hit += 1
        elif want is None:
            false_accuse += 1
        elif got is None:
            missed += 1
        print(f"{verdict} {lb['image']:<34} expected={want} got={got} {r.overall}")
    n = len(labels)
    print(f"\nexact first-break: {hit}/{n}  false accusations: {false_accuse}  missed: {missed}")


if __name__ == "__main__":
    main()
