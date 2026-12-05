"""The public link-in-bio page (services/bio.py): static, escaped, only https links."""

import re
import shutil
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import json

import pytest

from app.config import get_settings
from app.services import bio
from app.store import Db, drafts, posts
from app.store.records import Draft, Post
from tests.test_llm_api import did  # noqa: F401  (fixture)

NOW = datetime(2026, 12, 1, 15, tzinfo=UTC)


def item(**kw):
    base = dict(number=42, name="Organizador de gaveta", price=Decimal("29.9"), link="https://s.shopee.com.br/abc",
                image="https://down-br.img.susercontent.com/file/x", category="Cozinha", added=NOW - timedelta(hours=1))
    return bio.Item(**{**base, **kw})


def test_page_escapes_seller_text_and_drops_unsafe_urls():
    evil = item(name='<script>alert(1)</script>"><img src=x onerror=alert(1)>', image="javascript:alert(1)")
    html = bio.render(bio.DEFAULTS | {"title": "<b>Oi</b>", "whatsapp_url": "javascript:alert(1)"}, "instagram", [evil], NOW)
    assert "<script>alert" not in html and "onerror=alert(1)>" not in html
    assert "&lt;script&gt;" in html and "&lt;b&gt;Oi&lt;/b&gt;" in html
    assert "javascript:" not in html
    assert "<style" not in html and "<script>" not in html  # no inline code: the CSP stays strict


@pytest.mark.parametrize("url", ["javascript:alert(1)", "http://x.com", "https://x.com/a b", 'https://x.com/"onx', "data:text/html,x"])
def test_only_plain_https_urls_pass(url):
    assert bio._https(url) is None


def test_card_shows_number_price_and_new_badge():
    html = bio.render(bio.DEFAULTS, "instagram", [item(), item(number=7, added=NOW - timedelta(days=5))], NOW)
    assert 'id="n42"' in html and "#42</span><em>novo</em>" in html
    assert 'id="n7"' in html and "#7</span><em>" not in html
    assert 'rel="sponsored noopener"' in html and "29<sup>,90</sup>" in html


def test_pages_link_their_assets_by_content_so_a_change_skips_the_caches(tmp_path, monkeypatch):
    """Cloudflare and browsers keep assets for hours: a changed file must get a new URL, an unchanged one keeps it."""
    assets = tmp_path / "src"
    shutil.copytree(bio.ASSETS, assets)
    monkeypatch.setattr(bio, "ASSETS", assets)

    def links():
        pages = bio.render(bio.DEFAULTS, "instagram", [], NOW) + bio.render_terms(bio.DEFAULTS, NOW)
        return set(re.findall(r'assets/bio\.(?:css|js)\?v=\w+', pages))

    before = links()
    assert len(before) == 2 and links() == before
    (assets / "bio.css").write_text((assets / "bio.css").read_text() + "\n/* changed */\n")
    after = links()
    assert len(after) == 2 and after != before and {u for u in after if ".js" in u} <= before


def test_copying_for_instagram_puts_the_item_on_the_page(client, did, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "bio_dir", str(tmp_path))
    copied = client.post(f"/api/drafts/{did}/links", json={"channel": "instagram"}).json()
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert f'id="n{copied["number"]}"' in page and copied["link"] in page.replace("&amp;", "&")
    assert (tmp_path / "assets" / "bio.css").exists() and (tmp_path / "video" / "index.html").exists()
    assert not list(tmp_path.rglob(".*.tmp"))  # atomic writes leave no temp files


def test_excluded_products_leave_the_page(client, db, did, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "bio_dir", str(tmp_path))
    n = client.post(f"/api/drafts/{did}/links", json={"channel": "instagram"}).json()["number"]
    assert f'id="n{n}"' in (tmp_path / "index.html").read_text(encoding="utf-8")
    client.patch(f"/api/products/{drafts.get(db, did).product_id}", json={"excluded": True})
    assert f'id="n{n}"' not in (tmp_path / "index.html").read_text(encoding="utf-8")


def test_edited_name_and_price_reach_the_page(client, did, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "bio_dir", str(tmp_path))
    client.post(f"/api/drafts/{did}/links", json={"channel": "instagram"})
    client.patch(f"/api/drafts/{did}", json={"headline": "Kit novo", "price_override": 12.5})
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "Kit novo" in page and "12<sup>,50</sup>" in page


def test_rebuilding_the_page_reads_no_documents(client, db, did, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "bio_dir", str(tmp_path))
    client.post(f"/api/drafts/{did}/links", json={"channel": "instagram"})  # the list exists, the owner is known
    monkeypatch.setattr(db.client, "collection", lambda *a, **k: (_ for _ in ()).throw(AssertionError("read")))
    assert bio.refresh(db) == {"instagram": 1, "video": 0}


