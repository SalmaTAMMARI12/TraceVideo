import pytest

from tracevideo.verify import check_context, compare_text, extract_context


def test_english_context():
    video = {"location": "Valence, Espagne", "event_date": "2022-10-14"}
    alerts = check_context("Floods in Morocco, March 2026.", video)
    assert {a["type"] for a in alerts} == {"chronology", "location"}
    assert check_context("Floods in Valencia, Spain.", video) == []


def test_may_as_verb():
    assert extract_context("It may rain in 2026")["month"] is None


@pytest.mark.parametrize(
    ("original", "suspect"),
    [
        ("I don't feel sick", "I do feel sick"),
        ("It isn’t dangerous", "It is dangerous"),
        ("We can't go back", "We can go back"),
        ("You cannot enter", "You can enter"),
        ("Nunca tuve miedo", "Tuve miedo"),
    ],
)
def test_negation_removed(original, suspect):
    assert [a["type"] for a in compare_text(original, suspect)] == ["negation"]


@pytest.mark.parametrize(
    ("original", "suspect"),
    [
        ("I don't feel sick", "I do not feel sick"),
        ("We can't go back", "We cannot go back"),
        ("It won't rain", "It will not rain"),
    ],
)
def test_same_negation_written_differently(original, suspect):
    assert compare_text(original, suspect) == []