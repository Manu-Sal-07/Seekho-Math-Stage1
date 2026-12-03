"""Reader + router behaviour with fake providers (no network, no API quota)."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api import read as read_api
from app.core.settings import Settings, load_yaml_config
from app.main import app
from app.providers.base import ProviderError
from app.providers.router import AllProvidersFailed, ModelRouter
from app.services.image import normalize_image
from app.services.reader import Reader, ReaderUnavailable
from app.services.reader_schema import ReadLine, ReadResult

ALL_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "qwen2.5-vl-72b-instruct",
]


def _res(*exprs) -> ReadResult:
    return ReadResult(
        question_text="Solve",
        lines=[
            ReadLine(line_no=i + 1, latex=e, plain_expr=e, confidence=0.9)
            for i, e in enumerate(exprs)
        ],
    )


class FakeProvider:
    """Returns canned results per model id; a value that is an Exception is raised."""

    def __init__(self, by_model: dict):
        self.by_model = by_model
        self.calls: list[str] = []

    def generate_json(self, *, model, schema, **kw):
        self.calls.append(model)
        out = self.by_model[model]
        if isinstance(out, Exception):
            raise out
        return out


@pytest.fixture
def settings(tmp_path):
    s = Settings(storage_dir=tmp_path)
    s.config = load_yaml_config()
    return s


@pytest.fixture
def image():
    buf = io.BytesIO()
    Image.new("RGB", (200, 100), "white").save(buf, format="JPEG")
    return normalize_image(buf.getvalue(), max_bytes=8_000_000)


def make_reader(settings, gemini, compat):
    router = ModelRouter(settings, providers={"gemini": gemini, "openai_compatible": compat})
    return Reader(settings, router), router


async def test_two_independent_readers_agree(settings, image):
    gem = FakeProvider({"gemini-3.8-flash": _res("2x = 18", "x = 8")})
    qwen = FakeProvider({"qwen2.5-vl-72b-instruct": _res("2x = 18", "x = 8")})
    reader, _ = make_reader(settings, gem, qwen)
    resp = await reader.read(image)
    assert [ln.status for ln in resp.lines] == ["agreed", "agreed"]
    assert resp.readers.primary == "gemini:gemini-3.8-flash"
    assert resp.readers.secondary == "openai_compatible:qwen2.5-vl-72b-instruct"


async def test_over_correction_by_one_reader_is_surfaced(settings, image):
    gem = FakeProvider(
        {"gemini-3.8-flash": _res("x^2 + 6x + 9 = 0")}
    )  # "fixed" the student's x^2+9
    qwen = FakeProvider({"qwen2.5-vl-72b-instruct": _res("x^2 + 9 = 0")})
    reader, _ = make_reader(settings, gem, qwen)
    resp = await reader.read(image)
    assert resp.lines[0].status == "disputed" and resp.lines[0].needs_confirmation
    assert resp.lines[0].alt_plain_expr == "x^2 + 9 = 0"


async def test_secondary_that_would_reuse_primary_model_is_skipped(settings, image):
    gem = FakeProvider({"gemini-3.8-flash": _res("x=1"), "gemini-3.6-flash": _res("x=1")})
    # No openai_compatible provider: secondary falls to gemini-3.6-flash, a different model.
    router = ModelRouter(settings, providers={"gemini": gem})
    resp = await Reader(settings, router).read(image)
    assert resp.readers.secondary == "gemini:gemini-3.6-flash"


async def test_falls_back_when_primary_model_errors(settings, image):
    gem = FakeProvider({
        "gemini-3.8-flash": ProviderError("quota"),
        "gemini-3.7-flash": _res("x=1"),
        "gemini-3.5-flash-lite": _res("x=1"),
        "gemini-3.6-flash": _res("x=1"),
    })  # fmt: skip
    router = ModelRouter(settings, providers={"gemini": gem})
    resp = await Reader(settings, router).read(image)
    assert resp.readers.primary == "gemini:gemini-3.7-flash"
    assert resp.lines[0].status == "agreed"


async def test_secondary_failure_degrades_to_single_reader(settings, image):
    gem = FakeProvider({"gemini-3.8-flash": _res("x=1")})
    qwen = FakeProvider(
        {"qwen2.5-vl-72b-instruct": ProviderError("down"), "gemini-3.6-flash": ProviderError("x")}
    )
    reader, _ = make_reader(settings, gem, qwen)
    resp = await reader.read(image)
    assert resp.lines[0].status == "single_reader"
    assert resp.readers.secondary is None
    assert any("Second reader unavailable" in n for n in resp.readers.notes)


async def test_everything_down_raises_reader_unavailable(settings, image):
    boom = FakeProvider({m: ProviderError("down") for m in ALL_MODELS})
    reader, _ = make_reader(settings, boom, boom)
    with pytest.raises(ReaderUnavailable):
        await reader.read(image)


async def test_second_read_of_same_photo_is_served_from_cache(settings, image):
    gem = FakeProvider({"gemini-3.8-flash": _res("x=1")})
    qwen = FakeProvider({"qwen2.5-vl-72b-instruct": _res("x=1")})
    reader, _ = make_reader(settings, gem, qwen)
    first = await reader.read(image)
    second = await reader.read(image)
    assert not first.cached and second.cached
    assert gem.calls == ["gemini-3.8-flash"]  # no second model call


def test_circuit_breaker_skips_a_provider_after_repeated_failures(settings):
    gem = FakeProvider(
        {
            m: ProviderError("429")
            for m in [
                "gemini-3.8-flash",
                "gemini-3.7-flash",
                "gemini-3.6-flash",
                "gemini-3.5-flash-lite",
            ]
        }
    )
    router = ModelRouter(settings, providers={"gemini": gem})
    for _ in range(3):
        with pytest.raises(AllProvidersFailed):
            router.generate_json("reader_primary", prompt="p", schema=ReadResult)
    calls_before = len(gem.calls)
    with pytest.raises(AllProvidersFailed):
        router.generate_json("reader_primary", prompt="p", schema=ReadResult)
    assert len(gem.calls) == calls_before  # circuit open: not even tried


def test_offline_fallbacks_are_not_treated_as_models(settings):
    router = ModelRouter(settings, providers={"gemini": FakeProvider({})})
    labels = [c.label for c in router.candidates("tutor")]
    assert all(not label.startswith(("template", "heuristic")) for label in labels)


# ---- HTTP endpoint ---------------------------------------------------------


def _jpeg_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (120, 80), "white").save(buf, format="JPEG")
    return buf.getvalue()


def test_read_endpoint_happy_path(settings, monkeypatch):
    gem = FakeProvider({"gemini-3.8-flash": _res("x=1")})
    qwen = FakeProvider({"qwen2.5-vl-72b-instruct": _res("x=1")})
    reader, _ = make_reader(settings, gem, qwen)
    monkeypatch.setattr(read_api, "get_reader", lambda: reader)
    r = TestClient(app).post("/api/read", files={"file": ("p.jpg", _jpeg_bytes(), "image/jpeg")})
    assert r.status_code == 200
    body = r.json()
    assert body["lines"][0]["status"] == "agreed"
    assert "api_key" not in r.text.lower()


def test_read_endpoint_rejects_non_image(monkeypatch):
    r = TestClient(app).post("/api/read", files={"file": ("x.jpg", b"<script>", "image/jpeg")})
    assert r.status_code == 422


def test_read_endpoint_503_when_no_reader_works(settings, monkeypatch):
    boom = FakeProvider({m: ProviderError("down") for m in ALL_MODELS})
    reader, _ = make_reader(settings, boom, boom)
    monkeypatch.setattr(read_api, "get_reader", lambda: reader)
    r = TestClient(app).post("/api/read", files={"file": ("p.jpg", _jpeg_bytes(), "image/jpeg")})
    assert r.status_code == 503
    assert "type your lines" in r.json()["detail"]


def test_transient_errors_are_retried_on_the_same_model_before_failing_over(settings, monkeypatch):
    monkeypatch.setattr("app.providers.router.time.sleep", lambda s: None)
    calls = {"n": 0}

    class Flaky:
        def generate_json(self, *, model, schema, **kw):
            calls["n"] += 1
            if calls["n"] < 2:
                raise ProviderError("503 high demand", transient=True)
            return _res("x=1")

    router = ModelRouter(settings, providers={"gemini": Flaky()})
    _, used = router.generate_json("reader_primary", prompt="p", schema=ReadResult)
    assert used.id == "gemini-3.8-flash"  # recovered on the primary, no failover
    assert calls["n"] == 2


def test_hard_errors_fail_over_immediately_without_retrying(settings, monkeypatch):
    sleeps = []
    monkeypatch.setattr("app.providers.router.time.sleep", sleeps.append)
    gem = FakeProvider(
        {"gemini-3.8-flash": ProviderError("404 gone"), "gemini-3.7-flash": _res("x=1")}
    )
    router = ModelRouter(settings, providers={"gemini": gem})
    _, used = router.generate_json("reader_primary", prompt="p", schema=ReadResult)
    assert used.id == "gemini-3.7-flash"
    assert gem.calls == ["gemini-3.8-flash", "gemini-3.7-flash"] and sleeps == []


async def test_both_roles_landing_on_one_model_is_not_counted_as_independent(settings, image):
    # Primary's first choices are down, so it fails over to 3.6, the same model the secondary uses.
    gem = FakeProvider(
        {
            "gemini-3.8-flash": ProviderError("503"),
            "gemini-3.7-flash": ProviderError("503"),
            "gemini-3.6-flash": _res("x^2 + 9 = 0"),
        }
    )
    router = ModelRouter(settings, providers={"gemini": gem})
    resp = await Reader(settings, router).read(image)
    assert resp.readers.secondary is None
    assert resp.lines[0].status == "single_reader"
    assert any("no independent check" in n for n in resp.readers.notes)
