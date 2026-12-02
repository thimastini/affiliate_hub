"""On/off switches per integration (Ajustes → Integrações)."""

from app.config import Settings
from app.scheduler import JOBS, JobContext, make_context
from app.connectors.fixture import FixtureConnector
from app.services import integrations, tiktok


def test_everything_starts_on_and_switches_persist(client, session):
    body = client.get("/api/integrations").json()
    assert all(body[n]["enabled"] for n in ("shopee", "telegram", "pinterest")) and body["tiktok"]["enabled"] is False
    assert "token" in body["pinterest"] and "pina" not in str(body)  # flags only, no secrets
    assert client.put("/api/integrations/telegram", json={"enabled": False}).json()["telegram"]["enabled"] is False
    assert client.put("/api/integrations/nope", json={"enabled": True}).status_code == 404


def test_switched_off_channels_leave_publishing(session):
    s = Settings(pinterest_access_token="t", pinterest_board_id="b")
    assert set(make_context(s, session).publishers) == {"telegram", "pinterest"}
    integrations.set_enabled(session, "telegram", False)
    integrations.set_enabled(session, "pinterest", False)
    assert make_context(s, session).publishers == {}


def test_tiktok_switch_keeps_the_chosen_mode(session):
    tiktok.set_mode(session, "upload_post")
    integrations.set_enabled(session, "tiktok", False)
    assert tiktok.mode(session) == "off" and tiktok.settings(session) == {"enabled": False, "mode": "upload_post"}
    integrations.set_enabled(session, "tiktok", True)
    assert tiktok.mode(session) == "upload_post"


def test_older_saved_tiktok_mode_off_reads_as_disabled(session):
    from app.models import Setting

    session.add(Setting(key="tiktok", value={"mode": "off"}))
    session.commit()
    assert tiktok.settings(session) == {"enabled": False, "mode": "inbox"}


def test_shopee_off_pauses_offer_search_and_commission_import(session):
    integrations.set_enabled(session, "shopee", False)
    ctx = JobContext(connector=FixtureConnector(), publishers={})
    assert "switched off" in JOBS["ingest_offers"].func(session, ctx)
    assert "switched off" in JOBS["import_conversions"].func(session, ctx)
