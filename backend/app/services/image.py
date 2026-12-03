"""Untrusted-upload handling.

Every uploaded photo is decoded, orientation-fixed, stripped of metadata (EXIF can
carry GPS) and RE-ENCODED to JPEG. Re-encoding drops any payload hidden in the
original bytes. The result is what we hash, store and send to models.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

# Decompression-bomb guard: Pillow raises if an image exceeds 2x this many pixels.
Image.MAX_IMAGE_PIXELS = 40_000_000

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}  # MPO = some phone JPEGs


class ImageRejected(ValueError):
    """The upload is not an acceptable image. Message is safe to show the user."""


@dataclass(frozen=True)
class NormalizedImage:
    data: bytes  # clean JPEG bytes
    sha256: str
    width: int
    height: int
    mime: str = "image/jpeg"


def normalize_image(raw: bytes, *, max_bytes: int, max_side_px: int = 2048) -> NormalizedImage:
    if not raw:
        raise ImageRejected("Empty upload.")
    if len(raw) > max_bytes:
        raise ImageRejected(f"Image is larger than {max_bytes // (1024 * 1024)} MB.")

    try:
        with Image.open(io.BytesIO(raw)) as probe:
            fmt = probe.format
            probe.verify()  # cheap integrity check; image must be reopened afterwards
        if fmt not in ALLOWED_FORMATS:
            raise ImageRejected("Please upload a JPEG, PNG or WebP photo.")
        img = Image.open(io.BytesIO(raw))
        img.load()
    except ImageRejected:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError):
        raise ImageRejected("That file could not be read as an image.") from None

    img = ImageOps.exif_transpose(img)  # apply the phone's rotation, then drop EXIF below
    if img.mode not in ("RGB", "L"):
        # Flatten transparency onto white (screenshots, PNGs)
        rgba = img.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        img = background
    else:
        img = img.convert("RGB")

    if max(img.size) > max_side_px:
        img.thumbnail((max_side_px, max_side_px), Image.Resampling.LANCZOS)

    out = io.BytesIO()
    img.save(out, format="JPEG", quality=90, optimize=True)  # no exif= argument => none written
    data = out.getvalue()
    return NormalizedImage(
        data=data,
        sha256=hashlib.sha256(data).hexdigest(),
        width=img.width,
        height=img.height,
    )