def test_a_missing_item_file_is_rebuilt_once_from_posts(client, db, did, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "bio_dir", str(tmp_path))
    n = client.post(f"/api/drafts/{did}/links", json={"channel": "instagram"}).json()["number"]
    bio.items_path(db.uid).unlink()
    assert bio.refresh(db) == {"instagram": 1, "video": 0}
    saved = json.loads(bio.items_path(db.uid).read_text(encoding="utf-8"))
    assert [i["number"] for i in saved["items"]] == [n]
    assert saved["items"][0]["price"] == str(Decimal(saved["items"][0]["price"]))  # money survives as text


def test_item_list_lives_outside_the_public_folder(db, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "bio_dir", str(tmp_path / "public"))
    assert not bio.items_path(db.uid).resolve().is_relative_to((tmp_path / "public").resolve())


def test_publishing_nothing_does_not_rewrite_the_page(client, db, tmp_path, monkeypatch):
    from app.scheduler import JOBS, make_context

    monkeypatch.setattr(get_settings(), "bio_dir", str(tmp_path))
    bio.refresh(db)
    before = (tmp_path / "index.html").stat().st_mtime_ns
    assert JOBS["publish_due"].func(db, make_context(get_settings(), db)) == "0 posts published"
    assert (tmp_path / "index.html").stat().st_mtime_ns == before


def test_only_the_page_owner_writes_the_public_page(fs, tmp_path, monkeypatch):
    from app.store.users import ensure_user

    monkeypatch.setattr(get_settings(), "bio_dir", str(tmp_path))
    ensure_user(fs, "u1", "u1@example.com", "Owner")
    ensure_user(fs, "u2", "u2@example.com", "Other")
    assert bio.refresh(Db(fs, "u2")) is None and not (tmp_path / "index.html").exists()
    assert bio.refresh(Db(fs, "u1")) is not None and (tmp_path / "index.html").exists()


def test_refresh_never_raises_and_is_off_without_bio_dir(person, tmp_path, monkeypatch):
    assert bio.refresh(person) is None  # BIO_DIR unset
    blocker = tmp_path / "file"
    blocker.write_text("x")
    monkeypatch.setattr(get_settings(), "bio_dir", str(blocker / "sub"))  # can't create a dir under a file
    assert bio.refresh(person) is None


def test_bio_settings_validate_links(client):
    body = {"title": "Achados da Ana", "subtitle": "Oi", "whatsapp_url": "http://chat.whatsapp.com/x", "telegram_url": "", "public_url": "https://achados.fiders.com.br"}
    assert client.put("/api/settings/bio", json=body).status_code == 422
    body["whatsapp_url"] = "https://chat.whatsapp.com/x"
    r = client.put("/api/settings/bio", json=body).json()
    assert r["title"] == "Achados da Ana" and r["enabled"] is False


def test_captions_just_point_to_the_bio(client, did):  # noqa: F811
    texts = client.get(f"/api/drafts/{did}/texts").json()
    assert texts["instagram"].count("🛍️ Link na bio") == 1 and "nº" not in texts["instagram"]
    assert "🛍️ Link no perfil" in texts["video_caption"]


def test_grabbys_own_page_wears_the_claw_and_other_pages_their_own_initial():
    own = bio.render({**bio.DEFAULTS, "title": "Grabby"}, "instagram", [], NOW)
    other = bio.render({**bio.DEFAULTS, "title": "Achados da Bia"}, "instagram", [], NOW)
    assert 'class="mono claw" src="assets/grabby.svg?v=' in own and 'href="assets/grabby.svg"' in own
    assert '<span class="mono" aria-hidden="true">A</span>' in other and "grabby.svg" not in other
    legal = bio.render_terms({"title": "Grabby"}, NOW)
    assert 'class="mono claw" src="../assets/grabby.svg?v=' in legal


def test_legal_pages_name_the_page_and_app_once_when_they_share_a_name():
    sub = lambda html: re.findall(r'<p class="sub">([^.]*)\.', html)  # noqa: E731
    assert sub(bio.render_privacy({"title": "Grabby"}, NOW)) == ["Grabby", "Grabby"]
    assert sub(bio.render_terms({"title": "Achadinhos"}, NOW)) == ["Achadinhos e Grabby", "Achadinhos and Grabby"]


