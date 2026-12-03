from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_ok_and_never_leaks_keys(monkeypatch):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    # Only booleans about providers, never key material
    assert set(body["providers_configured"]) == {
        "gemini",
        "anthropic",
        "sarvam",
        "openai_compatible",
    }
    assert all(isinstance(v, bool) for v in body["providers_configured"].values())
    assert "api_key" not in resp.text.lower()


def test_model_ids_come_from_config():
    body = client.get("/api/health").json()
    for role in ("reader_primary", "reader_secondary", "judge", "tutor", "classifier"):
        assert body["models"].get(role), f"missing model id for role {role}"
