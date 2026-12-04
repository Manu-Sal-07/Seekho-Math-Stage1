"""The response contract, with real failures seen in conversations."""

from app.services.tutor.contract import violations

DRAFT = "Let's test it with simple numbers. Pick a value for n and put it in both lines."


def ok(msg, **kw):
    return violations(msg, draft=kw.pop("draft", DRAFT), **kw) == []


def test_a_plain_reword_passes():
    assert ok("Let's check it with easy numbers: try a value for n in both lines.")


def test_invented_numbers_and_equations_are_caught():
    bad = violations("Try simple numbers like x + 2 = 5 to see what happens.", draft=DRAFT)
    assert any("numbers" in b for b in bad) and any("equation" in b for b in bad)


def test_numbers_from_the_draft_or_the_student_are_fine():
    assert ok("Put n = 1 in both lines.", draft="Put n = 1 in both lines.")
    assert ok("Try your 7 again.", student_text="I used 7")


def test_praising_a_wrong_idea_is_caught():
    assert violations("Great choice! Now look again.", draft=DRAFT)
    assert violations("Great catch, you understand it now.", draft=DRAFT)


def test_a_verdict_word_already_in_the_draft_is_allowed():
    d = "Here is that one step done correctly: x = 7. Compare it with your line."
    assert ok("Here is that step done correctly: x = 7. Compare it with your line.", draft=d)


def test_resolve_may_praise():
    assert violations("Well done, that is correct!", draft="Yes.", action="resolve") == []


def test_pet_names_emoji_and_length_are_caught():
    assert violations("Take another look, dear.", draft=DRAFT)
    assert violations("Take another look 😊", draft=DRAFT)
    assert violations("a. " * 40, draft=DRAFT)


def test_language_must_match():
    assert violations("यह देखिए।", draft=DRAFT, lang="en")
    assert violations("Dekhiye", draft="नमस्ते", lang="hi")
    assert violations("फिर से देखिए।", draft="नमस्ते", lang="hi") == []


def test_one_question_at_most():
    assert violations("Which rule? Why? What next?", draft="Which rule did you use?")


class SeqRouter:
    """Answers with each message in turn, like a model that fixes itself on the retry."""

    def __init__(self, *messages):
        self.messages, self.prompts = list(messages), []

    def candidates(self, role):
        return [object()]

    def generate_json(self, role, **kw):
        from app.providers.base import Candidate
        from app.services.tutor import wording

        self.prompts.append(kw["prompt"])
        return wording.TutorText(message=self.messages.pop(0)), Candidate("gemini", "fake")


def _render(router):
    from app.services.tutor import wording
    from app.services.tutor.policy import Move

    return wording.render(
        router, Move("hint", 3), break_line=2, prev_line=1, kind="not_equivalent",
        misconception=None, correct_step=None, secrets=["3x=15"],
    )  # fmt: skip


def test_a_message_that_breaks_the_contract_is_retried_once_with_the_reason():
    r = SeqRouter("Great choice! Try x + 2 = 5.", "Let's test it with easy numbers for line 2.")
    text, source = _render(r)
    assert source.endswith("+retry") and text.startswith("Let's test")
    assert "broke these rules" in r.prompts[1]


def test_two_bad_messages_fall_back_to_the_template():
    text, source = _render(SeqRouter("Great choice!", "Perfect, well done!"))
    assert source == "template" and "Perfect" not in text


def test_exactly_inside_a_sentence_is_not_a_verdict():
    assert violations("Write down exactly what you did.", draft="Write down what you did.") == []
    assert violations("Exactly! Now look again.", draft="Look again.")


def test_hindi_pet_names_and_romanised_hindi_are_caught_for_english_students():
    from app.services.tutor.contract import violations

    kw = dict(draft="Look at line 2.", student_text="i am not sure", lang="en", action="hint", line_numbers=[2])
    assert violations("Koi baat nahi, beta! Look at line 2.", **kw)
    assert violations("Look at line 2, yaar.", **kw)
    assert not violations("Look at line 2 and tell me what changed.", **kw)