def test_legal_pages_are_written_with_the_fixed_owner_and_contact(tmp_path):
    bio.publish({"config": {}, "items": []}, tmp_path, now=datetime(2026, 12, 2, 15, tzinfo=UTC))
    page = (tmp_path / "privacidade" / "index.html").read_text(encoding="utf-8")
    terms = (tmp_path / "termos" / "index.html").read_text(encoding="utf-8")
    assert "Política de privacidade" in page and "LGPD" in page and "Termos de uso" in terms
    assert "mantidos por FID Game Studio" in page and "indicados por FID Game Studio" in terms
    assert "Grabby" in page and "aparece como Grabby App" in page  # app name, and the name reviewers see
    for html in (page, terms):
        assert "mailto:support@fiders.com.br" in html


@pytest.mark.parametrize("title", ["Grabby", "Achadinhos da Ana"])
def test_affiliate_landing_page_is_grabbys_own_and_holds_the_csp(tmp_path, title):
    bio.publish({"config": {"title": title}, "items": []}, tmp_path, now=NOW)
    page = (tmp_path / "afiliados" / "index.html").read_text(encoding="utf-8")
    assert (tmp_path / "assets" / "afiliados.css").is_file() and (tmp_path / "assets" / "grabby-afiliados.svg").is_file()
    assert 'alt="Grabby para afiliados"' in page
    assert title == "Grabby" or title not in page  # the owner's page title never shows here
    assert f"mailto:{bio.CONTACT_EMAIL}?subject=" in page
    assert "hub.fiders" not in page  # the hub is tailnet-only
    # the Caddy CSP allows no inline style or script, and no handlers
    assert not re.search(r"style=|<style|<script|\son\w+=", page)
    # the bridge links Grabby's own deals page only when the root page is Grabby's
    assert ('<a href="../">Ver os achados</a>' in page) == (title == "Grabby")


def test_owner_and_contact_are_no_longer_settings(client):
    """Fixed in code (FID Game Studio); old saved values or old clients sending them change nothing."""
    body = {"title": "A", "subtitle": "", "whatsapp_url": "", "telegram_url": "", "public_url": "https://a.b",
            "owner": "<b>x</b>", "contact_email": "nope"}
    saved = client.put("/api/settings/bio", json=body)
    assert saved.status_code == 200 and "owner" not in saved.json() and "contact_email" not in saved.json()
    html = bio.render_privacy(bio.DEFAULTS | {"owner": "Outro", "contact_email": "x@y.com"}, datetime(2026, 12, 2, tzinfo=UTC))
    assert "Outro" not in html and "x@y.com" not in html and "FID Game Studio" in html


def test_automatic_posts_land_on_their_platform_page(client, db, did):  # noqa: F811
    other = drafts.save(db, Draft(id="", product_id=drafts.get(db, did).product_id, channel="telegram", text="x")).id

    def post(draft, channel, ext, link="https://s.shopee.com.br/a"):
        p = posts.create(db, Post(number=0, draft_id=draft, channel=channel, external_post_id=ext, link=link,
                                  published_at=NOW, title="Kit", price=Decimal("10")))
        bio.add_post(db, p)
        return p.number

    ig_manual = post(did, "instagram", "manual")
    ig_auto = post(did, "instagram", "17890")  # same draft: one card, the newest
    dry = post(other, "instagram", "dry-run-abc")
    tt = post(did, "tiktok", "v_pub_1")
    yt = post(other, "youtube", "yt123")
    data = json.loads(bio.items_path(db.uid).read_text(encoding="utf-8"))
    numbers = lambda channel: [i.number for i in bio.items(data, channel, NOW)]
    assert numbers("instagram") == [ig_auto]
    assert ig_manual not in numbers("instagram") and dry not in numbers("instagram")
    assert numbers("video") == [yt, tt]


def test_privacy_covers_the_hub_app_and_its_connected_accounts():
    """Pinterest denies apps whose policy doesn't describe them (re-application, Dec 2026)."""
    html = bio.render_privacy(bio.DEFAULTS, datetime(2026, 12, 2, tzinfo=UTC))
    pt, en = html.split('<section id="en"')
    for section in (pt, en):  # reviewers read the English, so it covers everything the Portuguese does
        for must in ("Grabby", "Grabby App", "FID Game Studio", "Google", "Firebase",
                     "Shopee", "Telegram", "Pinterest", "Instagram", "Facebook", "Threads", "TikTok", "YouTube",
                     "Desconectar", "90", "mailto:support@fiders.com.br"):
            assert must in section, must
    assert "Privacy policy" in en and "We never sell" in en
    assert "Firestore" not in html  # everything lives on our server now; Firebase only signs people in


def test_privacy_describes_access_in_plain_words_not_scope_names():
    html = bio.render_privacy(bio.DEFAULTS, datetime(2026, 12, 2, tzinfo=UTC))
    for scope in ("pins:write", "boards:read", "instagram_content_publish", "video.publish", "<code>"):
        assert scope not in html, scope


