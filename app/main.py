from time import perf_counter

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel

from app.services import (
    MusicServiceError,
    get_stage_settings,
    get_track_bpm,
)

from app.telemetry import setup_telemetry

from app.logging_config import setup_logging

from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.metrics import record_metrics


app = FastAPI(
    title="Mainstage Live Sync",
    description="API de sincronização musical para eventos ao vivo.",
    version="1.0.0",
)

logger = setup_logging()


@app.middleware("http")
async def observe_requests(request: Request, call_next):
    if request.url.path in {
        "/health",
        "/metrics",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/favicon.ico",
    }:
        return await call_next(request)

    start = perf_counter()
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response

    finally:
        duration = perf_counter() - start

        route = getattr(
            request.scope.get("route"),
            "path",
            "unmatched",
        )

        record_metrics(
            method=request.method,
            route=route,
            status_code=status_code,
            duration_seconds=duration,
        )

        log_data = {
            "method": request.method,
            "route": route,
            "status_code": status_code,
            "duration_ms": round(duration * 1000, 2),
        }

        if status_code >= 500:
            logger.error("Request failed", extra=log_data)
        elif status_code >= 400:
            logger.warning("Invalid request", extra=log_data)
        else:
            logger.info("Request completed", extra=log_data)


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

@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(
        content=generate_latest(),
        headers={"Content-Type": CONTENT_TYPE_LATEST},
)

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