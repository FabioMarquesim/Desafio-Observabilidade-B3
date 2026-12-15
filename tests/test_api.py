import pytest
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


@pytest.fixture(autouse=True)
def normal_mode(monkeypatch):
    monkeypatch.setenv("MUSIC_SERVICE_MODE", "normal")


def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "artist, title, bpm, energy, preset",
    [
        ("Foo Fighters", "Everlong", 158, "High", "strobes_and_lasers"),
        ("Daft Punk", "One More Time", 123, "Medium", "color_pulses"),
        ("Coldplay", "Yellow", 87, "Low", "ambient_lights"),
    ],
)
def test_track_success(artist, title, bpm, energy, preset):
    response = client.get(
        "/live-sync/track",
        params={"artist": artist, "title": title},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["artist"] == artist
    assert data["track"] == title
    assert data["bpm"] == bpm
    assert data["energy_level"] == energy
    assert data["visual_preset"] == preset
    assert data["sync_delay_ms"] >= 0


def test_missing_parameters():
    response = client.get("/live-sync/track")

    assert response.status_code == 422


def test_music_service_failure(monkeypatch):
    monkeypatch.setenv("MUSIC_SERVICE_MODE", "failure")

    response = client.get(
        "/live-sync/track",
        params={"artist": "Foo Fighters", "title": "Everlong"},
    )

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Music service unavailable"
    }

    health = client.get("/health")

    assert health.status_code == 200


def test_music_service_slow(monkeypatch):
    monkeypatch.setenv("MUSIC_SERVICE_MODE", "slow")

    response = client.get(
        "/live-sync/track",
        params={"artist": "Foo Fighters", "title": "Everlong"},
    )

    assert response.status_code == 200
    assert response.json()["sync_delay_ms"] >= 490


def test_music_service_recovery(monkeypatch):
    params = {"artist": "Foo Fighters", "title": "Everlong"}

    monkeypatch.setenv("MUSIC_SERVICE_MODE", "failure")

    failure = client.get("/live-sync/track", params=params)

    assert failure.status_code == 503

    monkeypatch.setenv("MUSIC_SERVICE_MODE", "normal")

    recovery = client.get("/live-sync/track", params=params)

    assert recovery.status_code == 200
    assert recovery.json()["bpm"] == 158