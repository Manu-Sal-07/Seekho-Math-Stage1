import io

import pytest
from PIL import Image

from app.services.image import ImageRejected, normalize_image

MAX = 8 * 1024 * 1024


def _jpeg_with_gps(size=(300, 200)) -> bytes:
    img = Image.new("RGB", size, "white")
    exif = Image.Exif()
    exif[0x010F] = "SecretPhoneMaker"  # Make
    exif[0x8825] = {1: "N", 2: (12.0, 58.0, 0.0), 3: "E", 4: (77.0, 35.0, 0.0)}  # GPS IFD
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def test_exif_and_gps_are_stripped():
    raw = _jpeg_with_gps()
    assert b"SecretPhoneMaker" in raw  # sanity: input really had metadata
    out = normalize_image(raw, max_bytes=MAX)
    assert b"SecretPhoneMaker" not in out.data
    assert len(Image.open(io.BytesIO(out.data)).getexif()) == 0


def test_rotation_from_exif_is_applied():
    img = Image.new("RGB", (400, 100), "white")
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 degrees clockwise to display
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    out = normalize_image(buf.getvalue(), max_bytes=MAX)
    assert (out.width, out.height) == (100, 400)


def test_png_with_transparency_becomes_rgb_jpeg():
    img = Image.new("RGBA", (50, 50), (0, 0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    out = normalize_image(buf.getvalue(), max_bytes=MAX)
    assert out.mime == "image/jpeg"
    assert Image.open(io.BytesIO(out.data)).mode == "RGB"


def test_large_images_are_downscaled():
    buf = io.BytesIO()
    Image.new("RGB", (4000, 3000), "white").save(buf, format="JPEG")
    out = normalize_image(buf.getvalue(), max_bytes=MAX, max_side_px=2048)
    assert max(out.width, out.height) == 2048


def test_same_pixels_same_hash():
    raw = _jpeg_with_gps()
    assert normalize_image(raw, max_bytes=MAX).sha256 == normalize_image(raw, max_bytes=MAX).sha256


@pytest.mark.parametrize(
    "junk", [b"", b"not an image", b"<html><script>alert(1)</script></html>", b"%PDF-1.4 ..."]
)
def test_non_images_rejected(junk):
    with pytest.raises(ImageRejected):
        normalize_image(junk, max_bytes=MAX)


def test_too_big_rejected():
    with pytest.raises(ImageRejected):
        normalize_image(_jpeg_with_gps(), max_bytes=100)


def test_unsupported_format_rejected():
    buf = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buf, format="GIF")
    with pytest.raises(ImageRejected):
        normalize_image(buf.getvalue(), max_bytes=MAX)


def test_decompression_bomb_rejected():
    buf = io.BytesIO()
    Image.new("L", (9000, 9000), 255).save(buf, format="PNG")  # tiny file, 81M pixels
    assert len(buf.getvalue()) < 1_000_000
    with pytest.raises(ImageRejected):
        normalize_image(buf.getvalue(), max_bytes=MAX)
