"""Shared doubts: only the question travels; friends' work stays private; codes expire."""

import uuid
from datetime import UTC, datetime, timedelta

from app.db.models import Doubt
from app.db.session import get_db
from tests.test_tutor import client  # noqa: F401

Q = "Solve 5x - 7 = 2x + 8"
GOOD = ["5x - 7 = 2x + 8", "5x - 2x = 8 + 7", "3x = 15", "x = 5"]
BAD = ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1", "x = 1/3"]
H = lambda sid: {"X-Student-Id": sid}  # noqa: E731


def _share(client, owner):  # noqa: F811
    r = client.post("/api/doubts", json={"question": Q}, headers=H(owner))
    assert r.status_code == 200, r.text
    return r.json()["code"]


def test_a_friend_opens_the_doubt_and_the_owner_sees_how_it_went_but_not_the_work(client):  # noqa: F811
    owner, friend = str(uuid.uuid4()), str(uuid.uuid4())
    code = _share(client, owner)
    seen = client.get(f"/api/doubts/{code}", headers=H(friend)).json()
    assert seen["question"] == Q and seen["mine"] is False

    s = client.post(
        "/api/session", json={"question": Q, "lines": GOOD, "doubt_code": code}, headers=H(friend)
    )
    assert s.status_code == 200
    mine = client.get("/api/doubts/mine", headers=H(owner)).json()
    assert mine[0]["friends"] == 1
    attempt = mine[0]["attempts"][0]
    assert attempt["who"] == "Friend 1" and attempt["outcome"] in {"clean", "alone", "hints"}
    assert "x = 5" not in str(mine) and friend not in str(mine)  # no working, no identity


def test_a_friend_who_slips_is_counted_without_exposing_the_slip(client):  # noqa: F811
    owner, f1, f2 = (str(uuid.uuid4()) for _ in range(3))
    code = _share(client, owner)
    for f, lines in ((f1, BAD), (f2, GOOD)):
        client.post(
            "/api/session", json={"question": Q, "lines": lines, "doubt_code": code}, headers=H(f)
        )
    mine = client.get("/api/doubts/mine", headers=H(owner)).json()[0]
    assert mine["friends"] == 2
    assert {a["who"] for a in mine["attempts"]} == {"Friend 1", "Friend 2"}
    assert "5x - 2x = 8 - 7" not in str(mine)


def test_only_the_owner_can_delete_and_deleting_closes_the_code(client):  # noqa: F811
    owner, other = str(uuid.uuid4()), str(uuid.uuid4())
    code = _share(client, owner)
    assert client.delete(f"/api/doubts/{code}", headers=H(other)).status_code == 404
    assert client.delete(f"/api/doubts/{code}", headers=H(owner)).status_code == 200
    assert client.get(f"/api/doubts/{code}", headers=H(other)).status_code == 404


def test_expired_and_unknown_codes_are_not_found(client):  # noqa: F811
    owner = str(uuid.uuid4())
    code = _share(client, owner)
    db = next(client.app.dependency_overrides.get(get_db, get_db)())
    d = db.query(Doubt).filter_by(code=code).one()
    d.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    assert client.get(f"/api/doubts/{code}", headers=H(owner)).status_code == 404
    assert client.get("/api/doubts/ZZZZZZZZ", headers=H(owner)).status_code == 404
    assert client.get("/api/doubts/%3Cscript%3E", headers=H(owner)).status_code == 404


def test_only_a_real_maths_question_without_links_can_be_shared(client):  # noqa: F811
    me = str(uuid.uuid4())
    for bad in ("hello", "see https://evil.example 2+2", "x" * 500, "no numbers here at all"):
        assert client.post("/api/doubts", json={"question": bad}, headers=H(me)).status_code in (422,)
    assert client.post("/api/doubts", json={"question": Q}).status_code == 400


def test_an_unknown_doubt_code_on_a_session_is_ignored(client):  # noqa: F811
    me = str(uuid.uuid4())
    r = client.post("/api/session", json={"question": Q, "lines": GOOD, "doubt_code": "NOPE1234"}, headers=H(me))
    assert r.status_code == 200


def test_an_unreadable_attempt_is_not_reported_as_solved(client):  # noqa: F811
    owner, friend = str(uuid.uuid4()), str(uuid.uuid4())
    code = _share(client, owner)
    client.post(
        "/api/session",
        json={"question": Q, "lines": ["!!! ???"], "doubt_code": code},
        headers=H(friend),
    )
    a = client.get("/api/doubts/mine", headers=H(owner)).json()[0]["attempts"][0]
    assert a["outcome"] == "open" and "could not be checked" in a["label"]
