"""On/off switches per integration (Ajustes → Integrações)."""

from app.config import Settings
from app.scheduler import JOBS, JobContext, make_context
from app.connectors.fixture import FixtureConnector
from app.services import integrations, tiktok
from app.store.users import put_setting


def test_everything_starts_on_and_switches_persist(client, db):
    body = client.get("/api/integrations").json()
    assert all(body[n]["enabled"] for n in ("shopee", "telegram", "pinterest")) and body["tiktok"]["enabled"] is False
    assert "token" in body["pinterest"] and "pina" not in str(body)  # flags only, no secrets
    assert client.put("/api/integrations/telegram", json={"enabled": False}).json()["telegram"]["enabled"] is False
    assert client.put("/api/integrations/nope", json={"enabled": True}).status_code == 404


def test_switched_off_channels_leave_publishing(person):  # the keys' owner: the first allowed email
    s = Settings(pinterest_access_token="t", pinterest_board_id="b")
    assert set(make_context(s, person).publishers) == {"telegram", "pinterest"}
    integrations.set_enabled(person, "telegram", False)
    integrations.set_enabled(person, "pinterest", False)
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
