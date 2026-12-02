"""Photos and a short video made from the product's own photos (services/slideshow.py, api/media.py)."""

import json
import shutil
import subprocess

import pytest

from app.services import media, slideshow
from tests.test_llm_api import did  # noqa: F401  (fixture)
from tests.test_media import JPG, MP4, media_dir, up  # noqa: F401  (fixture)


def from_product(client, did, photos=(), video=()):  # noqa: F811
    return client.post(f"/api/drafts/{did}/media/from-product", json={"photos": list(photos), "video": list(video)})


@pytest.fixture
def fetched(monkeypatch):
    urls = []
    monkeypatch.setattr(media, "fetch_photo", lambda url: urls.append(url) or JPG)
    return urls


def test_drafts_offer_the_products_photos(client, did):  # noqa: F811
    d = client.get("/api/drafts?status=pending").json()[0]
    assert d["product_photos"] and d["product_photos"][0].startswith("https://")


def test_chosen_product_photos_join_the_drafts_photos(client, did, fetched):  # noqa: F811
    r = from_product(client, did, photos=[0])
    assert r.status_code == 200, r.text
    assert [m["kind"] for m in r.json()] == ["image"] and len(fetched) == 1


def test_the_video_uses_the_chosen_photos_in_order(client, did, fetched, monkeypatch, media_dir):  # noqa: F811
    uploaded = up(client, did, JPG).json()["id"]
    seen = []

    def render(photos, out):
        seen.extend(photos)
        out.write_bytes(MP4)

    monkeypatch.setattr(slideshow, "render", render)
    r = from_product(client, did, video=[uploaded, "product:0"])
    assert r.status_code == 200, r.text
    assert sorted(m["kind"] for m in r.json()) == ["image", "video"]  # the product photo went only to the video
    assert [p.name for p in seen][0] == uploaded and len(seen) == 2
    assert not [p for p in media_dir.rglob(".*") if p.is_file()]  # temporary files are gone


@pytest.mark.parametrize("body", [{"photos": [5]}, {"video": ["product:9"]}, {"video": ["../../x.jpg"]}, {}])
def test_unknown_or_empty_choices_are_rejected(client, did, body, fetched):  # noqa: F811
    assert from_product(client, did, **body).status_code == 422


def test_without_ffmpeg_the_video_says_so(client, did, fetched, monkeypatch):  # noqa: F811
    monkeypatch.setattr(slideshow, "FFMPEG", "ffmpeg-missing-for-this-test")
    r = from_product(client, did, video=["product:0"])
    assert r.status_code == 503 and "ffmpeg" in r.json()["detail"]


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is not installed here (it is in the Docker image)")
def test_render_makes_a_vertical_mp4_from_photos_of_any_shape(tmp_path):
    photos = []
    for i, size in enumerate(["800x800", "600x900", "1200x500"]):
        photos.append(tmp_path / f"{i}.jpg")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=s={size}", "-frames:v", "1", str(photos[-1])], check=True)
    out = tmp_path / "v.mp4"
    slideshow.render(photos, out)
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,sample_rate:format=duration",
                                       "-of", "json", str(out)], capture_output=True, check=True).stdout)
    video = next(s for s in probe["streams"] if s["codec_type"] == "video")
    assert (video["width"], video["height"]) == (1080, 1920)
    assert abs(float(probe["format"]["duration"]) - 3 * (slideshow.SECONDS - slideshow.FADE)) < 0.2
    audio = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    assert audio["sample_rate"] == "48000"  # what Meta and YouTube recommend
    assert media.sniff(out.read_bytes()[:16]).kind == "video"


def _photo(tmp_path, name="p.jpg", size="800x800"):
    path = tmp_path / name
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=s={size}", "-frames:v", "1", str(path)], check=True)
    return path


def _duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, check=True, text=True).stdout
    return float(out)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is not installed here (it is in the Docker image)")
@pytest.mark.parametrize("count", [1, 2])
def test_few_photos_still_make_a_video_long_enough_for_every_platform(tmp_path, count):
    out = tmp_path / "v.mp4"
    slideshow.render([_photo(tmp_path, f"{i}.jpg") for i in range(count)], out)
    assert _duration(out) >= slideshow.MIN_SECONDS - 0.05  # Pinterest needs 4 s, Reels 3 s


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is not installed here (it is in the Docker image)")
def test_the_last_frame_leads_back_into_the_first_so_replays_loop_seamlessly(tmp_path):
    out = tmp_path / "v.mp4"
    slideshow.render([_photo(tmp_path, "a.jpg", "800x800"), _photo(tmp_path, "b.jpg", "1200x500")], out)
    first, last = tmp_path / "first.png", tmp_path / "last.png"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(out), "-frames:v", "1", str(first)], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-sseof", "-0.1", "-i", str(out), "-update", "1", str(last)], check=True)
    psnr = subprocess.run(["ffmpeg", "-i", str(first), "-i", str(last), "-lavfi", "psnr", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    assert float(psnr.split("average:")[1].split()[0]) > 25  # near-identical frames; a hard cut scores ~10
