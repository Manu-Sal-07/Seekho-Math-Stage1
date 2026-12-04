"""Spoken maths to written maths: "five x minus two x equals eight plus seven" -> "5x - 2x = 8 + 7".

Speech recognition writes what it hears, so a student who says a line instead of typing it gets
words, not symbols. This only ever turns a reply into a maths line when EVERY word is understood;
anything else stays an ordinary sentence, so a spoken explanation is never mangled.
"""

from __future__ import annotations

import re

_UNITS = {
    w: i
    for i, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen".split()
    )
}
_TENS = {
    w: 10 * (i + 2)
    for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())
}
_PHRASES = [  # longest first
    ("plus or minus", "±"),
    ("square root of", "sqrt("),
    ("is equal to", "="),
    ("equal to", "="),
    ("equals", "="),
    ("equal", "="),
    ("divided by", "/"),
    ("multiplied by", "*"),
    ("raised to the power of", "^"),
    ("raised to the power", "^"),
    ("to the power of", "^"),
    ("to the power", "^"),
    ("open bracket", "("),
    ("close bracket", ")"),
    ("squared", "^2"),
    ("cubed", "^3"),
    ("plus", "+"),
    ("minus", "-"),
    ("times", "*"),
    ("into", "*"),
    ("over", "/"),
]
_SYMBOL = re.compile(r"^(?:[\d.+\-*/^=()±]+|sqrt\()$")
_VARIABLE = re.compile(r"^[a-z]$")
_VAR_ALIASES = {"ex": "x", "why": "y", "zed": "z", "en": "n", "bee": "b", "see": "c", "dee": "d"}


def _number(words: list[str], i: int) -> tuple[int, int] | None:
    """A number made of words starting at i: (value, words used)."""
    w = words[i]
    if w in _TENS:
        v, n = _TENS[w], 1
        if i + 1 < len(words) and words[i + 1] in _UNITS and 0 < _UNITS[words[i + 1]] < 10:
            return v + _UNITS[words[i + 1]], 2
        return v, n
    if w in _UNITS:
        v, n = _UNITS[w], 1
        if i + 1 < len(words) and words[i + 1] == "hundred":
            v, n = v * 100, 2
            if i + 2 < len(words) and words[i + 2] == "and":
                n += 1
            if i + n < len(words):
                rest = _number(words, i + n)
                if rest:
                    v, n = v + rest[0], n + rest[1]
        return v, n
    return None


def spoken_to_math(text: str) -> str | None:
    s = re.sub(r"[,;?!]", " ", text.lower().strip().rstrip("."))
    s = re.sub(r"(?<!\d)\.(?!\d)", " ", s)  # a full stop is not a decimal point
    for a, b in _PHRASES:
        s = re.sub(rf"\b{a}\b", f" {b} ", s)
    words = s.split()
    out: list[str] = []
    i = 0
    while i < len(words):
        w = words[i]
        w = _VAR_ALIASES.get(w, w)
        got = _number(words, i)
        if got and w not in _VAR_ALIASES:
            out.append(str(got[0]))
            i += got[1]
            continue
        if w == "point" and out and out[-1].isdigit() and i + 1 < len(words) and words[i + 1] in _UNITS:
            out[-1] += "." + str(_UNITS[words[i + 1]])
            i += 2
            continue
        if _SYMBOL.match(w) or _VARIABLE.match(w):
            out.append(w)
            i += 1
            continue
        return None  # a word we do not understand: this is a sentence, leave it alone
    joined = " ".join(out)
    if "sqrt(" in joined:  # "square root of 25": close the bracket after the next term
        joined = re.sub(r"sqrt\(\s*([\w.]+)", r"sqrt(\1)", joined)
    joined = re.sub(r"(\d)\s+([a-z])\b", r"\1\2", joined)  # "5 x" -> "5x"
    if not re.search(r"[=+\-*/^±]", joined) or not re.search(r"[\da-z]", joined):
        return None
    joined = re.sub(r"\s*\^\s*", "^", joined)  # "x ^2" -> "x^2"
    return re.sub(r"\s+", " ", joined).strip()
