"""Hand edits to each platform's copy (the Pinterest, Social and Video tabs)."""

from tests.test_llm_api import did  # noqa: F401  (fixture)


def test_edit_social_caption_and_hashtags(client, did):  # noqa: F811
    r = client.patch(f"/api/drafts/{did}", json={"content": {"social": {"caption": "Achei! Olha que gaveta.", "hashtags": ["casa", "#cozinha"]}}})
    assert r.status_code == 200
    assert r.json()["content"]["social"] == {"caption": "Achei! Olha que gaveta.", "hashtags": ["#casa", "#cozinha"]}
    texts = client.get(f"/api/drafts/{did}/texts").json()
    assert texts["instagram"].startswith("Achei! #publi Olha que gaveta.")


def test_edit_kicker_shows_in_telegram(client, did):  # noqa: F811
    client.patch(f"/api/drafts/{did}", json={"content": {"message": {"kicker": "Achado do dia"}}})
    assert client.get(f"/api/drafts/{did}/preview").json()["html"].startswith("ACHADO DO DIA")


def test_content_edits_are_validated(client, did):  # noqa: F811
    for body, word in [
        ({"nope": {"x": "y"}}, "unknown section"),
        ({"social": {"nope": "y"}}, "can't be edited"),
        ({"message": {"headline": "y"}}, "can't be edited"),  # the headline field does that
        ({"video": {"on_screen_hook": "x" * 51}}, "longer than 50"),
        ({"pinterest": {"title": "  "}}, "cannot be empty"),
    ]:
        r = client.patch(f"/api/drafts/{did}", json={"content": body})
        assert r.status_code == 422 and word in r.json()["detail"], body


def test_draft_lists_its_editable_content(client, did):  # noqa: F811
    d = client.get("/api/drafts?status=pending").json()[0]
    assert set(d["content"]) == {"message", "pinterest", "social", "video"}
