"""Pinterest publisher (API v5 sandbox) and publishing a draft to every automatic channel."""

import base64
import json
from datetime import timedelta

import httpx
import pytest
from app.connectors.fixture import FixtureConnector
from app.jobs.publishing import publish_due
from app.publishers.pinterest import SANDBOX, PinterestPublisher
from app.services.drafts import approve_draft
from app.store import drafts as store
from app.store import posts as post_store
from tests.test_publishing import NOW, RecordingPublisher, drafts  # noqa: F401  (fixture)

JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 50


def pinterest(handler, **kw):
    return PinterestPublisher("tok", "board1", True, client=httpx.Client(transport=httpx.MockTransport(handler)), **kw)


def test_pin_uses_the_cover_photo_and_sandbox(tmp_path):
    seen = {}

    def handler(req):
        seen["url"], seen["auth"], seen["body"] = str(req.url), req.headers["authorization"], json.loads(req.content)
        return httpx.Response(201, json={"id": "987"})

    cover = tmp_path / "c.jpg"
    cover.write_bytes(JPG)
    pin_id = pinterest(handler).publish("Descrição #publi", "https://img/x.jpg", files=[("image", cover, "image/jpeg")],
                                       title="Organizador de gaveta", link="https://s.shopee.com.br/x")
    assert pin_id == "987" and seen["url"] == f"{SANDBOX}/pins" and seen["auth"] == "Bearer tok"
    b = seen["body"]
    assert b["board_id"] == "board1" and b["title"] == "Organizador de gaveta" and b["link"] == "https://s.shopee.com.br/x"
    assert b["media_source"] == {"source_type": "image_base64", "content_type": "image/jpeg", "data": base64.b64encode(JPG).decode()}


def test_pin_falls_back_to_the_store_image_and_respects_limits():
    seen = {}

    def handler(req):
        seen["body"] = json.loads(req.content)
        return httpx.Response(201, json={"id": "1"})

    pinterest(handler, sandbox=False).publish("d" * 900, "https://img/x.jpg", title="t" * 150, link="https://l")
    b = seen["body"]
    assert b["media_source"] == {"source_type": "image_url", "url": "https://img/x.jpg"}
    assert len(b["title"]) == 100 and len(b["description"]) == 800


def test_pin_errors_are_clear():
    with pytest.raises(RuntimeError, match="needs a photo"):
        pinterest(lambda r: httpx.Response(201, json={"id": "1"})).publish("d", None, title="t", link="l")
    with pytest.raises(RuntimeError, match="token expired"):
        pinterest(lambda r: httpx.Response(401, json={"code": 2})).publish("d", "https://i", title="t", link="l")


def test_dry_run_without_publishing_enabled():
    pub = PinterestPublisher("tok", "board1", False, client=httpx.Client(transport=httpx.MockTransport(lambda r: 1 / 0)))
    assert pub.publish("d", "https://i", title="t", link="l").startswith("dry-run-")


class FakePin(RecordingPublisher):
    channel, channel_code = "pinterest", "pin"

    def publish(self, text, image_url, files=None, title="", link=""):
        if self.fail:
            raise RuntimeError("pinterest down")
        self.sent.append((title, link))
        return f"pin{len(self.sent)}"


def test_a_draft_goes_to_every_channel_with_its_own_tracked_link(person, drafts):  # noqa: F811
    approve_draft(person, drafts[0].id, when=NOW - timedelta(minutes=5))
    tg, pin = RecordingPublisher(), FakePin()
    assert publish_due(person, FixtureConnector(), {"telegram": tg, "pinterest": pin}, NOW) == 2  # posts sent
    posts = {p.channel: p for p in post_store.recent(person, None, 10)}
    assert posts["telegram"].sub_id.startswith("tg-") and posts["pinterest"].sub_id.startswith("pin-")
    assert pin.sent[0][1] == posts["pinterest"].link and pin.sent[0][0]  # title from the Pinterest copy
    assert store.get(person, drafts[0].id).status == "published"


def test_a_failed_channel_is_retried_alone(person, drafts):  # noqa: F811
    approve_draft(person, drafts[0].id, when=NOW - timedelta(minutes=5))
    tg = RecordingPublisher()
    with pytest.raises(RuntimeError, match="pinterest: pinterest down"):
        publish_due(person, FixtureConnector(), {"telegram": tg, "pinterest": FakePin(fail=True)}, NOW)
    assert store.get(person, drafts[0].id).status == "failed"
    assert [p.channel for p in post_store.recent(person, None, 10)] == ["telegram"]
    approve_draft(person, drafts[0].id, when=NOW + timedelta(hours=2))
    later = NOW + timedelta(hours=2, minutes=1)
    assert publish_due(person, FixtureConnector(), {"telegram": tg, "pinterest": FakePin()}, later) == 1
    assert len(tg.sent) == 1  # Telegram didn't get a duplicate
    assert sorted(p.channel for p in post_store.recent(person, None, 10)) == ["pinterest", "telegram"]


def test_pending_app_approval_is_explained():
    with pytest.raises(RuntimeError, match="isn't approved yet"):
        pinterest(lambda r: httpx.Response(401, json={"code": 3, "message": "consumer type is not supported"})).publish(
            "d", "https://i", title="t", link="l")


def test_pinterest_is_left_out_until_the_board_is_set(monkeypatch):
    from app.config import Settings
    from app.scheduler import make_context

    base = dict(pinterest_access_token="pina_x", publish_enabled=True)
    assert "pinterest" not in make_context(Settings(**base)).publishers
    assert "pinterest" in make_context(Settings(**base, pinterest_board_id="123")).publishers
