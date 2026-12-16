from time import perf_counter

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from app.services import (
    MusicServiceError,
    get_stage_settings,
    get_track_bpm,
)

from app.telemetry import setup_telemetry


app = FastAPI(
    title="Mainstage Live Sync",
    description="API de sincronização musical para eventos ao vivo.",
    version="1.0.0",
)

setup_telemetry(app)


class HealthResponse(BaseModel):
    status: str


class TrackResponse(BaseModel):
    track: str
    artist: str
    bpm: int
    energy_level: str
    visual_preset: str
    sync_delay_ms: int


@app.get("/health", response_model=HealthResponse)
def health_check():
    return {"status": "ok"}


@app.get("/live-sync/track", response_model=TrackResponse)
async def live_sync_track(
    artist: str = Query(min_length=1, max_length=100, pattern=r"\S"),
    title: str = Query(min_length=1, max_length=100, pattern=r"\S"),
):
    start = perf_counter()

    try:
        bpm = await get_track_bpm(artist, title)
    except MusicServiceError as error:
        raise HTTPException(
            status_code=503,
            detail="Music service unavailable",
        ) from error

    energy_level, visual_preset = get_stage_settings(bpm)

    sync_delay_ms = round((perf_counter() - start) * 1000)

    return {
        "track": title.strip(),
        "artist": artist.strip(),
        "bpm": bpm,
        "energy_level": energy_level,
        "visual_preset": visual_preset,
        "sync_delay_ms": sync_delay_ms,
    }