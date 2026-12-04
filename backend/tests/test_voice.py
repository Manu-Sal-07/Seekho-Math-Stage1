import base64

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api import voice
from app.core.settings import get_settings
from app.main import app

client = TestClient(app)


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setattr(get_settings(), "sarvam_api_key", SecretStr("test-key-not-real"))


@pytest.fixture
def no_key(monkeypatch):
    monkeypatch.setattr(get_settings(), "sarvam_api_key", None)


def fake_sarvam(monkeypatch, handler):
    real = httpx.AsyncClient

    def factory(*a, **kw):
        kw["transport"] = httpx.MockTransport(handler)
        return real(*a, **kw)

    monkeypatch.setattr(voice.httpx, "AsyncClient", factory)


def test_without_a_key_voice_says_503_so_the_browser_can_fall_back(no_key):
    assert client.post("/api/voice/speak", json={"text": "hi"}).status_code == 503
    r = client.post("/api/voice/transcribe", files={"file": ("a.webm", b"x", "audio/webm")})
    assert r.status_code == 503


def test_speak_decodes_audio_and_sends_the_key_only_to_sarvam(key, monkeypatch):
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["key"] = str(req.url), req.headers.get("api-subscription-key")
        seen["body"] = req.content.decode()
        return httpx.Response(200, json={"audios": [base64.b64encode(b"RIFFdata").decode()]})

    fake_sarvam(monkeypatch, handler)
    r = client.post("/api/voice/speak", json={"text": "Look at line 2", "lang": "hinglish"})
    assert r.status_code == 200 and r.content == b"RIFFdata"
    assert seen["url"].startswith("https://api.sarvam.ai/") and seen["key"] == "test-key-not-real"
    assert "hi-IN" in seen["body"]
    assert "test-key-not-real" not in r.text


def test_transcribe_returns_text_and_never_the_key(key, monkeypatch):
    fake_sarvam(
        monkeypatch, lambda req: httpx.Response(200, json={"transcript": "mujhe nahi pata"})
    )
    r = client.post("/api/voice/transcribe", files={"file": ("a.webm", b"audio", "audio/webm")})
    assert r.status_code == 200 and r.json() == {"text": "mujhe nahi pata"}


def test_oversize_and_empty_audio_are_rejected_without_calling_the_provider(key, monkeypatch):
    def boom(req):
        raise AssertionError("provider must not be called")

    fake_sarvam(monkeypatch, boom)
    big = b"0" * (voice.MAX_AUDIO_BYTES + 1)
    assert (
        client.post("/api/voice/transcribe", files={"file": ("a", big, "audio/webm")}).status_code
        == 413
    )
    assert (
        client.post("/api/voice/transcribe", files={"file": ("a", b"", "audio/webm")}).status_code
        == 422
    )


def test_provider_failure_is_a_clean_502(key, monkeypatch):
    fake_sarvam(monkeypatch, lambda req: httpx.Response(500, text="secret internal error"))
    r = client.post("/api/voice/speak", json={"text": "hi"})
    assert r.status_code == 502 and "secret" not in r.text


def test_speak_text_length_is_capped(key):
    assert client.post("/api/voice/speak", json={"text": "x" * 501}).status_code == 422


def test_codec_suffix_is_stripped_because_the_provider_rejects_it(key, monkeypatch):
    seen = []

    def handler(req):
        seen.append(req.content)
        return httpx.Response(200, json={"transcript": "ok"})

    fake_sarvam(monkeypatch, handler)
    r = client.post(
        "/api/voice/transcribe", files={"file": ("a.webm", b"audio", "audio/webm;codecs=opus")}
    )
    assert r.status_code == 200
    assert b"audio/webm;codecs" not in seen[0] and b"Content-Type: audio/webm" in seen[0]
