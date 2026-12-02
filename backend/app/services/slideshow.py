"""A short vertical video from still photos: each photo for a few seconds with a gentle zoom, no text or music.

Rendered by ffmpeg (installed in the Docker image). The photo is fitted inside 1080x1920 over a blurred copy
of itself, so square and wide product photos fill the frame without being cropped. A silent audio track is
included because some platforms reject videos without one.
"""

import logging
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)
FFMPEG = "ffmpeg"
W, H, FPS = 1080, 1920, 30
SECONDS = 3  # per photo
MAX_PHOTOS = 10
ZOOM = 0.06  # how much each photo grows while it's on screen


class SlideshowError(Exception):
    """The video couldn't be made; the message is for the person."""


def command(photos: list[Path], out: Path) -> list[str]:
    frames = SECONDS * FPS
    args = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y"]
    for p in photos:
        args += ["-i", str(p)]
    args += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    graph = []
    for i in range(len(photos)):
        graph.append(
            f"[{i}:v]split[a{i}][b{i}];"
            f"[a{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:2[bg{i}];"
            f"[b{i}]scale={W}:{H}:force_original_aspect_ratio=decrease[fg{i}];"
            f"[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2,"
            f"zoompan=z='min(zoom+{ZOOM / frames:.6f},{1 + ZOOM})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s={W}x{H}:fps={FPS},setsar=1[v{i}]"
        )
    graph.append("".join(f"[v{i}]" for i in range(len(photos))) + f"concat=n={len(photos)}:v=1:a=0,format=yuv420p[out]")
    return args + ["-filter_complex", ";".join(graph), "-map", "[out]", "-map", f"{len(photos)}:a",
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-r", str(FPS),
                   "-c:a", "aac", "-b:a", "64k", "-shortest", "-movflags", "+faststart", str(out)]


def render(photos: list[Path], out: Path) -> None:
    try:
        done = subprocess.run(command(photos, out), capture_output=True, text=True, timeout=600)
    except FileNotFoundError as exc:
        raise SlideshowError("O servidor não tem o ffmpeg instalado para criar vídeos.") from exc
    except subprocess.TimeoutExpired as exc:
        raise SlideshowError("O vídeo demorou demais para ficar pronto. Tente com menos fotos.") from exc
    if done.returncode != 0 or not out.is_file():
        log.error("ffmpeg failed: %s", done.stderr[-2000:])
        raise SlideshowError("Não foi possível criar o vídeo com essas fotos.")
