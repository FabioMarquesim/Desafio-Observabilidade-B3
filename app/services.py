import asyncio
import os

from opentelemetry import trace


tracer = trace.get_tracer(__name__)


TRACKS = {
    ("foo fighters", "everlong"): 158,
    ("daft punk", "one more time"): 123,
    ("coldplay", "yellow"): 87,
    ("avicii", "levels"): 126,
    ("linkin park", "numb"): 110,
}


class MusicServiceError(Exception):
    pass


async def get_track_bpm(artist: str, title: str) -> int:
    with tracer.start_as_current_span(
        "music_service.get_track_bpm"
    ) as span:
        mode = os.getenv("MUSIC_SERVICE_MODE", "normal")

        span.set_attribute("music.service.mode", mode)

        if mode == "failure":
            raise MusicServiceError("Music service unavailable")

        delay = 0.5 if mode == "slow" else 0.012

        await asyncio.sleep(delay)

        track = (artist.strip().lower(), title.strip().lower())

        bpm = TRACKS.get(track, 120)

        span.set_attribute("music.bpm", bpm)
        span.set_attribute("music.track_found", track in TRACKS)

        return bpm


def get_stage_settings(bpm: int) -> tuple[str, str]:
    with tracer.start_as_current_span(
        "music_service.get_stage_settings"
    ) as span:
        if bpm >= 140:
            energy = "High"
            preset = "strobes_and_lasers"

        elif bpm >= 100:
            energy = "Medium"
            preset = "color_pulses"

        else:
            energy = "Low"
            preset = "ambient_lights"

        span.set_attribute("music.energy_level", energy)
        span.set_attribute("music.visual_preset", preset)

        return energy, preset