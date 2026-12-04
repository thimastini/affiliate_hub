"""On/off switches per integration (Ajustes → Integrações)."""

from app.config import Settings
from app.scheduler import JOBS, JobContext, make_context
from app.connectors.fixture import FixtureConnector
from app.services import integrations, tiktok
from app.store.users import put_setting


CHANNELS = [n for n in integrations.NAMES if n != "shopee"]


def test_a_new_account_starts_with_every_channel_off_and_switches_persist(client, db):
    body = client.get("/api/integrations").json()
    assert body["shopee"]["enabled"]  # where products come from: the hub's keys work from the first day
    assert not any(body[n]["enabled"] for n in CHANNELS)
    assert "connected" in body["pinterest"] and "pina" not in str(body)  # flags only, no secrets
    assert client.put("/api/integrations/telegram", json={"enabled": True}).json()["telegram"]["enabled"] is True
    assert client.put("/api/integrations/nope", json={"enabled": True}).status_code == 404


def test_accounts_made_before_keep_their_channels_on(db):  # no saved switch: on, as it always was
    assert all(integrations.enabled(db, n) for n in CHANNELS if n != "tiktok")


def test_switched_off_channels_leave_publishing(person):
    s = Settings()
    integrations.set_enabled(person, "telegram", True)
    put_setting(person, "telegram_channel", {"chat_id": "-1001"})  # their own channel: there is no server one
    assert set(make_context(s, person).publishers) == {"telegram"}
    integrations.set_enabled(person, "telegram", False)
    assert make_context(s, person).publishers == {}


def test_tiktok_switch_keeps_the_chosen_mode(db):
    tiktok.set_mode(db, "inbox")
    integrations.set_enabled(db, "tiktok", False)
    assert tiktok.mode(db) == "off" and tiktok.settings(db) == {"enabled": False, "mode": "inbox"}
    integrations.set_enabled(db, "tiktok", True)
    assert tiktok.mode(db) == "inbox"


def test_older_saved_tiktok_mode_off_reads_as_disabled(db):
    put_setting(db, "tiktok", {"mode": "off"})
    assert tiktok.settings(db) == {"enabled": False, "mode": "direct"}


def test_shopee_off_pauses_offer_search_and_commission_import(db):
    integrations.set_enabled(db, "shopee", False)
    ctx = JobContext(connector=FixtureConnector())
    assert "switched off" in JOBS["ingest_offers"].func(db, ctx)
    assert "switched off" in JOBS["import_conversions"].func(db, ctx)
