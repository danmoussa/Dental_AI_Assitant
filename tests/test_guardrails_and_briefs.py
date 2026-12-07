import pytest
from pydantic import ValidationError

from chairside.briefs import MAX_WORDS, DentistBrief
from chairside.guardrails import asks_for_diagnosis, redact_phi


@pytest.mark.parametrize(
    "text, kind",
    [
        ("call her at (312) 555-0199", "phone"),
        ("email jane.doe@example.com", "email"),
        ("SSN 123-45-6789", "ssn"),
        ("DOB: 04/12/1980", "date_of_birth"),
        ("patient John Smith is here", "name"),
    ],
)
def test_identifiers_are_removed(text, kind):
    result = redact_phi(text)
    assert kind in result.found
    assert "REDACTED" in result.text


def test_chart_numbers_survive_redaction():
    assert redact_phi("chart C-10442 needs a recall").text == "chart C-10442 needs a recall"


@pytest.mark.parametrize(
    "text",
    ["Is it an abscess?", "Can you diagnose this?", "what dose of amoxicillin should we give"],
)
def test_diagnosis_requests_are_flagged(text):
    assert asks_for_diagnosis(text)


def test_normal_questions_are_not_flagged():
    assert not asks_for_diagnosis("What is our autoclave log process?")


def test_brief_strips_names_and_caps_length():
    long = "patient Mary Jones " + " ".join(["detail"] * 80)
    brief = DentistBrief.build(long, "Proceed or reschedule?", "today", "C-1")
    assert "Mary" not in brief.situation
    assert "name" in brief.redactions
    assert brief.word_count() <= MAX_WORDS + 2  # +2 for the "..." marker and rounding


def test_brief_rejects_a_name_as_chart_number():
    with pytest.raises(ValidationError):
        DentistBrief.build("x", "y", "now", "Mary Jones")


def test_brief_markdown_has_three_lines():
    md = DentistBrief.build("Crown came off", "See today?", "this_week").to_markdown()
    assert md.count("\n") == 2 and "This week" in md
