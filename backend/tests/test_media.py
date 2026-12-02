"""Photos and videos the owner uploads for a draft (services/media.py, api/media.py)."""

import json
from pathlib import Path

import httpx
import pytest

from app.config import get_settings
from app.publishers.telegram import TelegramPublisher
from app.services import media
from app.store import drafts
from tests.test_llm_api import did  # noqa: F401  (fixture)

JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200
MP4 = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 300
HEIC = b"\x00\x00\x00\x18ftypheic" + b"\x00" * 100


@pytest.fixture(autouse=True)
def media_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "media_dir", str(tmp_path / "media"))
    return tmp_path / "media"


def up(client, did, data, name="foto.jpg"):  # noqa: F811
    return client.post(f"/api/drafts/{did}/media", content=data, headers={"X-Filename": name})


def test_upload_detects_type_from_bytes_and_stores_under_a_random_name(client, did, media_dir):  # noqa: F811
    r = up(client, did, PNG, name="../../etc/passwd.jpg")  # the name lies twice
    assert r.status_code == 201
    m = r.json()
    assert m["kind"] == "image" and m["content_type"] == "image/png" and m["name"] == "....etcpasswd.jpg"
    files = list(media_dir.rglob("*.png"))
    assert len(files) == 1 and files[0].parent == media_dir / "u1" / did and "passwd" not in files[0].name
    assert m["url"] == f"/api/media/{did}/{files[0].name}"


@pytest.mark.parametrize("data", [b"<svg onload=alert(1)>" + b" " * 50, b"<!doctype html><script>x</script>" + b" " * 50, HEIC, b"x"])
def test_upload_rejects_anything_but_photos_and_videos(client, did, data, media_dir):  # noqa: F811
    r = up(client, did, data)
    assert r.status_code == 422
    assert not [p for p in media_dir.rglob("*") if p.is_file()]  # no leftovers


def test_upload_size_limits(client, did, monkeypatch, media_dir):  # noqa: F811
    monkeypatch.setattr(media, "IMAGE_MAX", 100)
    assert up(client, did, JPG).status_code == 422
    assert not [p for p in media_dir.rglob("*") if p.is_file()]


def test_photo_count_limit(client, did, monkeypatch):  # noqa: F811
    monkeypatch.setattr(media, "MAX_IMAGES", 2)
    assert up(client, did, JPG).status_code == up(client, did, JPG).status_code == 201
    assert up(client, did, JPG).status_code == 422


def test_new_video_replaces_the_old_and_photos_keep_order(client, did, media_dir):  # noqa: F811
    v1 = up(client, did, MP4, "a.mp4").json()
    v2 = up(client, did, MP4, "b.mov").json()
    p1, p2 = up(client, did, JPG).json(), up(client, did, PNG).json()
    listed = client.get("/api/drafts?status=pending").json()[0]["media"]
    assert [m["id"] for m in listed] == [p1["id"], p2["id"], v2["id"]]  # images by position, then the video
    assert v1["id"] not in [m["id"] for m in listed] and len(list(media_dir.rglob("*.mp4"))) == 1
    order = client.put(f"/api/drafts/{did}/media/order", json={"ids": [p2["id"], p1["id"]]}).json()
    assert [m["id"] for m in order if m["kind"] == "image"] == [p2["id"], p1["id"]]
    assert client.put(f"/api/drafts/{did}/media/order", json={"ids": [p1["id"]]}).status_code == 422


def test_serve_is_inert_and_seekable(client, did):  # noqa: F811
    m = up(client, did, MP4, "v.mp4").json()
    r = client.get(m["url"])
    assert r.status_code == 200 and r.headers["content-type"] == "video/mp4"
    assert r.headers["x-content-type-options"] == "nosniff" and "sandbox" in r.headers["content-security-policy"]
    part = client.get(m["url"], headers={"Range": "bytes=0-9"})
    assert part.status_code == 206 and len(part.content) == 10


def test_delete_removes_the_file(client, did, media_dir):  # noqa: F811
    m = up(client, did, JPG).json()
    assert client.delete(m["url"]).status_code == 204
    assert client.get(m["url"]).status_code == 404 and not list(media_dir.rglob("*.jpg"))


def test_uploads_only_on_editable_drafts(client, db, did):  # noqa: F811
    d = drafts.get(db, did)
    d.status = "published"
    drafts.save(db, d)
    assert up(client, did, JPG).status_code == 409


def test_one_person_cannot_load_anothers_media(client, did, media_dir):  # noqa: F811
    theirs = media_dir / "someone-else" / did
    theirs.mkdir(parents=True)
    (theirs / ("a" * 32 + ".jpg")).write_bytes(JPG)
    assert client.get(f"/api/media/{did}/{'a' * 32}.jpg").status_code == 404


@pytest.mark.parametrize("path", [f"x/..%2F..%2Fu1%2F{'a' * 32}.jpg", "x/passwd", f"..%2Fu1/{'a' * 32}.jpg"])
def test_media_paths_must_be_ours(client, path):
    assert client.get(f"/api/media/{path}").status_code == 404


def test_serving_media_reads_no_documents(client, db, did, monkeypatch):  # noqa: F811
    m = up(client, did, JPG).json()

    def no_reads(*a, **k):
        raise AssertionError("serving a file must not read Firestore")

    monkeypatch.setattr(db.client, "collection", no_reads)
    monkeypatch.setattr(db.client, "document", no_reads)
    assert client.get(m["url"]).status_code == 200


def test_telegram_posts_the_video_or_an_album(tmp_path):
    seen = []

    def handler(req):
        seen.append((req.url.path.rsplit("/", 1)[-1], req.content))
        result = [{"message_id": 7}, {"message_id": 8}] if "MediaGroup" in str(req.url) else {"message_id": 9}
        return httpx.Response(200, json={"ok": True, "result": result})

    pub = TelegramPublisher("t", "c", True, client=httpx.Client(transport=httpx.MockTransport(handler)))
    a, b, v = tmp_path / "a.jpg", tmp_path / "b.jpg", tmp_path / "v.mp4"
    for f, data in ((a, JPG), (b, JPG), (v, MP4)):
        f.write_bytes(data)
    assert pub.publish("<b>oi</b>", None, files=[("video", v, "video/mp4"), ("image", a, "image/jpeg")]) == "9"
    assert seen[-1][0] == "sendVideo"
    assert pub.publish("<b>oi</b>", None, files=[("image", a, "image/jpeg"), ("image", b, "image/jpeg")]) == "7"
    method, body = seen[-1]
    assert method == "sendMediaGroup" and b"attach://p0" in body and b"attach://p1" in body
    assert pub.publish("oi", None, files=[("image", a, "image/jpeg")]) == "9" and seen[-1][0] == "sendPhoto"


def test_videos_over_the_telegram_limit_go_out_as_photos(tmp_path, monkeypatch):
    import app.publishers.telegram as tg

    seen = []

    def handler(req):
        seen.append(req.url.path.rsplit("/", 1)[-1])
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})

    v, a = tmp_path / "v.mp4", tmp_path / "a.jpg"
    v.write_bytes(MP4)
    a.write_bytes(JPG)
    monkeypatch.setattr(tg, "TELEGRAM_VIDEO_MAX", 10)
    pub = TelegramPublisher("t", "c", True, client=httpx.Client(transport=httpx.MockTransport(handler)))
    pub.publish("oi", None, files=[("video", v, "video/mp4"), ("image", a, "image/jpeg")])
    assert seen == ["sendPhoto"]
