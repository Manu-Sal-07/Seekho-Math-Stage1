"""The response contract: what a tutor message must satisfy before a student sees it.

The model only rewords a draft the teaching system wrote. This module checks the reworded message
in plain code, so a free-tier model that drifts (invents an equation, praises a wrong idea, answers
in another language, adds pet names) is caught and retried, then replaced by the template.

`violations()` is pure and cheap, which is the point: every rule is a unit test, and the same
function scores recorded conversations in eval/tutor_eval.py.
"""

from __future__ import annotations

import re

MAX_CHARS = 380
MAX_SENTENCES = 4

# Verdicts on the student's thinking. Only the system may say these (they are in a draft only
# when the code has verified something), so a model must not add them on its own.
_VERDICT = re.compile(
    r"\b(you'?re right|you are right|that'?s right|that is right|exactly(?=\s*[!.,]|\s+right)|perfect(ly)?|spot on|"
    r"great choice|good choice|nailed it|well done|you got it|you'?ve got it|great catch|"
    r"nice catch|spotting that|you understand|you understood|brilliant|excellent|"
    r"that'?s correct|that is correct)\b",
    re.IGNORECASE,
)
_PET_NAME = re.compile(
    r"\b(dear|sweetie|buddy|champ|my friend|young man|kiddo|beta|beti|yaar|bhai|dost)\b", re.IGNORECASE
)
# romanised Hindi in a reply to an English student (Hinglish students get it, English ones do not)
_ROMAN_HINDI = re.compile(
    r"\b(koi baat nahi|arre|chinta mat|bilkul|shabash|samajh|theek hai)\b", re.IGNORECASE
)
_EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
_DEVANAGARI = re.compile("[ऀ-ॿ]")
_NUM = re.compile(r"\d+(?:\.\d+)?")


def _numbers(*texts: str) -> set[str]:
    return {n for t in texts for n in _NUM.findall(t)}


def violations(
    message: str,
    *,
    draft: str | None = None,
    student_text: str = "",
    lang: str = "en",
    action: str = "hint",
    line_numbers: tuple[int, ...] = (),
) -> list[str]:
    """Reasons the message may not be shown (empty list: it may). `draft` is the system's own
    wording; with it, anything the model adds that the draft lacks is judged."""
    bad: list[str] = []
    if len(message) > MAX_CHARS:
        bad.append("too long: keep it to three short sentences")
    if len(re.findall(r"[.!?](?:\s|$)", message)) > MAX_SENTENCES:
        bad.append("too many sentences")
    if _EMOJI.search(message):
        bad.append("no emoji")
    if _PET_NAME.search(message):
        bad.append("no pet names")
    if lang == "en" and _ROMAN_HINDI.search(message):
        bad.append("reply in the student's language (English)")
    if lang == "hi" and not _DEVANAGARI.search(message):
        bad.append("answer in Hindi, in Devanagari")
    if lang != "hi" and _DEVANAGARI.search(message):
        bad.append("answer in Roman letters, like the draft")

    if action != "resolve":
        for m in _VERDICT.finditer(message):
            if draft is None or m.group(0).lower() not in draft.lower():
                bad.append(
                    f"do not say '{m.group(0)}': nothing the student wrote has been verified"
                )
                break

    if draft is not None:
        allowed = _numbers(draft, student_text, *(str(n) for n in line_numbers))
        extra = sorted(_numbers(message) - allowed)
        if extra:
            bad.append(f"do not add numbers that are not in the draft ({', '.join(extra)})")
        if "=" in message and "=" not in draft:
            bad.append("do not add an equation that is not in the draft")
        if draft.count("?") < message.count("?") and message.count("?") > 1:
            bad.append("ask at most one question")
    return bad
