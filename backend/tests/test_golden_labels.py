"""Keep the golden labels well-formed so eval runs never fail on bad data."""

import json
from pathlib import Path

GOLDEN = Path(__file__).resolve().parents[1] / "eval" / "golden"
VALID_TYPES = {"slip", "procedural", "misconception", "prerequisite", "none"}


def test_labels_are_consistent():
    labels = json.loads((GOLDEN / "labels.json").read_text(encoding="utf-8"))
    names = [entry["image"] for entry in labels]
    assert len(names) == len(set(names)), "duplicate image names"
    for entry in labels:
        assert entry["lines"], entry["image"]
        assert entry["error_type"] in VALID_TYPES, entry["image"]
        brk = entry["first_break_line"]
        if entry["error_type"] == "none":
            assert brk is None, f"{entry['image']}: no-error photo must have null break"
        else:
            assert brk is not None and 1 <= brk <= len(entry["lines"]), entry["image"]
