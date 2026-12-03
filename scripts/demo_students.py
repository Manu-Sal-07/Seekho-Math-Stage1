"""Play the two demo students against a running backend and print the conversations.

    cd backend && uv run python ../scripts/demo_students.py [--base http://127.0.0.1:8000]

Student A is quick: one hint and she fixes it. Student B stays confused, switches to
Hinglish, asks for the answer, and climbs the help levels until the corrected step is shown.
Both use made-up working. Use it as a dry run before recording, and for the transcripts.
"""

from __future__ import annotations

import argparse
import uuid

import httpx

STUDENTS = [
    {
        "name": "Student A (quick)",
        "question": "Solve 5x - 7 = 2x + 8",
        "lines": ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1", "x = 1/3"],
        "replies": ["5x - 2x = 8 + 7"],
    },
    {
        "name": "Student B (stays confused)",
        "question": "Solve (x + 3)^2 = 2x + 15",
        "lines": ["(x + 3)^2 = 2x + 15", "x^2 + 9 = 2x + 15", "x^2 - 2x - 6 = 0"],
        "replies": [
            "I don't know",
            "mujhe samajh nahi aaya",
            "x^2 + 9 = 2x + 15",
            "bata do answer",
            "pata nahi",
            "x^2 + 6x + 9 = 2x + 15",
        ],
    },
]


def show(msg: dict) -> None:
    who = "  TUTOR " if msg["role"] == "tutor" else "  STUDENT"
    lvl = f" [L{msg['level']}]" if msg.get("level") else ""
    print(f"{who}{lvl}: {msg['text']}")


def play(client: httpx.Client, s: dict) -> None:
    print(f"\n=== {s['name']} ===\nQuestion: {s['question']}")
    for i, line in enumerate(s["lines"], 1):
        print(f"  line {i}: {line}")
    r = client.post("/api/session", json={"question": s["question"], "lines": s["lines"]})
    r.raise_for_status()
    view = r.json()
    print(f"-> first break at line {view['break_line']}")
    shown = 0
    for m in view["messages"]:
        show(m)
        shown += 1
    for text in s["replies"]:
        if view["status"] != "tutoring":
            break
        r = client.post(
            f"/api/session/{view['id']}/reply",
            json={"text": text},
            headers={"Idempotency-Key": str(uuid.uuid4())},
        )
        r.raise_for_status()
        view = r.json()
        for m in view["messages"][shown:]:
            show(m)
        shown = len(view["messages"])
    print(f"-> status: {view['status']}" + (f", twin: {view['twin_problem']}" if view["twin_problem"] else ""))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    args = ap.parse_args()
    with httpx.Client(base_url=args.base, timeout=60) as client:
        for s in STUDENTS:
            play(client, s)


if __name__ == "__main__":
    main()
