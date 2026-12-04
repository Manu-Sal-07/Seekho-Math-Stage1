from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter, HTTPException, UploadFile

from app.core.settings import get_settings
from app.providers.router import ModelRouter
from app.services.image import ImageRejected, normalize_image
from app.services.reader import Reader, ReaderUnavailable
from app.services.reader_schema import ReadResponse

router = APIRouter(prefix="/api", tags=["read"])


@lru_cache
def get_reader() -> Reader:
    settings = get_settings()
    return Reader(settings, ModelRouter(settings))


def _keep_photo(settings, image) -> None:
    """The cleaned JPEG (no EXIF), so the same page can be opened on another device."""
    folder = settings.storage_path / "photos"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{image.sha256}.jpg"
    if not path.exists():
        path.write_bytes(image.data)


@router.post("/read", response_model=ReadResponse)
async def read_photo(file: UploadFile) -> ReadResponse:
    """Transcribe a photo of question + working. Stateless in P1 (sessions arrive in P3)."""
    settings = get_settings()
    max_mb = settings.config["limits"]["max_upload_mb"]
    raw = await file.read(max_mb * 1024 * 1024 + 1)  # never buffer more than the cap
    try:
        image = normalize_image(
            raw,
            max_bytes=max_mb * 1024 * 1024,
            max_side_px=settings.config["limits"]["max_image_side_px"],
        )
    except ImageRejected as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _keep_photo(settings, image)
    try:
        return await get_reader().read(image)
    except ReaderUnavailable as exc:
        # 503 tells the UI to fall back to typing the lines in by hand.
        raise HTTPException(
            status_code=503,
            detail="We couldn't read the photo right now. You can type your lines in instead.",
        ) from exc
