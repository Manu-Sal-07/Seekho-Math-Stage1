"""The mistake notebook: per anonymous student, grouped, private to that student."""

import uuid

from tests.test_tutor import client  # noqa: F401  (the in-memory app fixture)

Q = "Solve 5x - 7 = 2x + 8"
LINES = ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1", "x = 1/3"]
H = lambda sid: {"X-Student-Id": sid}  # noqa: E731


def _slip(client, sid, fix=True):
    s = client.post("/api/session", json={"question": Q, "lines": LINES}, headers=H(sid)).json()
    if fix:
        s = client.post(f"/api/session/{s['id']}/reply", json={"text": "5x - 2x = 8 + 7"}, headers=H(sid)).json()
    return s


def test_a_fixed_slip_appears_with_the_rule_and_the_corrected_step(client):
    sid = str(uuid.uuid4())
    _slip(client, sid)
    book = client.get("/api/me/mistakes", headers=H(sid)).json()
    assert book["mistakes"] == 1 and book["fixed_alone"] == 1
    g = book["groups"][0]
    assert g["id"] == "SIGN_ON_TRANSPOSE" and g["count"] == 1
    assert "changes its sign" in g["rule"]
    ex = g["examples"][0]
    assert ex["wrote"] == "5x - 2x = 8 - 7" and ex["fixed"] and ex["outcome"] == "alone"
    assert book["checklist"] and g["practice"]


def test_the_corrected_step_is_not_shown_while_the_student_is_still_working(client):
    sid = str(uuid.uuid4())
    _slip(client, sid, fix=False)
    ex = client.get("/api/me/mistakes", headers=H(sid)).json()["groups"][0]["examples"][0]
    assert ex["fixed"] is None and ex["outcome"] == "open"


def test_the_same_mistake_twice_is_one_group_with_a_count(client):
    sid = str(uuid.uuid4())
    _slip(client, sid)
    _slip(client, sid)
    g = client.get("/api/me/mistakes", headers=H(sid)).json()["groups"][0]
    assert g["count"] == 2 and len(g["examples"]) == 2


def test_students_cannot_see_each_other_and_a_bad_id_is_refused(client):
    a, b = str(uuid.uuid4()), str(uuid.uuid4())
    _slip(client, a)
    assert client.get("/api/me/mistakes", headers=H(b)).json()["mistakes"] == 0
    assert client.get("/api/me/mistakes", headers=H("not-an-id")).status_code == 400
    assert client.get("/api/me/mistakes").status_code == 400


def test_a_student_can_delete_their_history(client):
    sid = str(uuid.uuid4())
    _slip(client, sid)
    assert client.delete("/api/me", headers=H(sid)).json()["deleted"] == 1
    assert client.get("/api/me/mistakes", headers=H(sid)).json()["mistakes"] == 0


def test_an_all_correct_page_is_not_a_mistake(client):
    sid = str(uuid.uuid4())
    client.post(
        "/api/session",
        json={"question": Q, "lines": ["5x - 7 = 2x + 8", "5x - 2x = 8 + 7", "3x = 15", "x = 5"]},
        headers=H(sid),
    )
    assert client.get("/api/me/mistakes", headers=H(sid)).json()["mistakes"] == 0
