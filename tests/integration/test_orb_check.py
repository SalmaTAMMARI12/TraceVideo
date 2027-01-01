import cv2
import numpy as np
import pytest

from tracevideo.db import connect, migrate
from tracevideo.orbcheck import MIN_ORB, confirm_images


def scene(seed):
    rng = np.random.default_rng(seed)
    image = np.full((240, 320, 3), 128, dtype=np.uint8)
    for _ in range(60):
        x, y = (int(v) for v in rng.integers(0, 280, 2))
        w, h = (int(v) for v in rng.integers(8, 60, 2))
        color = tuple(int(c) for c in rng.integers(0, 255, 3))
        cv2.rectangle(image, (x, y), (x + w, y + h), color, -1)
    return image


@pytest.fixture
def check(tmp_path):
    """Une image de référence temporaire, annulée à la fin du test."""
    migrate()
    cv2.imwrite(str(tmp_path / "ref.png"), scene(1))
    with connect() as db:
        video_id = db.execute(
            "INSERT INTO videos (title) VALUES ('test orb') RETURNING id"
        ).fetchone()[0]
        db.execute(
            "INSERT INTO frames (video_id, t_ms, path) VALUES (%s, 0, %s)",
            (video_id, str(tmp_path / "ref.png")),
        )

        def run(image):
            cv2.imwrite(str(tmp_path / "q.png"), image)
            candidate = {"video_id": video_id, "offset_ms": 0}
            return confirm_images(db, [(0, tmp_path / "q.png")], candidate)

        yield run
        db.rollback()


def test_copies_are_confirmed(check):
    for image in (
        scene(1),
        cv2.resize(scene(1), (160, 120)),
        cv2.convertScaleAbs(scene(1), alpha=1, beta=40),
        scene(1)[20:220, 30:290],
    ):
        result = check(image)
        assert result["orb"] >= MIN_ORB
        assert not result["mirrored"]


def test_mirrored_copy_is_reported(check):
    assert check(cv2.flip(scene(1), 1))["mirrored"]


def test_other_image_is_rejected(check):
    assert check(scene(2))["orb"] < MIN_ORB
    assert check(np.zeros((240, 320, 3), dtype=np.uint8))["orb"] == 0
