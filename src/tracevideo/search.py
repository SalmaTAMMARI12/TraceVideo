"""Phase 7 : recherche par image, audio ou vidéo dans l'archive indexée."""

import argparse
import json
import tempfile
from collections import Counter
from pathlib import Path

from tracevideo import audio, clip, visual
from tracevideo.align import align, fuse
from tracevideo.db import connect
from tracevideo.index import to_vector
from tracevideo.media import probe
from tracevideo.orbcheck import MIN_ORB, confirm_images
from tracevideo.preprocess import extract_audio, extract_frames

# Seuils de départ : à calibrer avec tracevideo.evaluate sur VOS données.
MIN_AUDIO = 0.05
MIN_AUDIO_VOTES = 8
# Son du passage retrouvé (voir compare_audio). Valeurs mesurées sur des extraits
# de 1 à 8 s : un son étranger partage au plus 1 ou 2 empreintes avec la source.
MIN_REFERENCE_PRINTS = 40
MIN_SHARED_PRINTS = 3
MIN_SHARED_AUDIO = 0.02

CFT_SQL = """
SELECT f.video_id, f.t_ms,
       0.4 * (1 - (h.vec <=> %(hsv)s::vector))
     + 0.3 * (1 - (l.vec <=> %(lbp)s::vector))
     + 0.3 * (1 - (g.vec <=> %(hog)s::vector)) AS score,
       f.path
FROM frames f
JOIN image_features h ON h.frame_id = f.id AND h.kind = 'hsv'
JOIN image_features l ON l.frame_id = f.id AND l.kind = 'lbp'
JOIN image_features g ON g.frame_id = f.id AND g.kind = 'hog'
ORDER BY score DESC LIMIT %(k)s
"""

ONE_SQL = """
SELECT f.video_id, f.t_ms, 1 - (x.vec <=> %(vec)s::vector) AS score, f.path
FROM frames f
JOIN image_features x ON x.frame_id = f.id AND x.kind = %(kind)s
ORDER BY score DESC LIMIT %(k)s
"""


def nearest_frames(db, image_path, method="cft", k=20):
    if method == "clip":
        d = {"clip": to_vector(clip.embed(image_path))}
    else:
        d = {k: to_vector(v) for k, v in visual.describe(image_path).items()}
    if method == "cft":
        return db.execute(CFT_SQL, {**d, "k": k}).fetchall()
    params = {"vec": d[method], "kind": method, "k": k}
    return db.execute(ONE_SQL, params).fetchall()


def search_frames(db, frames, method="cft"):
    hits = []
    for t_ms, path in frames:
        for video_id, ref_t, score, _ in nearest_frames(db, path, method):
            hits.append((t_ms, video_id, ref_t, float(score)))
    return align(hits, len(frames))[:5]


def count_votes(db, prints, video_id=None):
    """Empreintes communes : {video_id: (votes au meilleur décalage, décalage)}."""
    wanted = {}
    for h, t in prints:
        wanted.setdefault(h, []).append(t)
    votes = Counter()
    rows = db.execute(
        "SELECT hash, video_id, t_ms FROM audio_fingerprints "
        "WHERE hash = ANY(%s) AND (%s::int IS NULL OR video_id = %s)",
        (list(wanted), video_id, video_id),
    )
    for h, found_id, ref_t in rows:
        for query_t in wanted[h]:
            votes[(found_id, round((ref_t - query_t) / 200))] += 1
    best = {}
    for (found_id, slot), count in votes.items():
        if count > best.get(found_id, (0, 0))[0]:
            best[found_id] = (count, slot * 200)
    return best


def search_audio(db, prints):
    if not prints:
        return []
    length = max(t for _, t in prints)
    results = [
        {
            "video_id": video_id,
            "score": round(min(count / len(prints), 1.0), 4),
            "votes": count,
            "offset_ms": offset,
            "ref_start_ms": max(offset, 0),
            "ref_end_ms": offset + length,
        }
        for video_id, (count, offset) in count_votes(db, prints).items()
        if count >= MIN_AUDIO_VOTES
    ]
    return sorted(results, key=lambda r: -r["score"])[:5]


def compare_audio(db, prints, video_id, start_ms, duration_ms):
    """Le son du suspect est-il celui du passage retrouvé dans la référence ?

    On ne juge que si la référence a assez d'empreintes dans ce passage :
    un extrait trop court ou presque silencieux ne permet pas de conclure.
    """
    expected = db.execute(
        "SELECT count(*) FROM audio_fingerprints "
        "WHERE video_id = %s AND t_ms BETWEEN %s AND %s",
        (video_id, start_ms, start_ms + duration_ms),
    ).fetchone()[0]
    shared = count_votes(db, prints, video_id).get(video_id, (0, 0))[0]
    if expected < MIN_REFERENCE_PRINTS:
        verdict = "unknown"
    elif shared >= max(MIN_SHARED_PRINTS, MIN_SHARED_AUDIO * expected):
        verdict = "same"
    else:
        verdict = "different" if prints else "absent"
    return {"verdict": verdict, "expected": expected, "shared": shared}


def search(path, method="cft", work_dir=None):
    """Détecte le type de fichier et lance la recherche adaptée."""
    path = Path(path)
    suffix = path.suffix.lower()
    vis, aud, prints, frames, duration = [], [], [], [], 0
    with tempfile.TemporaryDirectory() as tmp, connect() as db:
        work = Path(work_dir or tmp)
        if suffix in {".jpg", ".jpeg", ".png", ".bmp"}:
            frames = [(0, path)]
            vis = search_frames(db, frames, method)
        elif suffix in {".wav", ".mp3", ".flac", ".ogg", ".m4a"}:
            # Passage par ffmpeg : librosa ne sait pas lire le .m4a.
            prints = audio.fingerprint(audio.load(extract_audio(path, work / "a.wav")))
            aud = search_audio(db, prints)
        else:
            info = probe(path)
            frames = extract_frames(path, work / "frames")
            vis = search_frames(db, frames, method)
            duration = info["duration_ms"]
            if info["has_audio"]:
                wav = extract_audio(path, work / "a.wav")
                prints = audio.fingerprint(audio.load(wav))
                aud = search_audio(db, prints)
        candidates = fuse(vis, aud)
        for c in candidates:
            row = db.execute(
                "SELECT title, source_url FROM videos WHERE id=%s", (c["video_id"],)
            ).fetchone()
            c["title"], c["source_url"] = row
            c.update(
                confirm_images(db, frames, c)
                if frames
                else {"orb": 0, "mirrored": False}
            )
            # Le score visuel propose ; ORB ou le son confirme.
            c["confirmed"] = c["orb"] >= MIN_ORB or c["audio"] >= MIN_AUDIO
        candidates.sort(key=lambda c: (not c["confirmed"], -c["score"]))
        audio_check = None
        if duration and candidates and candidates[0]["orb"] >= MIN_ORB:
            best = candidates[0]
            audio_check = compare_audio(
                db, prints, best["video_id"], best["ref_start_ms"], duration
            )
    found = any(c["confirmed"] for c in candidates)
    return {
        "found": found,
        "candidates": candidates[:5],
        "audio_check": audio_check,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file")
    parser.add_argument("--method", default="cft",
                        choices=["cft", "hsv", "lbp", "hog", "phash", "clip"])  # fmt: skip
    args = parser.parse_args()
    print(json.dumps(search(args.file, args.method), indent=2, ensure_ascii=False))