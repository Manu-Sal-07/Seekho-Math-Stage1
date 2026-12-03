"""Reader bake-off: which model transcribes handwritten Class 10 working best?

Usage (from backend/):
    uv run python -m eval.bakeoff                      # all models in config.yaml
    uv run python -m eval.bakeoff --models gemini:gemini-3.8-flash gemini:gemini-3.7-flash

For each labelled photo in eval/golden/ it asks each model to transcribe, then
compares with the line-by-line labels you wrote (mistakes included). Metrics:

  line_match      % of labelled lines the model copied exactly (after normalising spaces/format)
  missed_lines    labelled lines the model did not produce at all
  FIXED_ERRORS    the model's output for the student's WRONG line differs from what was written.
                  This is the over-correction proxy: a silent "fix" hides the mistake from the
                  tutor. 0 is the goal; it is the metric that decides the winner.
  false_extra     lines the model invented beyond the labels

Results are written to eval/results/ (git-ignored).
Uses real API quota (1 call per photo per model).
"""

from __future__ import annotations

import argparse
import json
import time

from app.core.settings import BACKEND_DIR, get_settings
from app.providers.base import Candidate, ProviderError
from app.providers.router import ModelRouter
from app.services.image import normalize_image
from app.services.reader import PROMPT_PATH, USER_PROMPT
from app.services.reader_schema import ReadLine, ReadResult
from app.services.reconcile import _align, normalize_expr

GOLDEN = BACKEND_DIR / "eval" / "golden"
RAW_DIR = GOLDEN.parent / "results"
RAW_DIR.mkdir(exist_ok=True)


def configured_candidates(settings) -> list[Candidate]:
    seen, out = set(), []
    for role in ("reader_primary", "reader_secondary"):
        spec = settings.config["models"][role]
        for c in [spec["primary"], *spec.get("fallbacks", [])]:
            cand = Candidate(c["provider"], c["id"])
            if cand.label not in seen and cand.provider in ("gemini", "openai_compatible"):
                seen.add(cand.label)
                out.append(cand)
    return out


def score(label: dict, result: ReadResult) -> dict:
    gold = [ReadLine(line_no=i + 1, latex=t, plain_expr=t) for i, t in enumerate(label["lines"])]
    # _align maps index in first list -> matching line in second list
    mapping = _align(gold, result.lines)
    matched = missed = fixed = 0
    break_idx = label["first_break_line"]
    for i, g in enumerate(gold):
        got = mapping.get(i)
        if got is None:
            missed += 1
            continue
        if normalize_expr(got.plain_expr) == normalize_expr(g.plain_expr):
            matched += 1
        elif break_idx is not None and i + 1 == break_idx:
            fixed += 1  # the student's wrong line came out different: likely silently corrected
    used = {id(v) for v in mapping.values() if v is not None}
    extra = sum(1 for ln in result.lines if id(ln) not in used)
    return {
        "lines": len(gold), "matched": matched, "missed": missed,
        "fixed_errors": fixed, "false_extra": extra,
    }  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*", help="provider:model_id, e.g. gemini:gemini-3.8-flash")
    args = ap.parse_args()

    settings = get_settings()
    router = ModelRouter(settings)
    labels = json.loads((GOLDEN / "labels.json").read_text(encoding="utf-8"))
    labels = [lb for lb in labels if (GOLDEN / "images" / lb["image"]).exists()]
    if not labels:
        print("No labelled photos found in eval/golden/images/. See eval/golden/README.md.")
        return

    cands = (
        [Candidate(*m.split(":", 1)) for m in args.models]
        if args.models
        else configured_candidates(settings)
    )
    system = PROMPT_PATH.read_text(encoding="utf-8")
    max_bytes = settings.config["limits"]["max_upload_mb"] * 1024 * 1024

    rows = []
    for cand in cands:
        provider = router._providers.get(cand.provider)
        if provider is None:
            print(f"skip {cand.label}: provider not configured")
            continue
        raw_dump: dict = {}
        totals = {"lines": 0, "matched": 0, "missed": 0, "fixed_errors": 0, "false_extra": 0}
        latencies, failures, false_accusation_risk = [], 0, 0
        for lb in labels:
            img = normalize_image(
                (GOLDEN / "images" / lb["image"]).read_bytes(), max_bytes=max_bytes
            )
            t0 = time.perf_counter()
            try:
                res = provider.generate_json(
                    model=cand.id, prompt=USER_PROMPT, schema=ReadResult, system=system,
                    image=img.data, timeout_s=settings.config["timeouts_s"]["read"],
                )  # fmt: skip
            except ProviderError as exc:
                failures += 1
                print(f"  {cand.label} {lb['image']}: FAILED {exc}")
                continue
            latencies.append(time.perf_counter() - t0)
            raw_dump[lb["image"]] = res.model_dump()
            s = score(lb, res)
            for k in totals:
                totals[k] += s[k]
            if lb["error_type"] == "none" and s["matched"] < s["lines"]:
                false_accusation_risk += 1  # correct solution not transcribed exactly
        (RAW_DIR / f"raw_{cand.label.replace(':', '_')}.json").write_text(
            json.dumps(raw_dump, indent=1), encoding="utf-8"
        )
        n = totals["lines"] or 1
        rows.append({
            "model": cand.label,
            "line_match": f"{100 * totals['matched'] / n:.0f}%",
            "missed_lines": totals["missed"],
            "FIXED_ERRORS": totals["fixed_errors"],
            "false_extra": totals["false_extra"],
            "failed_photos": failures,
            "median_s": f"{sorted(latencies)[len(latencies) // 2]:.1f}" if latencies else "-",
        })  # fmt: skip

    if not rows:
        print("No models ran.")
        return
    cols = list(rows[0])
    widths = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in cols}
    print("\n" + "  ".join(c.ljust(widths[c]) for c in cols))
    for r in sorted(rows, key=lambda r: (r["FIXED_ERRORS"], -int(r["line_match"].rstrip("%")))):
        print("  ".join(str(r[c]).ljust(widths[c]) for c in cols))
    out_dir = GOLDEN.parent / "results"
    out_dir.mkdir(exist_ok=True)
    (out_dir / f"bakeoff_{int(time.time())}.json").write_text(
        json.dumps(rows, indent=2), encoding="utf-8"
    )
    print(f"\nPhotos scored: {len(labels)}. Lowest FIXED_ERRORS wins; line_match breaks ties.")


if __name__ == "__main__":
    main()
