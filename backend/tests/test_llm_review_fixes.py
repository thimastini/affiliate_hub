"""Regression tests for the LLM writer's final review findings."""

import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from app.llm.brief import build_messages
from app.llm.openrouter import LLMError, OpenRouterClient
from app.llm.validate import check
from app.services import copywriter
from app.services.copywriter import CopyUnavailable, write_copy
from app.store import drafts
from tests.helpers import seeded_draft, set_pools
from tests.test_copywriter import FakeClient
from tests.test_llm_core import FACTS, VALID

NOW = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)


@pytest.fixture
def draft(person):
    return seeded_draft(person)



# 1. A failed regenerate must not destroy existing copy ---------------------------

def test_failed_regenerate_keeps_existing_copy_and_edits(db, draft):
    set_pools(db)
    write_copy(db, draft, FakeClient({"f1:free": VALID}), now=NOW)
    draft.headline = "Meu título editado"
    drafts.save(db, draft)
    with pytest.raises(CopyUnavailable):
        write_copy(db, draft, FakeClient({}), mode="paid", now=NOW)
    assert draft.headline == "Meu título editado"
    assert draft.content["meta"]["pool"] == "free"


def test_failed_regenerate_without_any_copy_still_gets_template(db, draft):
    set_pools(db)
    draft.content = None
    drafts.save(db, draft)
    assert write_copy(db, draft, FakeClient({}), mode="free", now=NOW) == "template"
    assert draft.content["meta"]["pool"] == "template"


def test_regenerate_endpoint_reports_failure_and_keeps_copy(client, db, draft):
    from app.api.drafts import get_llm_client as dep

    set_pools(db)
    write_copy(db, draft, FakeClient({"f1:free": VALID}), now=NOW)
    client.app.dependency_overrides[dep] = lambda: FakeClient({})
    r = client.post(f"/api/drafts/{draft.id}/regenerate", json={"pool": "paid"})
    assert r.status_code == 503
    assert "Nenhum modelo" in r.json()["detail"]
    assert drafts.get(db, draft.id).content["meta"]["pool"] == "free"


# 2. Timeouts and server errors cool a model down too ---------------------------------

@pytest.mark.parametrize("kind", ["timeout", "http"])
def test_timeouts_and_http_errors_cool_down(db, draft, kind):
    set_pools(db)
    write_copy(db, draft, FakeClient({"f1:free": LLMError(kind, "x"), "f2:free": VALID}), now=NOW)
    assert copywriter.COOLDOWNS["f1:free"] > NOW


def test_missing_model_rests_longer(db, draft):
    set_pools(db)
    write_copy(db, draft, FakeClient({"f2:free": VALID}), now=NOW)  # f1 unknown -> not_found
    assert copywriter.COOLDOWNS["f1:free"] >= NOW + timedelta(hours=1)


# 3. Free list only accepts free models; paid list only paid ones ----------------------

def test_free_list_rejects_paid_model_ids(client):
    base = {"free": ["a:free"], "paid": ["b"], "paid_enabled": True, "paid_daily_cap": 10}
    assert client.put("/api/settings/llm", json={**base, "free": ["qwen/qwen3.7-flash"]}).status_code == 422
    assert client.put("/api/settings/llm", json={**base, "paid": ["x:free"]}).status_code == 422
    assert client.put("/api/settings/llm", json=base).status_code == 200


# 4. Odd responses never crash the job ---------------------------------------------------

def make(handler):
    return OpenRouterClient("k", client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s: None)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"null"),
        httpx.Response(200, json=["not", "an", "object"]),
        httpx.Response(500, content=b"[1,2]"),
        httpx.Response(429, headers={"X-RateLimit-Reset": "9" * 400}, json={"error": {"message": "x"}}),
        httpx.Response(429, headers={"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}, json={"error": {"message": "x"}}),
    ],
)
def test_odd_responses_become_llm_errors(response):
    with pytest.raises(LLMError):
        make(lambda req: response).complete("m", build_messages(FACTS))


def test_unexpected_exception_in_a_model_call_moves_on(db, draft):
    set_pools(db)

    class Boom(FakeClient):
        def complete(self, model, messages, strict_schema=True):
            if model == "f1:free":
                raise RuntimeError("weird")
            return super().complete(model, messages, strict_schema)

    assert write_copy(db, draft, Boom({"f2:free": VALID}), now=NOW) == "free"


# Minors re-graded: second #publi via hashtags, prices in words, bare domains -----------

def test_hashtag_publi_is_rejected_after_normalising(db, draft):
    set_pools(db)
    bad = json.loads(json.dumps(VALID))
    bad["social"]["hashtags"] = ["publi", "achadinhos", "casa"]
    client = FakeClient({"f1:free": bad, "f2:free": VALID})
    assert write_copy(db, draft, client, now=NOW) == "free"
    assert draft.content["meta"]["model"] == "f2:free"


@pytest.mark.parametrize("text", ["Sai por 29 reais", "Só 30,90 reais hoje", "Veja em bit.ly/abc", "na loja shopee.com.br"])
def test_prices_in_words_and_bare_domains_are_rejected(text):
    data = json.loads(json.dumps(VALID))
    data["message"]["hook"] = text
    assert check(data)
