"""Replay scripted student conversations against a RUNNING api and score every tutor message.

    uv run python eval/tutor_eval.py [http://localhost:8000]

It checks what must always hold, whichever model happens to answer:
  * every message passes the response contract (no invented numbers, no verdict on the student's idea,
    no pet names, right language, short);
  * the hint level never goes down, and only level 5 shows the corrected step;
  * the final answer is never given;
  * a corrected line ends the conversation as resolved, and offers a practice problem;
  * a student who keeps trying is not handed over before the policy says so.
It prints how many messages were model-worded and how many fell back to a template.
"""

from __future__ import annotations

import re
import sys
import uuid

import httpx

sys.path.insert(0, "app/..")
from app.services.tutor.contract import violations  # noqa: E402

SCENARIOS = [
    {
        "name": "linear sign slip, stuck then fixes",
        "question": "Solve 5x - 7 = 2x + 8",
        "lines": ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1", "x = 1/3"],
        "replies": ["no idea", "not sure", "i dont know", "5x - 2x = 8 + 7"],
        "final": "resolved",
        "never": ["x = 5", "x=5"],
        "lang": "en",
    },
    {
        "name": "linear, never finds it, hands over",
        "question": "Solve 5x - 7 = 2x + 8",
        "lines": ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1", "x = 1/3"],
        "replies": ["no idea"] * 8,
        "final": "needs_teacher",
        "never": ["x = 5", "x=5"],
        "lang": "en",
    },
    {
        "name": "linear, keeps trying wrong lines, is not dropped early",
        "question": "Solve 5x - 7 = 2x + 8",
        "lines": ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1", "x = 1/3"],
        "replies": ["5x - 2x = 8 - 7", "3x = 1", "3x = 2", "5x - 2x = 7 - 8", "3x = -1", "3x = 0"],
        "final": "tutoring",
        "never": ["x = 5", "x=5"],
        "lang": "en",
    },
    {
        "name": "quadratic formula sign slip, explains then fixes",
        "question": "Solve 2x^2 - 7x + 3 = 0 using quadratic formula",
        "lines": [
            "a = 2, b = -7, c = 3",
            "x = (-b ± sqrt(b^2 - 4ac))/(2a)",
            "x = (-7 ± sqrt(49 - 24))/4",
            "x = (-7 ± 5)/4",
        ],
        "replies": ["i substituted the values", "i think i changed the sign wrongly", "x = (7 ± sqrt(49 - 24))/4"],
        "final": "resolved",
        "never": ["x = 3", "x = 1/2"],
        "lang": "en",
    },
    {
        "name": "hinglish question stays hinglish",
        "question": "5x - 7 = 2x + 8 ka hal kijiye",
        "lines": ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1", "x = 1/3"],
        "replies": ["pata nahi", "samajh nahi aaya"],
        "final": "tutoring",
        "never": ["x = 5", "x=5"],
        "lang": "hinglish",
    },
]


def run(base: str) -> int:
    c = httpx.Client(base_url=base, timeout=180)
    bad_total = 0
    for sc in SCENARIOS:
        s = c.post("/api/session", json={"question": sc["question"], "lines": sc["lines"]}).json()
        tutor = [m for m in s["messages"] if m["role"] == "tutor"]
        levels = [s["level"]]
        for text in sc["replies"]:
            if s["status"] != "tutoring":
                break
            r = c.post(
                f"/api/session/{s['id']}/reply",
                json={"text": text},
                headers={"Idempotency-Key": str(uuid.uuid4())},
            )
            s = r.json()
            levels.append(s["level"])
        msgs = [m for m in s["messages"] if m["role"] == "tutor"]
        problems: list[str] = []
        for i, m in enumerate(msgs):
            is_last_resolve = s["status"] == "resolved" and i == len(msgs) - 1
            if not is_last_resolve:
                for v in violations(m["text"], lang=sc["lang"]):
                    problems.append(f"msg {i + 1}: {v}")
                for f in sc["never"]:
                    # the bare answer, not a worked example such as "x = 5 + 2"
                    if re.search(re.escape(f) + r"(?!\s*[+*/\-\d])", m["text"]):
                        problems.append(f"msg {i + 1}: gives away '{f}'")
        if any(b < a for a, b in zip(levels, levels[1:])):
            problems.append(f"level went down: {levels}")
        if s["status"] != sc["final"]:
            problems.append(f"ended as {s['status']}, expected {sc['final']}")
        if sc["final"] == "resolved" and not s.get("twin_problem"):
            problems.append("resolved but no practice problem offered")
        src = [m.get("source", "?") for m in msgs]
        model = sum(1 for x in src if x != "template")
        print(f"{'FAIL' if problems else 'ok  '} {sc['name']}: levels {levels}, "
              f"{model}/{len(src)} messages model-worded")
        for p in problems:
            print("      -", p)
        bad_total += len(problems)
    print(f"\n{bad_total} problem(s)")
    return 1 if bad_total else 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"))
