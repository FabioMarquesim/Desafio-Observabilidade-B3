import asyncio
import os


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
    mode = os.getenv("MUSIC_SERVICE_MODE", "normal")

    if mode == "failure":
        raise MusicServiceError("Music service unavailable")

    delay = 0.5 if mode == "slow" else 0.012

    await asyncio.sleep(delay)

    track = (artist.strip().lower(), title.strip().lower())

    return TRACKS.get(track, 120)


def get_stage_settings(bpm: int) -> tuple[str, str]:
    if bpm >= 140:
        return "High", "strobes_and_lasers"

    if bpm >= 100:
        return "Medium", "color_pulses"

    return "Low", "ambient_lights"