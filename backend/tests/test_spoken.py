import pytest

from app.services.tutor.spoken import spoken_to_math
from tests.test_tutor import client  # noqa: F401  (the in-memory app fixture)


@pytest.mark.parametrize(
    ("said", "written"),
    [
        ("five x minus two x equals eight plus seven", "5x - 2x = 8 + 7"),
        ("three x equals fifteen", "3x = 15"),
        ("x equals seven plus or minus square root of twenty five over four", "x = 7 ± sqrt(25) / 4"),
        ("x squared plus five x plus six equals zero", "x^2 + 5x + 6 = 0"),
        ("two hundred and thirty plus four", "230 + 4"),
        ("x equals two point five", "x = 2.5"),
        ("Five X minus 2 X equals 8 plus 7.", "5x - 2x = 8 + 7"),
    ],
)
def test_spoken_lines_become_maths(said, written):
    assert spoken_to_math(said) == written


@pytest.mark.parametrize(
    "said",
    [
        "i think i moved the seven to the wrong side",
        "I don't know",
        "five apples",
        "ok",
        "minus",
        "",
    ],
)
def test_sentences_are_left_alone(said):
    assert spoken_to_math(said) is None


def test_a_spoken_fix_resolves_the_session(client):  # noqa: F811
    s = client.post(
        "/api/session",
        json={"question": "Solve 5x - 7 = 2x + 8", "lines": ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1"]},
    ).json()
    out = client.post(
        f"/api/session/{s['id']}/reply", json={"text": "five x minus two x equals eight plus seven"}
    ).json()
    assert out["status"] == "resolved"
    assert out["messages"][-2]["text"] == "5x - 2x = 8 + 7"  # the student sees what was understood
