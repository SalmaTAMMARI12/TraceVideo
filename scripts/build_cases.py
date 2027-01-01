"""Construit data/requetes et cas.csv à partir des vidéos références."""

import argparse
import csv
import re
import subprocess
from pathlib import Path

from tracevideo.db import connect
from tracevideo.stopwords import STOPWORDS, stopwords_for
from tracevideo.verify import keywords, negations, words

OUT = Path("data/requetes")
FIELDS = ["file", "caption", "subtitles", "expected"]


def run(args):
    subprocess.run(args, check=True, timeout=600)


def reference_pick():
    with connect() as db:
        rows = db.execute(
            "SELECT m.path, m.duration_ms, m.has_audio FROM media_files m "
            "JOIN videos v ON v.id = m.video_id ORDER BY m.video_id"
        ).fetchall()
    return rows


def loudest_video(default):
    """Vidéo ayant le plus d'empreintes : la meilleure pour tester le son."""
    with connect() as db:
        row = db.execute(
            "SELECT m.path, m.duration_ms FROM media_files m "
            "JOIN audio_fingerprints f ON f.video_id = m.video_id "
            "GROUP BY m.path, m.duration_ms ORDER BY count(*) DESC LIMIT 1"
        ).fetchone()
    return row or default


def spoken_sentence():
    """Une vraie phrase transcrite, de préférence avec un nombre, sans négation."""
    with connect() as db:
        rows = db.execute(
            "SELECT s.video_id, m.path, s.start_ms, s.end_ms, s.text "
            "FROM subtitles s JOIN media_files m ON m.video_id = s.video_id "
            "WHERE s.origin = 'whisper' AND m.has_audio "
            "AND s.end_ms - s.start_ms BETWEEN 1500 AND 10000 "
            "ORDER BY s.video_id, s.start_ms"
        ).fetchall()
    usable = [
        r
        for r in rows
        if len(r[4].split()) >= 5
        and not negations(r[4])
        and keywords(r[4], stopwords_for(words(r[4])))
    ]
    return min(usable, key=lambda r: not re.search(r"\d", r[4]), default=None)


def altered_sentences(text):
    """Versions falsifiées de la phrase : {nom: (texte, alerte attendue)}."""
    common = stopwords_for(words(text))
    tokens = text.split()
    negation = {STOPWORDS["en"]: "not", STOPWORDS["es"]: "no"}.get(common, "pas")
    important = max(keywords(text, common), key=len)
    other = "elephant" if important != "elephant" else "montagne"
    changed = [other if important in words(t) else t for t in tokens]
    if re.search(r"\d", text):
        number = re.sub(r"\d+", lambda m: str(int(m.group()) + 1), text, count=1)
    else:
        number = f"{text} 3000"
    return {
        "srt_fidele": (text, "found_clean"),
        "srt_nombre": (number, "anomaly:numeric"),
        "srt_negation": (
            " ".join([tokens[0], negation, *tokens[1:]]),
            "anomaly:negation",
        ),
        "srt_mot": (" ".join(changed), "anomaly:word"),
    }


def srt_time(ms):
    return f"00:{ms // 60000:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def make_video(dst, args, audio=None):
    cmd = ["ffmpeg", "-v", "error", "-y", *args]
    if audio:
        cmd += ["-f", "lavfi", "-i", audio, "-map", "0:v", "-map", "1:a", "-shortest"]
    if "-vf" not in args:  # le H.264 exige des dimensions paires
        cmd += ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]
    cmd += ["-pix_fmt", "yuv420p", str(dst)]
    run(cmd)


