"""Free models are off by default; paid models write the copy (decided Dec 2026)."""

from datetime import UTC, datetime

import pytest

from app.models import LlmCall, Setting
from app.services import copywriter
from app.services.copywriter import CopyUnavailable, free_availability, llm_config, write_copy
from tests.test_copywriter import FakeClient, draft, set_pools  # noqa: F401  (draft is a fixture)
from tests.test_llm_core import VALID

NOW = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)


def test_free_models_are_off_by_default(session):
    assert llm_config(session)["free_enabled"] is False


def test_a_saved_config_from_before_the_toggle_means_free_off(session):
    session.add(Setting(key="llm", value={"free": ["f1:free"], "paid": ["p1"], "paid_enabled": True, "paid_daily_cap": 100}))
    session.commit()
    assert llm_config(session)["free_enabled"] is False


def test_auto_skips_free_models_when_they_are_off(session, draft):  # noqa: F811
    set_pools(session, free_enabled=False)
    client = FakeClient({"f1:free": VALID, "p1": VALID})
    assert write_copy(session, draft, client, now=NOW) == "paid"
    assert client.calls == ["p1"]


def test_regenerate_free_is_refused_when_free_is_off(session, draft):  # noqa: F811
    set_pools(session, free_enabled=False)
    write_copy(session, draft, FakeClient({"p1": VALID}), now=NOW)
    client = FakeClient({"f1:free": VALID})
    with pytest.raises(CopyUnavailable, match="turned off"):
        write_copy(session, draft, client, mode="free", now=NOW)
    assert client.calls == []


def test_availability_reports_free_off(session):
    set_pools(session, free_enabled=False)
    assert free_availability(session, NOW) == {"enabled": False, "available": False, "available_at": None}


def test_paid_copy_raises_no_alert_while_free_is_off(client, session, draft):  # noqa: F811
    set_pools(session, free_enabled=False)
    write_copy(session, draft, FakeClient({"p1": VALID}), now=NOW)
    assert session.query(LlmCall).filter_by(pool="paid", ok=True).count() == 1
    assert client.get("/api/llm/status").json()["alert"]["count"] == 0
    set_pools_on = {**session.get(Setting, "llm").value, "free_enabled": True}
    session.get(Setting, "llm").value = set_pools_on
    session.commit()
    assert client.get("/api/llm/status").json()["alert"]["paid"] == 1


def test_settings_api_saves_the_toggle(client):
    body = {"free": ["a:free"], "paid": ["b"], "free_enabled": True, "paid_enabled": True, "paid_daily_cap": 50}
    assert client.put("/api/settings/llm", json=body).json()["free_enabled"] is True
    assert client.get("/api/settings/llm").json()["free_enabled"] is True
