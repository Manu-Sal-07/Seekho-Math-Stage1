"""Voice for students who would rather talk than type: speech-to-text and text-to-speech.

Both are thin server-side proxies to Sarvam (built for Indian languages), so the API key
stays on the server. When no Sarvam key is configured they answer 503 and the web app
falls back to the browser's own speech features. Audio is never stored.
"""

from __future__ import annotations

import base64

import httpx
from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.core.settings import get_settings

router = APIRouter(prefix="/api/voice", tags=["voice"])

BASE = "https://api.sarvam.ai"
MAX_AUDIO_BYTES = 2 * 1024 * 1024  # a few seconds of speech; keeps cost and abuse small
LANGS = {"en": "en-IN", "hi": "hi-IN", "hinglish": "hi-IN"}


def _key() -> str:
    key = get_settings().sarvam_api_key
    if key is None or not key.get_secret_value():
        raise HTTPException(503, "Server voice is not configured; use the browser voice.")
    return key.get_secret_value()


def _mime(content_type: str | None) -> str:
    """Browsers label recordings "audio/webm;codecs=opus"; the speech service wants the bare type."""
    return (content_type or "audio/webm").split(";")[0].strip().lower() or "audio/webm"


def _cfg() -> dict:
    return get_settings().config.get("voice", {})


@router.post("/transcribe")
async def transcribe(file: UploadFile) -> dict:
    key = _key()
    data = await file.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "That recording is too long. Keep it under about 30 seconds.")
    if not data:
        raise HTTPException(422, "No audio received.")
    cfg = _cfg()
    try:
        async with httpx.AsyncClient(timeout=cfg.get("timeout_s", 20)) as client:
            resp = await client.post(
                f"{BASE}/speech-to-text",
                headers={"api-subscription-key": key},
                data={"model": cfg.get("stt_model", "saaras:v4"), "mode": "codemix"},
                files={
                    "file": (file.filename or "audio.webm", data, _mime(file.content_type))
                },
            )
        resp.raise_for_status()
        text = str(resp.json().get("transcript", "")).strip()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Could not understand the recording; please type it.") from None
    return {"text": text[:300]}


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    lang: str = "en"


@router.post("/speak")
async def speak(req: SpeakRequest) -> Response:
    key = _key()
    cfg = _cfg()
    body = {
        "text": req.text,
        "language_code": LANGS.get(req.lang, "en-IN"),
        "model": cfg.get("tts_model", "bulbul:v4-flash"),
        "speaker": cfg.get("speaker", "simran_en_customer"),
    }
    try:
        async with httpx.AsyncClient(timeout=cfg.get("timeout_s", 20)) as client:
            resp = await client.post(
                f"{BASE}/text-to-speech", headers={"api-subscription-key": key}, json=body
            )
        resp.raise_for_status()
        audio = base64.b64decode("".join(resp.json()["audios"]))
    except (httpx.HTTPError, KeyError, ValueError):
        raise HTTPException(502, "Could not make the audio.") from None
    return Response(content=audio, media_type="audio/wav")
