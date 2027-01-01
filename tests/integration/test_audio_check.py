import subprocess

import numpy as np
import pytest

from tracevideo.audio import RATE, fingerprint
from tracevideo.db import connect, migrate
from tracevideo.search import compare_audio, search


def melody(seed, seconds=12):
    rng = np.random.default_rng(seed)
    t = np.arange(RATE // 4) / RATE
    fade = np.hanning(len(t)) ** 0.3
    notes = [
        fade * (0.3 * np.sin(2 * np.pi * f * t) + 0.2 * np.sin(2 * np.pi * g * t))
        for f, g in rng.integers(200, 5000, (seconds * 4, 2))
    ]
    return np.concatenate(notes).astype(np.float32)


@pytest.fixture
def archive():
    """Une référence sonore temporaire, annulée à la fin du test."""
    migrate()
    with connect() as db:
        video_id = db.execute(
            "INSERT INTO videos (title) VALUES ('test audio') RETURNING id"
        ).fetchone()[0]
        with db.cursor() as cur:
            cur.executemany(
                "INSERT INTO audio_fingerprints VALUES (%s,%s,%s)",
                [(h, video_id, t) for h, t in fingerprint(melody(1))],
            )
        yield db, video_id
        db.rollback()


def verdict(archive, signal, start, seconds):
    db, video_id = archive
    prints = fingerprint(signal)
    return compare_audio(db, prints, video_id, start * 1000, seconds * 1000)["verdict"]


@pytest.mark.parametrize("seconds", [3, 5, 8])
def test_original_sound_gives_no_alert(archive, seconds):
    extract = melody(1)[4 * RATE : (4 + seconds) * RATE]
    assert verdict(archive, extract, 4, seconds) == "same"


def test_replaced_or_removed_sound_is_detected(archive):
    assert verdict(archive, melody(2, 5), 4, 5) == "different"
    assert verdict(archive, np.zeros(5 * RATE, dtype=np.float32), 4, 5) == "absent"


def test_silent_reference_is_not_judged(archive):
    assert verdict(archive, melody(2, 5), 60, 5) == "unknown"


def test_m4a_can_be_searched(tmp_path):
    path = tmp_path / "son.m4a"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=440", "-t", "2", path],
        check=True,
    )
    assert "candidates" in search(path)
