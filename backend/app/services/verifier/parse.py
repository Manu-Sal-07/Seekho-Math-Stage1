"""Safe parser: a student's plain-text maths line -> SymPy objects.

SECURITY: SymPy's own `sympify` / `parse_expr` call `eval`, so a string written on a
photo ("__import__('os')...") could execute code. This module never evals. It
tokenises against a strict whitelist and builds SymPy objects by hand with a
recursive-descent parser, with hard caps on length, depth and exponent size.
Anything it does not understand raises ParseError, and the caller treats that as
"cannot verify this line", never as "the student is wrong".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import sympy as sp

MAX_CHARS = 300
MAX_TOKENS = 150
MAX_DEPTH = 20
MAX_EXP = 40


class ParseError(ValueError):
    """The line is outside what we can safely or reliably interpret."""


_UNICODE = {
    "−": "-", "–": "-", "—": "-", "×": "*", "·": "*", "⋅": "*", "÷": "/",
    "²": "^2", "³": "^3", "π": "pi", "°": "", "√": "sqrt", " ": " ",
    "[": "(", "]": ")", "{": "(", "}": ")",
}  # fmt: skip
_UNSUPPORTED = {"±": "±", "≠": "≠", "<": "<", ">": ">", "≤": "≤", "≥": "≥", "%": "%", "!": "!"}
_ALLOWED = re.compile(r"^[A-Za-z0-9_+\-*/^().=,;:&\s]*$")

_TRIG = {"sin": sp.sin, "cos": sp.cos, "tan": sp.tan}
_RECIP = {"cot": sp.tan, "sec": sp.cos, "cosec": sp.sin, "csc": sp.sin}
_SYMBOL_WORDS = {"theta", "alpha", "beta"}
_WORDS = set(_TRIG) | set(_RECIP) | {"sqrt", "pi"} | _SYMBOL_WORDS
_DEG_WORDS = re.compile(r"\bdeg(?:rees?)?\b", re.IGNORECASE)


# --------------------------------------------------------------------------- data


@dataclass
class EqP:
    lhs: sp.Expr
    rhs: sp.Expr
    lterms: list = field(default_factory=list)  # signed top-level terms, as written
    rterms: list = field(default_factory=list)

    @property
    def d(self) -> sp.Expr:
        return self.lhs - self.rhs


@dataclass
class Parsed:
    kind: str  # "expr" | "eq" | "and" | "or"
    exprs: list = field(default_factory=list)  # for kind == "expr"
    eqs: list = field(default_factory=list)  # for eq / and / or
    continuation: bool = False  # line began with "=" (continues the previous expression)
    text: str = ""

    def symbols(self) -> set:
        out: set = set()
        for e in self.exprs:
            out |= e.free_symbols
        for q in self.eqs:
            out |= q.lhs.free_symbols | q.rhs.free_symbols
        return out


# ------------------------------------------------------------------- normalisation


def normalize(s: str) -> str:
    if len(s) > MAX_CHARS:
        raise ParseError("line too long")
    for ch in _UNSUPPORTED:
        if ch in s:
            raise ParseError(f"unsupported symbol {ch!r}")
    for old, new in _UNICODE.items():
        s = s.replace(old, new)
    s = s.replace("**", "^")
    if not _ALLOWED.match(s):
        raise ParseError("contains characters we cannot read as maths")
    s = _DEG_WORDS.sub("", s)
    # A "." that is not a decimal point (n.d) means "times"
    s = re.sub(r"(?<!\d)\.|\.(?!\d)", "*", s)
    return s.strip()


def _tokenize(s: str) -> list[tuple[str, object]]:
    toks: list[tuple[str, object]] = []
    for m in re.finditer(r"\s*(?:(\d+(?:\.\d+)?)|([A-Za-z]+(?:_[A-Za-z0-9]+)?)|(.))", s):
        num, ident, op = m.groups()
        if num is not None:
            toks.append(("num", sp.Rational(num)))
        elif ident is not None:
            if "_" in ident:
                base = ident.split("_")[0]
                if len(base) != 1:
                    raise ParseError(f"unknown name {ident!r}")
                toks.append(("sym", sp.Symbol(ident, real=True)))
            elif ident.lower() in _WORDS:
                w = ident.lower()
                toks.append(("sym", sp.Symbol(w, real=True)) if w in _SYMBOL_WORDS else ("word", w))
            elif len(ident) <= 2:
                toks.extend(("sym", sp.Symbol(c, real=True)) for c in ident)  # "xy" = x*y
            else:
                raise ParseError(f"unknown word {ident!r}")
        elif op is not None and not op.isspace():
            toks.append(("op", op))
        if len(toks) > MAX_TOKENS:
            raise ParseError("too many tokens")
    return toks


# ------------------------------------------------------------------------- parser


class _Parser:
    def __init__(self, toks: list) -> None:
        self.t = toks
        self.i = 0
        self.depth = 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def eat(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def at_op(self, c: str) -> bool:
        p = self.peek()
        return p is not None and p[0] == "op" and p[1] == c

    def starts_atom(self) -> bool:
        p = self.peek()
        return p is not None and (p[0] in ("num", "sym", "word") or (p[0] == "op" and p[1] == "("))

    def enter(self) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise ParseError("expression nested too deeply")

    def leave(self) -> None:
        self.depth -= 1

    # expr := ['+'|'-'] term (('+'|'-') term)*   -> (value, signed top-level terms)
    def expr(self):
        self.enter()
        sign = 1
        if self.at_op("-"):
            self.eat()
            sign = -1
        elif self.at_op("+"):
            self.eat()
        terms = [sign * self.term()]
        while self.at_op("+") or self.at_op("-"):
            s = 1 if self.eat()[1] == "+" else -1
            terms.append(s * self.term())
        self.leave()
        return sp.Add(*terms), terms

    def term(self):
        v = self.unary()
        while True:
            if self.at_op("*"):
                self.eat()
                v = v * self.unary()
            elif self.at_op("/"):
                self.eat()
                d = self.unary()
                if d == 0:
                    raise ParseError("division by zero")
                v = v / d
            elif self.starts_atom():
                if self.peek()[0] == "num" and self.t[self.i - 1][0] == "num":
                    raise ParseError("two numbers in a row")
                v = v * self.power()  # implicit multiplication: 2x, 3(x+1), x(x-2)
            else:
                return v

    def unary(self):
        if self.at_op("-"):
            self.eat()
            return -self.unary()
        if self.at_op("+"):
            self.eat()
            return self.unary()
        return self.power()

    def power(self):
        base = self.atom()
        if self.at_op("^"):
            self.eat()
            exp = self._exponent()
            base = self._safe_pow(base, exp)
        return base

    def _exponent(self):
        if self.at_op("-"):
            self.eat()
            return -self._exponent()
        if self.at_op("+"):
            self.eat()
        return self.power()

    @staticmethod
    def _safe_pow(base, exp):
        if not exp.is_Number:
            raise ParseError("only numeric exponents are supported")
        if abs(exp) > MAX_EXP:
            raise ParseError("exponent too large")
        if base.is_Number and base != 0 and abs(exp) * float(sp.log(abs(base) + 1, 10)) > 100:
            raise ParseError("number too large")
        if base == 0 and exp < 0:
            raise ParseError("division by zero")
        return sp.Pow(base, exp)

    def atom(self):
        p = self.peek()
        if p is None:
            raise ParseError("expression ended unexpectedly")
        kind, val = p
        if kind == "num":
            self.eat()
            return val
        if kind == "sym":
            self.eat()
            return val
        if kind == "op" and val == "(":
            self.eat()
            v, _ = self.expr()
            if not self.at_op(")"):
                raise ParseError("missing closing bracket")
            self.eat()
            return v
        if kind == "word":
            self.eat()
            return self._word(val)
        raise ParseError(f"unexpected {val!r}")

    def _word(self, w: str):
        if w == "pi":
            return sp.pi
        arg = self.atom()  # "sin 30", "sqrt(25)", "sqrt3"
        if w == "sqrt":
            r = sp.sqrt(arg)
        else:
            f = _TRIG.get(w) or _RECIP[w]
            if not arg.free_symbols and not arg.has(sp.pi):
                arg = arg * sp.pi / 180  # Class 10 angles are in degrees
            r = f(arg)
            if w in _RECIP:
                if r == 0:
                    raise ParseError("division by zero")
                r = 1 / r
        if r.has(sp.I, sp.zoo, sp.nan, sp.oo):
            raise ParseError("not a real number")
        return r


def _parse_side(text: str):
    toks = _tokenize(text)
    if not toks:
        raise ParseError("empty expression")
    p = _Parser(toks)
    value, terms = p.expr()
    if p.i != len(toks):
        raise ParseError(f"could not read {toks[p.i][1]!r}")
    if value.has(sp.zoo, sp.nan, sp.oo):
        raise ParseError("undefined value")
    return value, terms


def _parse_statement(text: str):
    """One statement -> EqP, or a sympy expression when there is no '='."""
    parts = text.split("=")
    if len(parts) == 1:
        return _parse_side(text)[0]
    sides = [_parse_side(p) for p in parts]
    eqs = [
        EqP(sides[i][0], sides[i + 1][0], list(sides[i][1]), list(sides[i + 1][1]))
        for i in range(len(sides) - 1)
    ]
    return eqs if len(eqs) > 1 else eqs[0]


# ------------------------------------------------------------------ line / question


_PM = re.compile(r"±|\+\s*[\\/]\s*-|\+\s*or\s*-|\bplus\s*minus\b", re.IGNORECASE)


def _parse_plus_minus(raw: str) -> Parsed:
    """x = (-b ± r)/c is two equations: the '+' branch or the '-' branch."""
    if len(_PM.findall(raw)) != 1:
        raise ParseError("only one ± per line is supported")
    both = [parse_line(_PM.sub(sign, raw)) for sign in ("+", "-")]
    if all(q.kind == "expr" and q.continuation for q in both):
        # "= (-7 ± 5)/4": two values; the verifier attaches them to the line above (x = ...)
        return Parsed("expr", exprs=[both[0].exprs[0], both[1].exprs[0]], continuation=True, text=raw)
    if not all(q.kind == "eq" for q in both) or both[0].eqs[0].lhs != both[1].eqs[0].lhs:
        raise ParseError("± is only supported in an equation like x = ...")
    return Parsed("or", eqs=[both[0].eqs[0], both[1].eqs[0]], text=raw)


def parse_line(raw: str) -> Parsed:
    if _PM.search(raw):
        return _parse_plus_minus(raw)
    s = normalize(raw)
    if ":" in s:  # "Add (1) & (2): 2x = 18" -> keep the maths after the colon
        s = s.rsplit(":", 1)[1].strip()
    s = re.sub(r"^\(\s*\d+\s*\)\s+(?=[A-Za-z(])", "", s)  # "(1) x + y = 14"
    s = s.replace("&", ",")
    if not s:
        raise ParseError("empty line")
    continuation = s.startswith("=")
    if continuation:
        s = s[1:].strip()

    or_parts = [p.strip() for p in re.split(r"\bor\b", s, flags=re.IGNORECASE) if p.strip()]
    statements: list = []
    for part in or_parts:
        subs = [
            x.strip() for x in re.split(r"[,;]|\band\b", part, flags=re.IGNORECASE) if x.strip()
        ]
        statements.append([_parse_statement(x) for x in subs])

    if len(statements) == 1 and len(statements[0]) == 1:
        one = statements[0][0]
        if isinstance(one, list):  # chain a = b = c
            return Parsed("and", eqs=one, text=raw)
        if isinstance(one, EqP):
            return Parsed("eq", eqs=[one], text=raw)
        return Parsed("expr", exprs=[one], continuation=continuation, text=raw)

    flat = [x for group in statements for x in group]
    if not all(isinstance(x, EqP) for x in flat):
        raise ParseError("a list must contain only equations")
    if len(statements) > 1:
        if any(len(g) > 1 for g in statements):
            raise ParseError("mixed 'or' and ',' lists are not supported")
        return Parsed("or", eqs=flat, text=raw)
    syms = {q.lhs for q in flat}
    if (
        len(flat) > 1
        and len(syms) == 1
        and next(iter(syms)).is_Symbol
        and all(q.rhs.is_number for q in flat)
    ):
        return Parsed("or", eqs=flat, text=raw)  # "x = 2, x = 3" lists solutions
    one_unknown = set().union(*(q.d.free_symbols for q in flat))
    if len(flat) > 1 and len(one_unknown) == 1:
        # "x - 2 = 0, x - 3 = 0": factors set to zero, each one a way to be a root
        return Parsed("or", eqs=flat, text=raw)
    return Parsed("and", eqs=flat, text=raw)


_QUESTION_VERB = re.compile(
    r"^\s*(?:q\.?\s*\d*\.?|question)?\s*(?:solve|find|evaluate|simplify|expand|factori[sz]e|"
    r"determine|calculate|compute)\b[:\s]*",
    re.IGNORECASE,
)


def parse_question(text: str) -> Parsed | None:
    """Best-effort parse of the question; None when it is a word problem or unsupported."""
    if not text or not text.strip():
        return None
    s = _QUESTION_VERB.sub("", text.strip(), count=1)
    s = re.sub(r"\b(?:by|using|with|via|through|applying)\b.*$", "", s, flags=re.IGNORECASE)  # "by formula", "using the quadratic formula"
    s = re.sub(r"\bfor\s+[a-z]\b", "", s, flags=re.IGNORECASE)
    try:
        return parse_line(s.strip(" .:"))
    except ParseError:
        return None
