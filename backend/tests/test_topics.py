from app.services import topics
from app.services.tutor.policy import TutorState


def st(break_line=None, status="resolved", level=1):
    s = TutorState(break_line=break_line, kind="x")
    s.status, s.level = status, level
    return s


def test_topics_are_recognised_from_the_question_words():
    assert topics.topic_of("Solve x^2 - 5x + 6 = 0") == "Quadratic equations"
    assert topics.topic_of("Find the 10th term of the AP 2, 5, 8") == "Arithmetic progressions"
    assert topics.topic_of("Find sin 30 + cos 60") == "Trigonometry"
    assert topics.topic_of("Solve 5x - 7 = 2x + 8") == "Linear equations"
    assert topics.topic_of("hello") == "Other"


def test_no_verdict_before_three_pages_so_one_bad_day_never_labels_a_student():
    rows = [("Solve x^2 - 4 = 0", st(break_line=2, status="needs_teacher", level=5))]
    (t,) = topics.summarise(rows)
    assert t["status"] == "new" and "2 more" in t["advice"]


def test_verdicts_follow_how_often_the_page_needed_real_help():
    q = "Solve 5x - 7 = 2x + 8"
    strong = [(q, st())] * 3 + [(q, st(2, "resolved", 3))]
    weak = [(q, st(2, "needs_teacher", 5))] * 3 + [(q, st())]
    assert topics.summarise(strong)[0]["status"] == "strong"
    assert topics.summarise(weak)[0]["status"] == "practise"
    mixed = [(q, st())] * 2 + [(q, st(2, "needs_teacher", 5))] * 2
    assert topics.summarise(mixed)[0]["status"] == "building"


def test_weakest_topic_is_listed_first():
    rows = [("Find sin 30", st())] * 3 + [("Solve x^2 = 4", st(2, "needs_teacher", 5))] * 3
    assert [t["topic"] for t in topics.summarise(rows)] == ["Quadratic equations", "Trigonometry"]


def test_a_page_that_could_not_be_checked_counts_for_nothing():
    q = "Solve 5x - 7 = 2x + 8"
    unchecked = st()
    unchecked.kind = "unchecked"
    assert topics.summarise([(q, unchecked)] * 5) == []
