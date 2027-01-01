import psycopg
import pytest
from fastapi.testclient import TestClient

from tracevideo import api
from tracevideo.db import connect, migrate

client = TestClient(api.app)
MISSING = 2_000_000_000


@pytest.fixture
def clean(tmp_path, monkeypatch):
    """Envoie les fichiers dans un dossier temporaire et retire les analyses créées."""
    migrate()
    monkeypatch.setattr(api, "QUERY_DIR", tmp_path)
    created = []
    yield created
    with connect() as db:
        for table, column in (
            ("reviews", "query_id"),
            ("anomalies", "query_id"),
            ("queries", "id"),
        ):
            db.execute(f"DELETE FROM {table} WHERE {column} = ANY(%s)", (created,))


def send(name, content=b"ceci n'est pas une video"):
    return client.post("/api/analyses", files={"file": (name, content)})


def test_unsupported_format():
    for name in ("virus.exe", "texte.pdf", "sans_extension"):
        assert send(name).status_code == 415


def test_file_too_large(monkeypatch):
    monkeypatch.setattr(api, "MAX_BYTES", 10)
    assert send("video.mp4", b"x" * 11).status_code == 413


def test_missing_file():
    assert client.post("/api/analyses").status_code == 422


def test_corrupted_video_is_marked_failed(clean):
    response = send("cassee.mp4")
    assert response.status_code == 202
    clean.append(response.json()["id"])
    analysis = client.get(f"/api/analyses/{clean[0]}").json()
    assert analysis["status"] == "failed"
    assert "error" in analysis["report"]


def test_unknown_ids():
    migrate()
    assert client.get(f"/api/analyses/{MISSING}").status_code == 404
    assert client.get(f"/api/videos/{MISSING}/file").status_code == 404
    review = {"decision": "confirmed"}
    url = f"/api/analyses/{MISSING}/review"
    assert client.post(url, json=review).status_code == 404


def test_review(clean):
    clean.append(send("cassee.mp4").json()["id"])
    url = f"/api/analyses/{clean[0]}/review"
    assert client.post(url, json={"decision": "peut-etre"}).status_code == 422
    assert client.post(url, json={"decision": "rejected"}).status_code == 201
    saved = client.get(f"/api/analyses/{clean[0]}").json()["reviews"]
    assert [r["decision"] for r in saved] == ["rejected"]


def test_database_down(monkeypatch):
    def refuse(**_options):
        raise psycopg.OperationalError("base arrêtée")

    monkeypatch.setattr(api, "connect", refuse)
    for url in ("/ready", "/api/videos", "/api/analyses", "/api/stats"):
        assert client.get(url).status_code == 503
