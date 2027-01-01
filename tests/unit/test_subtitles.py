import pytest

from tracevideo.subtitles import parse_subtitles


def test_srt_and_vtt():
    srt = "1\n00:00:01,000 --> 00:00:02,500\n<i>Bonjour</i>\n"
    vtt = "WEBVTT\n\n00:03.000 --> 00:04.000\nSalut\n"
    assert parse_subtitles(srt) == [
        {"start_ms": 1000, "end_ms": 2500, "text": "Bonjour"}
    ]
    assert parse_subtitles(vtt)[0]["start_ms"] == 3000


@pytest.mark.parametrize(
    "line", ["abc --> def", "00:00:01,000 -->", "--> 00:00:02,000", "-->"]
)
def test_unreadable_time_is_ignored(line):
    good = "2\n00:00:03,000 --> 00:00:04,000\nBonsoir\n"
    cues = parse_subtitles(f"1\n{line}\nBonjour\n\n{good}")
    assert [c["text"] for c in cues] == ["Bonsoir"]


def test_time_without_milliseconds():
    cue = parse_subtitles("1\n00:00:01 --> 00:00:03\nBonjour\n")[0]
    assert (cue["start_ms"], cue["end_ms"]) == (1000, 3000)


def test_empty_file():
    assert parse_subtitles("") == []