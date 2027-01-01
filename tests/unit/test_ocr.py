import shutil
import subprocess

import cv2
import numpy as np
import pytest

from tracevideo.subtitles import ocr_frames


def has_languages():
    if not shutil.which("tesseract"):
        return False
    out = subprocess.run(
        ["tesseract", "--list-langs"], capture_output=True, text=True, check=False
    ).stdout.split()
    return {"fra", "eng"} <= set(out)


pytestmark = pytest.mark.skipif(
    not has_languages(), reason="tesseract (fra + eng) n'est pas installé"
)


def frame(path, text):
    """Image sombre avec un sous-titre blanc en bas, comme dans une vidéo."""
    image = np.full((360, 640, 3), 60, dtype=np.uint8)
    white = (255, 255, 255)
    cv2.putText(image, text, (60, 320), cv2.FONT_HERSHEY_SIMPLEX, 1, white, 2)
    cv2.imwrite(str(path), image)
    return path


def test_reads_subtitle_burned_into_the_image(tmp_path):
    cues = ocr_frames([(1000, frame(tmp_path / "a.png", "20 people are safe"))])
    assert len(cues) == 1
    assert "20 people are safe" in cues[0]["text"]
    assert (cues[0]["start_ms"], cues[0]["end_ms"]) == (1000, 2000)


def test_same_subtitle_on_several_frames_is_merged(tmp_path):
    first = frame(tmp_path / "a.png", "The road is open")
    second = frame(tmp_path / "b.png", "The school is closed")
    cues = ocr_frames([(0, first), (1000, first), (2000, second)])
    assert [(c["start_ms"], c["end_ms"]) for c in cues] == [(0, 2000), (2000, 3000)]


def test_image_without_text_or_missing(tmp_path):
    empty = frame(tmp_path / "a.png", "")
    assert ocr_frames([(0, empty), (1000, tmp_path / "absente.png")]) == []
