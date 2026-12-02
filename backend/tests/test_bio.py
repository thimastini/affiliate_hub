"""The public link-in-bio page (services/bio.py): static, escaped, only https links."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.models import Draft, Product
from app.services import bio
from tests.test_llm_api import did  # noqa: F401  (fixture)

NOW = datetime(2026, 12, 1, 15, tzinfo=UTC)


def item(**kw):
    base = dict(number=42, name="Organizador de gaveta", price=Decimal("29.9"), link="https://s.shopee.com.br/abc",
                image="https://down-br.img.susercontent.com/file/x", niche="Cozinha", added=NOW - timedelta(hours=1))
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


def test_copying_for_instagram_puts_the_item_on_the_page(client, session, did, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "bio_dir", str(tmp_path))
    copied = client.post(f"/api/drafts/{did}/links", json={"channel": "instagram"}).json()
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert f'id="n{copied["number"]}"' in page and copied["link"] in page.replace("&amp;", "&")
    assert (tmp_path / "assets" / "bio.css").exists() and (tmp_path / "video" / "index.html").exists()
    assert not list(tmp_path.rglob(".*.tmp"))  # atomic writes leave no temp files


def test_excluded_products_leave_the_page(client, session, did, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "bio_dir", str(tmp_path))
    n = client.post(f"/api/drafts/{did}/links", json={"channel": "instagram"}).json()["number"]
    session.get(Product, session.get(Draft, did).product_id).excluded = True
    session.commit()
    client.post("/api/bio/publish")
    assert f'id="n{n}"' not in (tmp_path / "index.html").read_text(encoding="utf-8")


def test_refresh_never_raises_and_is_off_without_bio_dir(session, tmp_path, monkeypatch):
    assert bio.refresh(session) is None  # BIO_DIR unset
    blocker = tmp_path / "file"
    blocker.write_text("x")
    monkeypatch.setattr(get_settings(), "bio_dir", str(blocker / "sub"))  # can't create a dir under a file
    assert bio.refresh(session) is None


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


def test_privacy_page_is_written_and_contact_is_optional(session, tmp_path):
    from datetime import UTC, datetime

    bio.publish(session, tmp_path, now=datetime(2026, 12, 2, 15, tzinfo=UTC))
    page = (tmp_path / "privacidade" / "index.html").read_text(encoding="utf-8")
    assert "Política de privacidade" in page and "LGPD" in page and "mailto:" not in page
    assert "Termos de uso" in (tmp_path / "termos" / "index.html").read_text(encoding="utf-8")
    assert "API do Pinterest" not in page  # the app's own API use isn't visitor data
    html = bio.render_privacy(bio.DEFAULTS | {"contact_email": 'x@y.com"><script>'}, datetime(2026, 12, 2, tzinfo=UTC))
    assert "<script>" not in html and "mailto:" not in html  # an unsafe address isn't linked
    assert 'mailto:ana@exemplo.com' in bio.render_privacy(bio.DEFAULTS | {"contact_email": "ana@exemplo.com"}, datetime(2026, 12, 2, tzinfo=UTC))


def test_contact_email_is_validated(client):
    body = {"title": "A", "subtitle": "", "whatsapp_url": "", "telegram_url": "", "public_url": "https://a.b", "contact_email": "nope"}
    assert client.put("/api/settings/bio", json=body).status_code == 422
    body["contact_email"] = "ana@exemplo.com"
    assert client.put("/api/settings/bio", json=body).status_code == 200


def test_privacy_names_the_owner_or_falls_back_to_the_page_name():
    from datetime import UTC, datetime

    when = datetime(2026, 12, 2, tzinfo=UTC)
    assert "mantida por FID Game Studio" in bio.render_privacy(bio.DEFAULTS | {"owner": "FID Game Studio"}, when)
    assert "mantida por Achadinhos" in bio.render_privacy(bio.DEFAULTS, when)
    assert "&lt;b&gt;" in bio.render_privacy(bio.DEFAULTS | {"owner": "<b>x</b>"}, when)


def test_automatic_posts_land_on_their_platform_page(session, did):  # noqa: F811
    from app.models import Post
    second = Draft(product_id=session.get(Draft, did).product_id, channel="telegram", text="x")
    session.add(second)
    session.commit()
    other = second.id

    def post(draft, channel, ext, link="https://s.shopee.com.br/a"):
        p = Post(draft_id=draft, channel=channel, external_post_id=ext, link=link, published_at=NOW)
        session.add(p)
        session.commit()
        return p.id

    ig_manual = post(did, "instagram", "manual")
    ig_auto = post(did, "instagram", "17890")  # same draft: one card, the newest
    dry = post(other, "instagram", "dry-run-abc")
    tt = post(did, "tiktok", "v_pub_1")
    yt = post(other, "youtube", "yt123")
    numbers = lambda channel: [i.number for i in bio.items(session, channel, NOW)]
    assert numbers("instagram") == [ig_auto]
    assert ig_manual not in numbers("instagram") and dry not in numbers("instagram")
    assert numbers("video") == [yt, tt]
