"""People, their settings, their secrets, and the one-use login states of the connect flows."""

import time

from app.store import Db
from app.store import users
from app.store.categories import DEFAULTS


def test_first_sign_in_creates_the_person_with_defaults(fs):
    users.ensure_user(fs, "a", "a@x.com", "Ana")
    users.ensure_user(fs, "a", "a@x.com", "Ana")  # signing in again changes nothing
    doc = fs.collection("users").document("a").get().to_dict()
    assert doc["email"] == "a@x.com" and doc["drafts_per_day"] == 5
    assert users.all_uids(fs) == ["a"]
    found = [c.id for c in fs.collection("users").document("a").collection("categories").list_documents()]
    assert sorted(found) == sorted(DEFAULTS)  # the starter categories, created once


def test_settings_are_per_person(fs):
    a, b = Db(fs, "a"), Db(fs, "b")
    users.put_setting(a, "llm", {"free_enabled": False})
    assert users.get_setting(a, "llm") == {"free_enabled": False}
    assert users.get_setting(b, "llm", {"x": 1}) == {"x": 1}
    users.put_setting(a, "llm", None)
    assert users.get_setting(a, "llm") == {}


def test_secrets_live_in_private_docs(db):
    users.put_secret(db, "tiktok_tokens", {"access_token": "secret-at"})
    assert "secret-at" not in str(db.user_ref().get().to_dict())
    assert users.get_secret(db, "tiktok_tokens") == {"access_token": "secret-at"}
    users.put_secret(db, "tiktok_tokens", None)
    assert users.get_secret(db, "tiktok_tokens") == {}


def test_oauth_state_is_single_use_and_bound_to_the_provider(fs):
    users.put_oauth_state(fs, "s1", "a", "tiktok")
    assert users.take_oauth_state(fs, "s1", "youtube") is None  # wrong provider: refused, and spent
    users.put_oauth_state(fs, "s2", "a", "tiktok")
    assert users.take_oauth_state(fs, "s2", "tiktok") == "a"
    assert users.take_oauth_state(fs, "s2", "tiktok") is None


def test_oauth_state_expires_after_15_minutes(fs, monkeypatch):
    users.put_oauth_state(fs, "s", "a", "youtube")
    later = time.time() + 16 * 60
    monkeypatch.setattr(users.time, "time", lambda: later)
    assert users.take_oauth_state(fs, "s", "youtube") is None


def test_a_new_account_numbers_its_posts_from_1000(fs):
    """Shopee tracks links as <channel>-<number>: starting at 1000 keeps new posts clear of the Firestore-era ones."""
    users.ensure_user(fs, "a", "a@x.com", "Ana")
    assert Db(fs, "a").next_post_number() == 1000
