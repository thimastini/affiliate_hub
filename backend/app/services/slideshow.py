"""A short vertical video from still photos: each photo for a few seconds with a gentle zoom, no text or music.

Rendered by ffmpeg (installed in the Docker image). The photo is fitted inside 1080x1920 over a blurred copy
of itself, so square and wide product photos fill the frame without being cropped. A silent audio track is
included because some platforms reject videos without one.

Made to loop: Reels, TikTok and Shorts replay a video endlessly, so each photo zooms in and back out, photos
crossfade, and the end fades into the video's first frame. The first FADE seconds of the first photo are
moved to the end for that, so the last frame is the one right before the first.
"""

import logging
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)
FFMPEG = "ffmpeg"
W, H, FPS = 1080, 1920, 30
SECONDS = 3  # per photo, crossfade included
MAX_PHOTOS = 10
ZOOM = 0.06  # how much each photo grows at the middle of its time on screen
FADE = 0.5  # crossfade between photos, and from the end back into the start
MIN_SECONDS = 6  # Pinterest needs 4 s and Reels 3 s; one or two photos stay longer to reach this


class SlideshowError(Exception):
    """The video couldn't be made; the message is for the person."""


def _frames(n: int) -> tuple[int, int]:
    """Frames each photo is on screen (its fade-out included), and frames per crossfade."""
    seconds = max(SECONDS, MIN_SECONDS / n + FADE)
    return round(seconds * FPS), round(FADE * FPS)


def duration(n: int) -> float:
    """The video's exact length for n photos: every crossfade overlaps, the last one a frame less."""
    frames, fade = _frames(n)
    return (n * frames - n * fade + 1) / FPS


def command(photos: list[Path], out: Path) -> list[str]:
    n = len(photos)
    frames, fade = _frames(n)
    args = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y"]
    for p in photos:
        args += ["-i", str(p)]
    args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    graph = []
    for i in range(n):
        graph.append(
            f"[{i}:v]split[a{i}][b{i}];"
            f"[a{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:2[bg{i}];"
            f"[b{i}]scale={W}:{H}:force_original_aspect_ratio=decrease[fg{i}];"
            f"[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2,"
            # in and back out, so every photo ends at the framing it started with
            f"zoompan=z='1+{ZOOM}*sin(PI*on/{frames - 1})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s={W}x{H}:fps={FPS},setsar=1,format=yuv420p,settb=AVTB[v{i}]"
        )
    # The first photo's opening moment becomes the end, so the end crossfades into where the video starts.
    graph.append(f"[v0]split[h0][r0];[h0]trim=end_frame={fade},setpts=PTS-STARTPTS[head];"
                 f"[r0]trim=start_frame={fade},setpts=PTS-STARTPTS[rest]")
    parts = ["rest"] + [f"v{i}" for i in range(1, n)] + ["head"]
    lengths = [frames - fade] + [frames] * (n - 1) + [fade]
    label, length = parts[0], lengths[0]
    for i, (part, part_len) in enumerate(zip(parts[1:], lengths[1:])):
        last = i == n - 1
        overlap = fade - 1 if last else fade  # the last fade ends a frame early: the final frame is the start's own
        nxt = "out" if last else f"x{i}"
        graph.append(f"[{label}][{part}]xfade=transition=fade:duration={overlap / FPS:.4f}"
                     f":offset={(length - overlap) / FPS:.4f}[{nxt}]")
        label, length = nxt, length + part_len - overlap
    return args + ["-filter_complex", ";".join(graph), "-map", "[out]", "-map", f"{n}:a",
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-r", str(FPS), "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-ar", "48000", "-b:a", "64k", "-t", f"{length / FPS:.4f}", "-movflags", "+faststart", str(out)]


def render(photos: list[Path], out: Path) -> float:
    """Write the video; returns its length in seconds."""
    try:
        done = subprocess.run(command(photos, out), capture_output=True, text=True, timeout=600)
    except FileNotFoundError as exc:
        raise SlideshowError("O servidor não tem o ffmpeg instalado para criar vídeos.") from exc
    except subprocess.TimeoutExpired as exc:
        raise SlideshowError("O vídeo demorou demais para ficar pronto. Tente com menos fotos.") from exc
    if done.returncode != 0 or not out.is_file():
        log.error("ffmpeg failed: %s", done.stderr[-2000:])
        raise SlideshowError("Não foi possível criar o vídeo com essas fotos.")
    return duration(len(photos))
