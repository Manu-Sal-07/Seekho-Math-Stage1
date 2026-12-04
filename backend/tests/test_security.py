from fastapi.testclient import TestClient

from app.core import security
from app.main import app

client = TestClient(app)


def test_every_response_carries_the_hardening_headers():
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert r.headers["referrer-policy"] == "no-referrer"


def test_too_many_expensive_calls_get_429_with_retry_after(monkeypatch):
    monkeypatch.setattr(security, "LIMITS", [("/api/voice/", "POST", 3, 60)])
    edge = app.middleware_stack
    while edge is not None and not isinstance(edge, security.Edge):
        edge = getattr(edge, "app", None)
    assert edge is not None
    edge.hits.clear()
    codes = [client.post("/api/voice/speak", json={"text": "hi"}).status_code for _ in range(5)]
    assert codes[:3] != [429] * 3 and codes[3:] == [429, 429]
    r = client.post("/api/voice/speak", json={"text": "hi"})
    assert r.headers["retry-after"].isdigit() and "x-frame-options" in r.headers
    edge.hits.clear()


def test_oversize_upload_is_refused_before_it_is_read():
    r = client.post(
        "/api/read", content=b"x", headers={"content-length": str(50 * 1024 * 1024)}
    )
    assert r.status_code == 413


def test_proxy_header_is_ignored_unless_trusted():
    from starlette.requests import Request

    scope = {
        "type": "http",
        "headers": [(b"x-forwarded-for", b"1.2.3.4, 9.9.9.9")],
        "client": ("5.6.7.8", 1),
    }
    req = Request(scope)
    assert security.client_key(req, False) == "5.6.7.8"
    assert security.client_key(req, True) == "9.9.9.9"


def test_old_photos_are_purged_and_new_ones_kept(tmp_path):
    import os, time

    old, new = tmp_path / "a.jpg", tmp_path / "b.jpg"
    old.write_bytes(b"x"); new.write_bytes(b"x")
    os.utime(old, (time.time() - 9 * 86400,) * 2)
    assert security.purge_old_photos(tmp_path, 7) == 1
    assert not old.exists() and new.exists()
