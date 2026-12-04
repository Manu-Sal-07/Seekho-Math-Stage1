"""Spike: split a notebook photo into lines, read each with RapidLaTeXOCR, time it.

Segmentation: grayscale -> remove ruled lines -> binarise -> horizontal projection -> bands.
Reading: pix2tex-style ONNX model (printed + handwritten formulas) on each cropped line.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import cv2
import numpy as np

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND))


def find_lines(img_bgr: np.ndarray, min_h: int = 14) -> list[tuple[int, int]]:
    g = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    g = cv2.GaussianBlur(g, (3, 3), 0)
    bw = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 15)
    w = bw.shape[1]
    # ruled lines are long and thin: find and remove them
    rule = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(w // 4, 40), 1)))
    bw = cv2.subtract(bw, rule)
    vrule = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(bw.shape[0] // 3, 40))))
    bw = cv2.subtract(bw, vrule)
    bw = cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    prof = bw.sum(axis=1).astype(float) / 255
    thresh = max(prof.max() * 0.04, 3)
    on = prof > thresh
    bands, start = [], None
    for y, v in enumerate(on):
        if v and start is None:
            start = y
        if not v and start is not None:
            if y - start >= min_h:
                bands.append((start, y))
            start = None
    if start is not None and len(on) - start >= min_h:
        bands.append((start, len(on)))
    # merge bands separated by a tiny gap (e.g. fraction bars, i-dots)
    merged: list[tuple[int, int]] = []
    for a, b in bands:
        if merged and a - merged[-1][1] < 10:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    return merged


def clean(row: np.ndarray) -> np.ndarray:
    """Black text on white: drop colour, paper texture and ruled lines before reading."""
    g = cv2.cvtColor(row, cv2.COLOR_BGR2GRAY)
    bw = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 15)
    rule = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(bw.shape[1] // 3, 30), 1)))
    bw = cv2.subtract(bw, rule)
    vrule = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(bw.shape[0] * 2 // 3, 20))))
    bw = cv2.subtract(bw, vrule)
    bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, np.ones((2, 2), np.uint8))
    out = 255 - bw
    return cv2.cvtColor(out, cv2.COLOR_GRAY2BGR)


def crop_line(img: np.ndarray, band: tuple[int, int], pad: int = 8) -> np.ndarray:
    a, b = max(band[0] - pad, 0), min(band[1] + pad, img.shape[0])
    row = img[a:b]
    g = cv2.cvtColor(row, cv2.COLOR_BGR2GRAY)
    bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    cols = np.where(bw.sum(axis=0) > 0)[0]
    if len(cols):
        row = row[:, max(cols[0] - pad, 0) : cols[-1] + pad]
    return row


def latex_to_plain(s: str) -> str:
    B = chr(92)  # a backslash, built here so no string-escape surprises
    s = s.strip().strip("$")
    frac = re.compile(re.escape(B + "frac") + r"\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
    sqrt = re.compile(re.escape(B + "sqrt") + r"\s*\{([^{}]*)\}")
    for _ in range(4):
        s = frac.sub(lambda m: f"({m.group(1)})/({m.group(2)})", s)
        s = sqrt.sub(lambda m: f"sqrt({m.group(1)})", s)
    for word, rep in (("left", ""), ("right", ""), ("cdot", "*"), ("times", "*")):
        s = s.replace(B + word, rep)
    for fn in ("sin", "cos", "tan"):
        s = s.replace(B + fn, fn)
    s = re.compile(r"\^\s*\{([^{}]*)\}").sub(lambda m: "^" + m.group(1), s)
    s = re.compile(r"_\s*\{([^{}]*)\}").sub(lambda m: "_" + m.group(1), s)
    s = s.replace("{", "(").replace("}", ")").replace(B, "")
    return re.sub(r"\s+", " ", s).strip()


def norm(s: str) -> str:
    """Compare lines ignoring spaces, '*' and a stray '.' used as times."""
    s = s.replace("**", "^").replace("×", "").replace("*", "").replace("x5", "x5")
    return re.sub(r"\s+", "", s).lower()



def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--labels", help="json: {file: [line, ...]} ground-truth lines")
    ap.add_argument("--save-crops", action="store_true")
    ap.add_argument("--engine", choices=["rapid", "texo"], default="rapid")
    ap.add_argument("--clean", action="store_true", help="binarise crops first")
    args = ap.parse_args()

    if args.engine == "texo":
        from texo_reader import Texo

        ocr = Texo()
    else:
        from rapid_latex_ocr import LaTeXOCR

        ocr = LaTeXOCR()
    labels = json.loads(Path(args.labels).read_text(encoding="utf-8")) if args.labels else {}
    out, n_lines, n_match, times = [], 0, 0, []

    for path in sorted(Path(args.images).glob("*")):
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue
        img = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
        t0 = time.perf_counter()
        bands = find_lines(img)
        t_seg = time.perf_counter() - t0
        lines = []
        for i, band in enumerate(bands):
            crop = crop_line(img, band)
            if args.clean:
                crop = clean(crop)
            if (crop.min(axis=2) < 128).sum() < 120:  # nothing but a stray mark
                continue
            if args.save_crops:
                cv2.imwrite(str(Path(args.images) / f"crop_{path.stem}_{i + 1}.png"), crop)
            ok, enc = cv2.imencode(".png", crop)
            t1 = time.perf_counter()
            try:
                latex, _ = ocr(enc.tobytes())
            except Exception as exc:  # noqa: BLE001
                latex = f"<error {type(exc).__name__}>"
            dt = time.perf_counter() - t1
            times.append(dt)
            lines.append({"band": band, "latex": latex, "plain": latex_to_plain(latex), "s": round(dt, 2)})
        gold = labels.get(path.name)
        if gold:
            for got, want in zip(lines, gold, strict=False):
                got["want"] = want
                got["match"] = norm(got["plain"]) == norm(want)
                n_match += got["match"]
            n_lines += len(gold)
        out.append({"image": path.name, "lines_found": len(lines),
                    "lines_expected": len(gold) if gold else None, "segment_s": round(t_seg, 3), "lines": lines})
        print(f"{path.name}: {len(lines)} lines" + (f" (expected {len(gold)})" if gold else ""))
        for ln in lines:
            flag = "" if "match" not in ln else (" OK " if ln["match"] else " XX ")
            print(f"  {flag} {ln['s']:>5}s  {ln['plain']!r}" + (f"   want {ln['want']!r}" if "want" in ln else ""))

    if times:
        print(f"\nlines read: {len(times)}  median {np.median(times):.2f}s  p90 {np.percentile(times, 90):.2f}s")
    if n_lines:
        print(f"exact line match: {n_match}/{n_lines} = {100 * n_match / n_lines:.0f}%")
    (Path(__file__).parent / "results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
