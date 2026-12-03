"""Block commits that contain API keys.

Runs as a pre-commit hook (see .pre-commit-config.yaml) with no external
dependencies, so it works even where gitleaks is not installed. CI also runs
gitleaks as a second, stronger check.

Usage: python scripts/check_secrets.py <file> [<file> ...]
Exit code 1 if anything that looks like a secret is found.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

PATTERNS: dict[str, re.Pattern[str]] = {
    "Google API key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "Anthropic API key": re.compile(r"sk-ant-[0-9A-Za-z_\-]{20,}"),
    "OpenAI-style key": re.compile(r"\bsk-(?:proj-)?[0-9A-Za-z]{32,}"),
    "Private key block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    # A non-empty assignment to a *_API_KEY variable in an env-style file
    "Env API key value": re.compile(r"^[A-Z0-9_]*API_KEY\s*=\s*['\"]?[^\s'\"#]{12,}", re.MULTILINE),
}

SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".pdf", ".lock"}
ALLOWED_FILES = {".env.example"}


def scan(path: Path) -> list[str]:
    if path.suffix.lower() in SKIP_SUFFIXES or not path.is_file():
        return []
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    hits = []
    for name, pattern in PATTERNS.items():
        if name == "Env API key value" and path.name in ALLOWED_FILES:
            continue
        for match in pattern.finditer(text):
            line_no = text.count("\n", 0, match.start()) + 1
            hits.append(f"{path}:{line_no}: possible {name}")
    return hits


def main(argv: list[str]) -> int:
    if any(Path(a).name == ".env" for a in argv):
        print("Refusing to commit .env (it holds secrets).")
        return 1
    hits = [hit for arg in argv for hit in scan(Path(arg))]
    for hit in hits:
        print(hit)
    if hits:
        print("\nCommit blocked: remove the secret(s) above and keep them in .env only.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