def build(limit_seconds=30):
    OUT.mkdir(parents=True, exist_ok=True)
    refs = reference_pick()
    if not refs:
        raise SystemExit("Aucune vidéo référence : ingérez d'abord l'archive.")
    src = Path(refs[0][0])
    total_ms = refs[0][1]
    start = max(total_ms // 1000 // 2, 0)
    span = min(limit_seconds, max(total_ms // 1000 - start, 4))
    cases = []

    make_video(
        OUT / "copie_extait.mp4", ["-ss", str(start), "-t", str(span), "-i", str(src)]
    )
    make_video(
        OUT / "copie_compressee.mp4",
        ["-ss", str(start), "-t", str(span), "-i", str(src), "-b:v", "300k"],
    )
    make_video(
        OUT / "copie_recadree.mp4",
        [
            "-ss",
            str(start),
            "-t",
            str(span),
            "-i",
            str(src),
            "-vf",
            "crop=trunc(iw*0.4)*2:trunc(ih*0.4)*2",
        ],
    )
    make_video(
        OUT / "copie_miroir.mp4",
        ["-ss", str(start), "-t", str(span), "-i", str(src),
         "-vf", "hflip,scale=trunc(iw/2)*2:trunc(ih/2)*2"],
    )  # fmt: skip
    cases.append(
        {
            "file": "copie_miroir.mp4",
            "caption": "",
            "subtitles": "",
            "expected": "anomaly:mirror",
        }
    )
    loud, loud_ms = loudest_video(refs[0][:2])
    loud_start = loud_ms // 1000 // 2
    loud_span = min(limit_seconds, max(loud_ms // 1000 - loud_start, 4))
    make_video(
        OUT / "copie_son_remplace.mp4",
        ["-ss", str(loud_start), "-t", str(loud_span), "-i", str(loud)],
        audio="sine=440",
    )
    for name in ("copie_extait", "copie_compressee", "copie_recadree"):
        cases.append(
            {
                "file": f"{name}.mp4",
                "caption": "",
                "subtitles": "",
                "expected": "found_clean",
            }
        )
    cases.append(
        {
            "file": "copie_son_remplace.mp4",
            "caption": "",
            "subtitles": "",
            "expected": "found_audio" if refs[0][2] else "non_testable",
        }
    )

    spoken = spoken_sentence()
    if spoken:
        _, path, cue_start, cue_end, text = spoken
        clip_start = max(cue_start - 2000, 0)
        length = (cue_end - clip_start + 3000) / 1000
        make_video(
            OUT / "extrait_parole.mp4",
            ["-ss", str(clip_start / 1000), "-t", str(length), "-i", str(path)],
        )
        times = " --> ".join(srt_time(t - clip_start) for t in (cue_start, cue_end))
        for name, (sentence, expected) in altered_sentences(text).items():
            (OUT / f"{name}.srt").write_text(
                f"1\n{times}\n{sentence}\n\n", encoding="utf-8"
            )
            cases.append(
                {
                    "file": "extrait_parole.mp4",
                    "caption": "",
                    "subtitles": f"{name}.srt",
                    "expected": expected,
                }
            )

    unknowns = [
        (
            "inconnue_1.mp4",
            ["-f", "lavfi", "-i", "testsrc2=size=320x240:rate=10", "-t", "8"],
            "sine=300",
        ),
        (
            "inconnue_2.mp4",
            ["-f", "lavfi", "-i", "mandelbrot=size=320x240:rate=10", "-t", "8"],
            "sine=500",
        ),
        (
            "inconnue_3.mp4",
            ["-f", "lavfi", "-i", "cellauto=size=320x240:rate=10", "-t", "8"],
            "sine=700",
        ),
    ]
    for name, args, tone in unknowns:
        make_video(OUT / name, args, audio=tone)
        cases.append(
            {"file": name, "caption": "", "subtitles": "", "expected": "not_found"}
        )

    extra = Path("data/requetes_extra")
    if extra.is_dir():
        for path in sorted(extra.iterdir()):
            if path.suffix.lower() in {".mp4", ".webm", ".mov", ".mkv"}:
                target = OUT / f"inconnue_{path.name}"
                target.write_bytes(path.read_bytes())
                cases.append(
                    {
                        "file": target.name,
                        "caption": "",
                        "subtitles": "",
                        "expected": "not_found",
                    }
                )

    with connect() as db:
        location = db.execute(
            "SELECT v.location FROM videos v WHERE v.location IS NOT NULL "
            "ORDER BY v.id LIMIT 1"
        ).fetchone()
        date = db.execute(
            "SELECT coalesce(v.event_date, v.publication_date) FROM videos v "
            "WHERE v.event_date IS NOT NULL OR v.publication_date IS NOT NULL "
            "ORDER BY v.id LIMIT 1"
        ).fetchone()
    place = "Casablanca"
    if location and place.lower() in location[0].lower():
        place = "Rabat"
    cases.append(
        {
            "file": "copie_extait.mp4",
            "caption": f"Inondations à {place}, vidéo authentique.",
            "subtitles": "",
            "expected": "anomaly:location" if location else "non_testable",
        }
    )
    year = (date[0].year + 2) if date else None
    cases.append(
        {
            "file": "copie_extait.mp4",
            "caption": (f"Événement en janvier {year}." if year else ""),
            "subtitles": "",
            "expected": "anomaly:chronology" if date else "non_testable",
        }
    )

    with open(OUT / "cas.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(cases)
    return {
        "cases": len(cases),
        "source": str(src),
        "video_parole": spoken[0] if spoken else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=30)
    print(build(parser.parse_args().seconds))