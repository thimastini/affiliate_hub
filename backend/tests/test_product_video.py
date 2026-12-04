"""Photos and a short video made from the product's own photos (services/slideshow.py, api/media.py)."""

import io
import json
import shutil
import subprocess
import wave

import pytest

from app.services import media, music, slideshow, soundtrack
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
    assert d["product_photos"] and d["product_photos"][0]["url"].startswith("https://")
    assert d["product_photos"][0]["index"] == 0


def test_chosen_product_photos_join_the_drafts_photos(client, did, fetched):  # noqa: F811
    r = from_product(client, did, photos=[0])
    assert r.status_code == 200, r.text
    assert [m["kind"] for m in r.json()] == ["image"] and len(fetched) == 1


def test_a_product_photo_already_copied_is_not_offered_again(client, did, fetched):  # noqa: F811
    offered = client.get("/api/drafts?status=pending").json()[0]["product_photos"]
    assert from_product(client, did, photos=[offered[0]["index"]]).status_code == 200
    left = client.get("/api/drafts?status=pending").json()[0]["product_photos"]
    assert [p["url"] for p in left] == [p["url"] for p in offered[1:]]  # only its copy, among the draft's photos


def test_copies_made_before_the_source_was_kept_are_recognized_by_name(client, did, fetched, db):  # noqa: F811
    assert from_product(client, did, photos=[0]).status_code == 200
    d = db.col("drafts").document(did)
    d.update({"media": [{k: v for k, v in m.items() if k != "source"} for m in d.get().to_dict()["media"]]})
    assert 0 not in [p["index"] for p in client.get("/api/drafts?status=pending").json()[0]["product_photos"]]


def test_the_video_uses_the_chosen_photos_in_order(client, did, fetched, monkeypatch, media_dir):  # noqa: F811
    uploaded = up(client, did, JPG).json()["id"]
    seen = []

    def render(photos, out):
        seen.extend(photos)
        out.write_bytes(MP4)
        return 6.0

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
    assert abs(_duration(out) - slideshow.duration(count)) < 0.05  # the music is made to this exact length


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


def test_when_the_music_fails_the_video_goes_out_silent(client, did, fetched, monkeypatch, media_dir):  # noqa: F811
    def render(photos, out):
        out.write_bytes(MP4)
        return 6.0

    def fail(*args):
        raise music.MusicError("no synth")

    monkeypatch.setattr(slideshow, "render", render)
    monkeypatch.setattr(music, "render", fail)
    r = from_product(client, did, video=["product:0"])
    assert r.status_code == 200, r.text
    video = next(m for m in r.json() if m["kind"] == "video")
    assert video["music"] is None
    assert not list(media_dir.rglob("soundtrack-*"))


def test_only_videos_the_hub_made_have_music_to_change(client, did, media_dir):  # noqa: F811
    video = up(client, did, MP4, "meu.mp4").json()
    r = client.patch(f"/api/drafts/{did}/media/{video['id']}/music", json={"volume": 50})
    assert r.status_code == 404


needs_synth = pytest.mark.skipif(shutil.which("fluidsynth") is None or shutil.which("ffmpeg") is None,
                                 reason="FluidSynth and ffmpeg are in the Docker image")


def _audio(client, item):
    path = media.file_path("u1", item["url"].split("/")[3], item["id"])
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,sample_rate",
                                       "-of", "json", str(path)], capture_output=True).stdout)
    audio = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    level = subprocess.run(["ffmpeg", "-i", str(path), "-af", "volumedetect", "-vn", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    return audio["sample_rate"], float(level.split("mean_volume:")[1].split("dB")[0])


@needs_synth
def test_the_video_gets_music_that_can_be_regenerated_turned_off_and_set_softer(client, did, monkeypatch, media_dir, tmp_path):  # noqa: F811
    photo = tmp_path / "p.jpg"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=600x600", "-frames:v", "1", str(photo)], check=True)
    monkeypatch.setattr(media, "fetch_photo", lambda url: photo.read_bytes())
    video = next(m for m in from_product(client, did, video=["product:0"]).json() if m["kind"] == "video")
    assert video["music"]["on"] and video["music"]["volume"] == soundtrack.DEFAULT_VOLUME and video["music"]["style"]
    assert video["music"]["elaborate"] is False  # the first music is always the simple arrangement
    rate, loud = _audio(client, video)
    assert rate == "48000" and loud > -40

    def change(item, **body):
        r = client.patch(f"/api/drafts/{did}/media/{item['id']}/music", json=body)
        assert r.status_code == 200, r.text
        new = next(m for m in r.json() if m["kind"] == "video")
        assert new["id"] != item["id"]  # a new file: the old one stays cached in browsers
        return new

    assert soundtrack.DEFAULT_VOLUME == 30  # under the voice of whoever reposts it, room to go up
    softer = change(video, volume=10)
    assert softer["music"]["volume"] == 10 and _audio(client, softer)[1] < loud - 6
    # The player shows the silent video and loops the music track itself (gap-free, at its own volume):
    # a volume change keeps both files.
    preview, track = softer["music"]["preview"], softer["music"]["track"]
    assert (preview, track) == (video["music"]["preview"], video["music"]["track"])
    r = client.get(preview)
    assert r.status_code == 200 and r.headers["content-type"] == "video/mp4"
    silent = tmp_path / "silent.mp4"
    silent.write_bytes(r.content)
    level = subprocess.run(["ffmpeg", "-i", str(silent), "-af", "volumedetect", "-vn", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    assert float(level.split("mean_volume:")[1].split("dB")[0]) < -80
    r = client.get(track)
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
    with wave.open(io.BytesIO(r.content)) as w:  # exactly the video's length: it loops on its own
        assert w.getnframes() == round(slideshow.duration(1) * 48_000)  # the video has one photo
    off = change(softer, on=False)
    assert off["music"]["on"] is False and _audio(client, off)[1] < -80  # only the silent track
    again = change(off, regenerate=True)
    assert again["music"]["on"] is True and again["music"]["volume"] == 10
    assert client.patch(f"/api/drafts/{did}/media/{again['id']}/music", json={"volume": 101}).status_code == 422
    assert again["music"]["track"] != track  # new music, new file for the player
    zen = change(again, mood="zen")  # any mood, whatever the category
    assert (zen["music"]["mood"], zen["music"]["style"], zen["music"]["volume"]) == ("zen", "Zen", 10)
    assert zen["music"]["track"] != again["music"]["track"]
    assert client.patch(f"/api/drafts/{did}/media/{zen['id']}/music", json={"mood": "polka"}).status_code == 422
    rich = change(zen, elaborate=True)  # "Elaborada": new music, same mood, kept for later regenerations
    assert rich["music"]["elaborate"] is True and rich["music"]["mood"] == "zen"
    assert rich["music"]["track"] != zen["music"]["track"]
    rich = change(rich, regenerate=True)
    assert rich["music"]["elaborate"] is True
    again = change(rich, elaborate=False)
    assert again["music"]["elaborate"] is False

    assert client.delete(again["url"]).status_code == 204
    assert not list(media_dir.rglob("soundtrack-*"))  # removing the video removes its music too