def test_legal_pages_describe_the_app_for_any_creator_and_how_to_revoke_pinterest():
    when = datetime(2026, 12, 2, tzinfo=UTC)
    privacy, terms = bio.render_privacy(bio.DEFAULTS, when), bio.render_terms(bio.DEFAULTS, when)
    for html in (privacy, terms):
        assert "criadores aprovados" not in html and "approved creators" not in html
    assert "Settings → Security → Apps logins" in privacy and "Segurança → Logins em apps" in privacy


def test_privacy_has_what_youtube_and_google_require():
    """YouTube Developer Policies III.A.2: say the app uses YouTube API Services, link Google's privacy
    policy, and say where to revoke access."""
    html = bio.render_privacy(bio.DEFAULTS, datetime(2026, 12, 2, tzinfo=UTC))
    for section in html.split('<section id="en"'):
        assert "YouTube API Services" in section
        assert 'href="https://policies.google.com/privacy"' in section
        assert 'href="https://security.google.com/settings/security/permissions"' in section


def test_terms_cover_the_hub_app():
    html = bio.render_terms(bio.DEFAULTS, datetime(2026, 12, 2, tzinfo=UTC))
    for must in ("Grabby", "FID Game Studio", "aprova", "Pinterest", "Facebook", "Threads", "#publi",
                 'lang="en"', "Terms of use", "approve each post"):
        assert must in html, must
    for section in html.split('<section id="en"'):  # YouTube Developer Policies III.A.1
        assert 'href="https://www.youtube.com/t/terms"' in section


def test_legal_pages_switch_language_in_tabs_and_never_link_the_private_hub():
    """The hub is reachable only inside the Tailnet: a public link to it would look broken to reviewers."""
    when = datetime(2026, 12, 2, tzinfo=UTC)
    for html in (bio.render_privacy(bio.DEFAULTS, when), bio.render_terms(bio.DEFAULTS, when)):
        assert get_settings().hub_url not in html and "hub.fiders.com.br" not in html
        assert '<a href="#pt"' in html and '<a href="#en"' in html  # the tabs; #en opens English directly
        assert '<section id="pt"' in html and '<section id="en" lang="en"' in html
        assert "English below" not in html and "<script" not in html  # tabs work with CSS only (strict CSP)


def test_each_language_opens_with_a_short_summary():
    when = datetime(2026, 12, 2, tzinfo=UTC)
    for html, promise in ((bio.render_privacy(bio.DEFAULTS, when), "nada é publicado sem a sua aprovação"),
                          (bio.render_terms(bio.DEFAULTS, when), "você aprova cada post")):
        pt, en = html.split('<section id="en"')
        assert '<aside class="tag-summary"' in pt and '<aside class="tag-summary"' in en
        assert promise in pt and "In short" in en
        assert '<a class="brand" href="../">' in html  # the mark leads back to the deals page


def _click(number, status=204, method="POST"):
    return json.dumps({"msg": "handled request", "request": {"method": method, "uri": f"/c/{number}"}, "status": status})


def test_clicks_are_counted_from_caddys_log_including_rolled_files(fs, tmp_path, monkeypatch):
    import gzip

    from app.store.users import ensure_user

    ensure_user(fs, "u1", "u1@example.com", "Owner")
    ensure_user(fs, "u2", "u2@example.com", "Other")
    (tmp_path / "clicks.log").write_text(
        "\n".join([_click(7), _click(7), _click(8), _click(9, status=405, method="GET"), "not json", _click("x")]) + "\n"
    )
    with gzip.open(tmp_path / "clicks-2026-11-30T10-00-00.000.log.gz", "wt") as f:
        f.write(_click(7) + "\n")
    monkeypatch.setattr(get_settings(), "click_log_dir", str(tmp_path))
    assert bio.clicks(Db(fs, "u1")) == {7: 3, 8: 1}
    assert bio.clicks(Db(fs, "u2")) == {}  # only the page owner's page is logged


def test_clicks_are_empty_without_a_log_folder(person, tmp_path, monkeypatch):
    assert bio.clicks(person) == {}
    monkeypatch.setattr(get_settings(), "click_log_dir", str(tmp_path / "missing"))
    assert bio.clicks(person) == {}


def test_posts_list_carries_page_clicks(client, did, monkeypatch):  # noqa: F811
    client.post(f"/api/drafts/{did}/links", json={"channel": "instagram"})
    number = client.get("/api/posts").json()[0]["id"]
    monkeypatch.setattr(bio, "clicks", lambda db: {number: 5})
    assert client.get("/api/posts").json()[0]["page_clicks"] == 5


def test_page_script_counts_card_clicks_on_its_own_site():
    js = (bio.ASSETS / "bio.js").read_text()
    assert 'sendBeacon("/c/"' in js
