import pytest

from tracevideo.verify import compare_cues, compare_text


def kinds(original, suspect):
    return [a["type"] for a in compare_text(original, suspect)]


@pytest.mark.parametrize(
    ("original", "suspect"),
    [
        ("I was at the hospital yesterday", "I was at the school yesterday"),
        ("Il était à l'hôpital hier", "Il était à l'école hier"),
        ("Estaba en el hospital ayer", "Estaba en la escuela ayer"),
        ("I was twenty years old", "I was sixty years old"),
        ("This is legal in the country", "This is illegal in the country"),
        ("They left before the storm", "They left after the storm"),
        ("The flood happened in Houston", "The flood happened in Dallas"),
        ("He bought a car last week", "He bought a house last week"),
        ("My son is at home", "My daughter is at home"),
    ],
)
def test_important_word_replaced(original, suspect):
    assert kinds(original, suspect) == ["word"]


@pytest.mark.parametrize(
    ("original", "suspect"),
    [
        ("I'm going to go home now", "I'm gonna go home now"),
        ("So, um, I was really sick", "I was sick"),
        ("He was at the hospital", "He was at the hospitals"),
        ("Hello, everyone! Welcome.", "hello everyone welcome"),
        ("C'est très bien, donc on y va", "C'est bien, on y va"),
        ("The river flooded the old town", "The river flooded the town"),
    ],
)
def test_harmless_differences(original, suspect):
    assert kinds(original, suspect) == []


def test_known_changes_are_not_reported_twice():
    assert kinds("Nous étions 20 à Rabat", "Nous étions 200 à Rabat") == ["numeric"]
    assert kinds("Cela s'est passé à Rabat", "Cela s'est passé à Paris") == ["location"]


def test_word_check_can_be_disabled():
    ref = [{"start_ms": 0, "end_ms": 3000, "text": "I was at the hospital yesterday"}]
    bad = [{"start_ms": 0, "end_ms": 3000, "text": "I was at the school yesterday"}]
    assert [a["type"] for a in compare_cues(ref, bad)] == ["word"]
    assert compare_cues(ref, bad, check_words=False) == []
