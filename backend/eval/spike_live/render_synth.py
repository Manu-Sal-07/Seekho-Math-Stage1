"""Render handwriting-STYLE pages (a handwriting font on ruled paper, light noise, small tilt).

This is a stand-in, much easier than real pens and real children: use it only to test the
plumbing and to get a best-case number. It proves nothing about real handwriting.
"""

import json
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = Path("C:/Windows/Fonts/Inkfree.ttf")
PAGES = {
    "s01_linear.png": ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1", "x = 1/3"],
    "s02_square.png": ["(x + 3)^2 = 2x + 15", "x^2 + 9 = 2x + 15", "x^2 - 2x - 6 = 0"],
    "s03_pair.png": ["x + y = 14", "x - y = 4", "2x = 18", "x = 8", "y = 6"],
    "s04_factor.png": ["x^2 - 5x + 6 = 0", "x^2 - 2x - 3x + 6 = 0", "(x - 2)(x - 3) = 0", "x = 2, x = 3"],
    "s05_ap.png": ["a = 3, d = 5, n = 20", "a_n = a + nd", "a_20 = 3 + 20x5", "a_20 = 103"],
    "s06_trig.png": ["2 sin 30 + 3 cos 60", "= 2(sqrt(3)/2) + 3(1/2)", "= sqrt(3) + 3/2"],
}
SUP = {"^2": "²", "^3": "³"}


def draw_text(s: str) -> str:
    for k, v in SUP.items():
        s = s.replace(k, v)
    return s.replace("sqrt(3)", "√3")


def render(lines, seed):
    rng = random.Random(seed)
    w, h, step = 900, 120 + 110 * len(lines), 110
    img = Image.new("RGB", (w, h), (250, 250, 246))
    d = ImageDraw.Draw(img)
    for y in range(110, h, step // 2 + 5):  # ruled paper
        d.line([(0, y), (w, y)], fill=(185, 205, 225), width=2)
    d.line([(70, 0), (70, h)], fill=(220, 120, 120), width=2)
    font = ImageFont.truetype(str(FONT), 54)
    for i, s in enumerate(lines):
        d.text((100 + rng.randint(-6, 6), 70 + i * step + rng.randint(-5, 5)), draw_text(s), font=font, fill=(25, 45, 140))
    img = img.rotate(rng.uniform(-1.5, 1.5), resample=Image.BICUBIC, fillcolor=(250, 250, 246))
    arr = np.asarray(img).astype(np.int16) + np.random.default_rng(seed).normal(0, 6, (h, w, 3)).astype(np.int16)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for i, (name, lines) in enumerate(PAGES.items()):
        render(lines, i).save(out / name)
    (out / "labels.json").write_text(json.dumps(PAGES, indent=1), encoding="utf-8")
    print("wrote", len(PAGES), "pages to", out)
