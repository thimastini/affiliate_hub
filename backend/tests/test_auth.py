"""Sign-in with Firebase session cookies; every API call scoped to the signed-in person (Auth emulator)."""

import os
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.store import Db, drafts
from app.store.records import Draft
from app.store.users import put_oauth_state, user

HUB = "https://hub.example"
PASSWORD = "test-password-1"


@pytest.fixture
def auth_emulator(fs):
    """A clean Auth emulator; its users and tokens never leave this machine."""
    from firebase_admin import auth

    from app.auth import firebase_app

    host = os.environ["FIREBASE_AUTH_EMULATOR_HOST"]
    project = firebase_app().project_id
    httpx.delete(f"http://{host}/emulator/v1/projects/{project}/accounts").raise_for_status()

    def sign_in(email: str) -> tuple[str, str]:
        """(uid, ID token) for a verified email account."""
        user = auth.create_user(email=email, password=PASSWORD, email_verified=True, app=firebase_app())
        r = httpx.post(f"http://{host}/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=fake",
                       json={"email": email, "password": PASSWORD, "returnSecureToken": True})
        r.raise_for_status()
        return user.uid, r.json()["idToken"]

    return sign_in


@pytest.fixture
def raw_client(fs, monkeypatch):
    """The app as a browser sees it: no test override of who is signed in."""
    from app.auth import get_db
    from app.main import create_app

    monkeypatch.setattr(get_settings(), "hub_url", HUB)
    monkeypatch.setattr(get_settings(), "allowed_emails", "ana@example.com, bia@example.com")
    app = create_app(start_scheduler=False)
    app.dependency_overrides[get_db] = lambda: fs
    with TestClient(app, base_url=HUB) as c:
        yield c


def signed_in(raw_client, auth_emulator, email):
    uid, token = auth_emulator(email)
    r = raw_client.post("/api/session", json={"id_token": token})
    assert r.status_code == 200, r.text
    return uid


def test_allowed_email_gets_a_session_cookie(raw_client, auth_emulator, fs):
    uid, token = auth_emulator("ana@example.com")
    r = raw_client.post("/api/session", json={"id_token": token})
    assert r.status_code == 200 and r.json()["email"] == "ana@example.com"
    cookie = r.headers["set-cookie"]
    assert "__session=" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert raw_client.get("/api/session").json()["email"] == "ana@example.com"
    assert raw_client.get("/api/drafts").status_code == 200
    assert user(Db(fs, uid))["email"] == "ana@example.com"  # the first sign-in made the person


def test_other_emails_are_refused(raw_client, auth_emulator):
    _, token = auth_emulator("mallory@example.com")
    r = raw_client.post("/api/session", json={"id_token": token})
    assert r.status_code == 403 and "set-cookie" not in r.headers


def test_a_bad_token_is_refused(raw_client, auth_emulator):
    assert raw_client.post("/api/session", json={"id_token": "not-a-token"}).status_code == 401


def test_api_without_a_cookie_is_401(raw_client):
    assert raw_client.get("/api/drafts").status_code == 401
    assert raw_client.get("/api/session").status_code == 401
    assert raw_client.get("/api/health").status_code == 200  # the one open route


def test_cross_site_writes_are_refused(raw_client, auth_emulator):
    signed_in(raw_client, auth_emulator, "ana@example.com")
    body = {"start_hour": 9, "end_hour": 21, "interval_minutes": 30}
    evil = raw_client.put("/api/settings/posting-window", json=body, headers={"Origin": "https://evil.example"})
    assert evil.status_code == 403
    assert raw_client.put("/api/settings/posting-window", json=body, headers={"Origin": HUB}).status_code == 200


