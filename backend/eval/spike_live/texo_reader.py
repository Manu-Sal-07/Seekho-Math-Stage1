"""Texo (alephpi/FormulaNet, ~20M params) formula OCR via onnxruntime. AGPL-3.0 weights.

Preprocessing and greedy decoding follow the Texo repo (src/texo/data/processor/image_processor.py):
crop margin, thumbnail into 384x384 and pad, grayscale, normalise (0.7931, 0.1738).
"""

from __future__ import annotations

import time

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from PIL import Image, ImageOps
from tokenizers import Tokenizer

REPO = "alephpi/FormulaNet"
MEAN, STD, SIZE = 0.7931, 0.1738, 384
BOS, EOS, MAX_TOKENS = 0, 2, 96


def _crop_margin(img: Image.Image) -> Image.Image:
    g = np.asarray(img.convert("L")).astype(np.float32)
    lo, hi = g.min(), g.max()
    if hi == lo:
        return img
    g = (g - lo) / (hi - lo) * 255
    ys, xs = np.where(g < 200)
    if len(xs) == 0:
        return img
    return img.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))


def _prep(img: Image.Image) -> np.ndarray:
    img = _crop_margin(img.convert("RGB"))
    w, h = img.size
    scale = SIZE / max(w, h)
    img = img.resize((max(int(w * scale), 1), max(int(h * scale), 1)), Image.BICUBIC)
    dw, dh = SIZE - img.width, SIZE - img.height
    img = ImageOps.expand(img, (dw // 2, dh // 2, dw - dw // 2, dh - dh // 2))  # black padding
    arr = np.asarray(img.convert("L")).astype(np.float32) / 255.0
    arr = (arr - MEAN) / STD
    return np.stack([arr, arr, arr])[None]


class Texo:
    def __init__(self) -> None:
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        files = {n: hf_hub_download(REPO, n) for n in (
            "onnx/encoder_model.onnx", "onnx/decoder_model.onnx", "onnx/tokenizer.json")}
        self.enc = ort.InferenceSession(files["onnx/encoder_model.onnx"], opts, providers=["CPUExecutionProvider"])
        self.dec = ort.InferenceSession(files["onnx/decoder_model.onnx"], opts, providers=["CPUExecutionProvider"])
        self.tok = Tokenizer.from_file(files["onnx/tokenizer.json"])

    def __call__(self, png_bytes: bytes) -> tuple[str, float]:
        import io

        t0 = time.perf_counter()
        img = Image.open(io.BytesIO(png_bytes))
        hidden = self.enc.run(None, {"pixel_values": _prep(img)})[0]
        ids = [BOS]
        for _ in range(MAX_TOKENS):
            logits = self.dec.run(
                ["logits"], {"input_ids": np.array([ids], dtype=np.int64), "encoder_hidden_states": hidden}
            )[0]
            nxt = int(logits[0, -1].argmax())
            if nxt == EOS:
                break
            ids.append(nxt)
        text = self.tok.decode(ids[1:], skip_special_tokens=True)
        return text, time.perf_counter() - t0
