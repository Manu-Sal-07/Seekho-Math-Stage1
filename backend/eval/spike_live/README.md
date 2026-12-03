# Spike: on-device live reading

Question: can a small open-source formula-OCR model read notebook lines fast enough, and well enough, to power a live camera mode (read each line locally, check with our verifier, mark the broken line), with no cloud quota?

This folder is a throwaway experiment, **not part of the app**. It needs its own environment:

    python -m venv .spike && .spike/Scripts/pip install rapid_latex_ocr opencv-python-headless pillow numpy sympy requests tokenizers
    .spike/Scripts/python spike.py --images <folder of photos> [--labels labels.json]

Weights (~170 MB) download on first use. Results are written to `results.json` and printed.
