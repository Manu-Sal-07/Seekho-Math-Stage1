"""One student, several devices: link by code, carry on a session, never see someone else's."""

import uuid

from app.core.settings import get_settings
from tests.test_tutor import client  # noqa: F401  (the in-memory app fixture)

Q = "Solve 5x - 7 = 2x + 8"
LINES = ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1", "x = 1/3"]
SHA = "a" * 64
H = lambda sid: {"X-Student-Id": sid}  # noqa: E731


def _phone_session(client, phone):  # noqa: F811
    return client.post(
        "/api/session",
        json={"question": Q, "lines": LINES, "photo_sha": SHA, "boxes": [[0, 0, 100, 900]] * 4},
        headers=H(phone),
    ).json()


def _link(client, phone, laptop):  # noqa: F811
    code = client.post("/api/me/link", headers=H(phone)).json()["code"]
    return client.post("/api/me/link/redeem", json={"code": code}, headers=H(laptop))


def test_a_session_carries_its_page_and_boxes_so_another_device_can_open_it(client):  # noqa: F811
    phone = str(uuid.uuid4())
    s = _phone_session(client, phone)
    again = client.get(f"/api/session/{s['id']}", headers=H(phone)).json()
    assert again["photo_sha"] == SHA and again["lines"] == LINES and len(again["boxes"]) == 4
    assert again["question"] == Q


def test_the_laptop_joins_the_phone_with_a_code_and_carries_on_the_same_chat(client):  # noqa: F811
    phone, laptop = str(uuid.uuid4()), str(uuid.uuid4())
    s = _phone_session(client, phone)
    r = _link(client, phone, laptop)
    assert r.status_code == 200 and r.json()["student_id"] == phone
    # the laptop now speaks as the phone's student and replies in the same session
    out = client.post(f"/api/session/{s['id']}/reply", json={"text": "5x - 2x = 8 + 7"}, headers=H(phone)).json()
    assert out["status"] == "resolved"
    assert client.get("/api/me/sessions", headers=H(phone)).json()[0]["id"] == s["id"]


def test_a_code_works_once_and_a_wrong_code_does_not(client):  # noqa: F811
    phone, laptop = str(uuid.uuid4()), str(uuid.uuid4())
    code = client.post("/api/me/link", headers=H(phone)).json()["code"]
    assert client.post("/api/me/link/redeem", json={"code": code}, headers=H(laptop)).status_code == 200
    assert client.post("/api/me/link/redeem", json={"code": code}, headers=H(laptop)).status_code == 404
    assert client.post("/api/me/link/redeem", json={"code": "000000"}).status_code == 404


def test_wrong_codes_are_throttled(client):  # noqa: F811
    from app.api import me

    me._FAILS.clear()
    codes = [client.post("/api/me/link/redeem", json={"code": f"99999{i}"}).status_code for i in range(7)]
    assert codes[:5] == [404] * 5 and codes[5:] == [429, 429]
    me._FAILS.clear()


def test_the_laptops_own_earlier_pages_move_across_when_it_joins(client):  # noqa: F811
    phone, laptop = str(uuid.uuid4()), str(uuid.uuid4())
    mine = client.post("/api/session", json={"question": Q, "lines": LINES}, headers=H(laptop)).json()
    _link(client, phone, laptop)
    ids = [x["id"] for x in client.get("/api/me/sessions", headers=H(phone)).json()]
    assert mine["id"] in ids


def test_someone_elses_session_and_photo_are_not_reachable(client):  # noqa: F811
    phone, stranger = str(uuid.uuid4()), str(uuid.uuid4())
    s = _phone_session(client, phone)
    assert client.get(f"/api/session/{s['id']}", headers=H(stranger)).status_code == 404
    assert client.get(f"/api/session/{s['id']}").status_code == 404
    reply = client.post(f"/api/session/{s['id']}/reply", json={"text": "hi"}, headers=H(stranger))
    assert reply.status_code == 404
    assert client.get(f"/api/me/photo/{SHA}", headers=H(stranger)).status_code == 404


def test_the_owner_gets_the_photo_and_deleting_history_removes_it(client):  # noqa: F811
    phone = str(uuid.uuid4())
    folder = get_settings().storage_path / "photos"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{SHA}.jpg").write_bytes(b"\xff\xd8fake")
    try:
        _phone_session(client, phone)
        got = client.get(f"/api/me/photo/{SHA}", headers=H(phone))
        assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg"
        client.delete("/api/me", headers=H(phone))
        assert not (folder / f"{SHA}.jpg").exists()
    finally:
        (folder / f"{SHA}.jpg").unlink(missing_ok=True)