def test_signing_in_from_another_site_is_refused(raw_client, auth_emulator):
    _, token = auth_emulator("ana@example.com")
    r = raw_client.post("/api/session", json={"id_token": token}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and "set-cookie" not in r.headers


def test_people_only_see_their_own_drafts(raw_client, auth_emulator, fs):
    a = signed_in(raw_client, auth_emulator, "ana@example.com")
    theirs = drafts.save(Db(fs, a), Draft(id="", product_id="fixture_x", channel="telegram", text="t"))
    raw_client.cookies.clear()
    signed_in(raw_client, auth_emulator, "bia@example.com")
    assert raw_client.get("/api/drafts").json() == []
    assert raw_client.get(f"/api/drafts/{theirs.id}/texts").status_code == 404


def test_signing_out_ends_the_session(raw_client, auth_emulator):
    signed_in(raw_client, auth_emulator, "ana@example.com")
    cookie = raw_client.cookies.get("__session")
    time.sleep(1.1)  # Firebase compares sign-in and revocation times in whole seconds
    assert raw_client.delete("/api/session").status_code == 204
    raw_client.cookies.set("__session", cookie)  # replaying the old cookie doesn't work either
    assert raw_client.get("/api/drafts").status_code == 401


def test_oauth_callback_must_come_back_to_the_same_person(raw_client, auth_emulator, fs, monkeypatch):
    a = signed_in(raw_client, auth_emulator, "ana@example.com")
    put_oauth_state(fs, "state-for-ana", a, "youtube")
    raw_client.cookies.clear()
    signed_in(raw_client, auth_emulator, "bia@example.com")
    r = raw_client.get("/api/youtube/callback?code=c&state=state-for-ana", follow_redirects=False)
    assert r.status_code == 303 and "youtube=failed" in r.headers["location"]


def test_callback_accepts_the_cookie_on_a_plain_get(raw_client, auth_emulator, fs, monkeypatch):
    from app.api.youtube import get_http

    a = signed_in(raw_client, auth_emulator, "ana@example.com")
    put_oauth_state(fs, "state-1", a, "youtube")
    monkeypatch.setattr(get_settings(), "youtube_client_id", "cid")
    monkeypatch.setattr(get_settings(), "youtube_client_secret", "secret")

    def google(req):
        if "token" in str(req.url):
            return httpx.Response(200, json={"access_token": "at", "refresh_token": "rt", "expires_in": 3600})
        return httpx.Response(200, json={"items": [{"id": "ch1", "snippet": {"title": "Canal"}}]})

    raw_client.app.dependency_overrides[get_http] = lambda: httpx.Client(transport=httpx.MockTransport(google))
    r = raw_client.get("/api/youtube/callback?code=c&state=state-1", follow_redirects=False)
    assert r.status_code == 303 and "youtube=connected" in r.headers["location"]


def test_the_emulator_is_refused_for_a_real_project():
    """With an emulator host set, unsigned tokens are accepted: only ever for a demo- project."""
    from app.auth import guard_emulator

    with pytest.raises(RuntimeError):
        guard_emulator("fid-affiliate-hub")
    guard_emulator("demo-fid-affiliate-hub")


def test_an_oauth_return_without_a_session_goes_back_to_the_hub(raw_client):
    r = raw_client.get("/api/youtube/callback?code=c&state=s", follow_redirects=False)
    assert r.status_code == 303 and "youtube=failed" in r.headers["location"]


def test_an_email_taken_off_the_list_is_asked_to_sign_in_again(raw_client, auth_emulator, monkeypatch):
    signed_in(raw_client, auth_emulator, "ana@example.com")
    monkeypatch.setattr(get_settings(), "allowed_emails", "bia@example.com")
    assert raw_client.get("/api/drafts").status_code == 401


def test_a_deleted_accounts_cookie_is_asked_to_sign_in_again(raw_client, auth_emulator):
    signed_in(raw_client, auth_emulator, "ana@example.com")
    cookie = raw_client.cookies.get("__session")
    assert raw_client.post("/api/account/delete", json={"email": "ana@example.com"}).status_code == 204
    raw_client.cookies.set("__session", cookie)  # a tab still open, or a request already on its way
    assert raw_client.get("/api/drafts").status_code == 401
    assert raw_client.delete("/api/session").status_code == 401


def test_the_project_comes_from_either_google_variable(monkeypatch):
    """Production sets GOOGLE_CLOUD_PROJECT; `firebase emulators:exec` (CI, test.sh) sets GCLOUD_PROJECT."""
    from app.auth import project_id

    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.setenv("GCLOUD_PROJECT", "demo-x")
    assert project_id() == "demo-x"
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "demo-y")
    assert project_id() == "demo-y"
