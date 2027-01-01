"""Confirmation d'un candidat par les points-clés ORB."""

from tracevideo.visual import orb_inliers

# Mesuré sur 18 vidéos réelles : deux vidéos différentes ne dépassent pas 19 points.
MIN_ORB = 25


def confirm_images(db, frames, candidate):
    """Compare 3 images de la requête (début, milieu, fin) au passage retrouvé.

    Retourne {"orb": meilleur nombre de points, "mirrored": image inversée ?}.
    """
    normal, mirrored = 0, 0
    for i in sorted({0, len(frames) // 2, len(frames) - 1}):
        t_ms, path = frames[i]
        row = db.execute(
            "SELECT path FROM frames WHERE video_id=%s ORDER BY abs(t_ms - %s) LIMIT 1",
            (candidate["video_id"], t_ms + candidate["offset_ms"]),
        ).fetchone()
        if row:
            normal = max(normal, orb_inliers(path, row[0]))
            mirrored = max(mirrored, orb_inliers(path, row[0], mirror=True))
    return {
        "orb": max(normal, mirrored),
        "mirrored": normal < MIN_ORB <= mirrored,
    }