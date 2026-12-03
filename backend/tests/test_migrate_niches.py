"""The one-time move from niches to Shopee categories."""

import json
from decimal import Decimal
from pathlib import Path

from app.config import get_settings
from app.connectors.base import Offer
from app.services import bio
from app.store import categories
from app.store.records import Category
from scripts import migrate_niches


def offer(n: int, l1: int) -> Offer:
    return Offer(external_id=str(n), title=f"p{n}", url="https://x", image_url="", price=Decimal(10), rating=4.8,
                 sales=100, shop_name="s", commission_rate=Decimal("0.1"), extra_commission_rate=Decimal(0),
                 category_ids=(l1, l1 + 1000))


class StubShopee:
    def __init__(self, by_keyword):
        self.by_keyword = by_keyword

    def fetch_offers(self, keyword, page, **_):
        return self.by_keyword.get(keyword, []), False  # (offers, has_next), as the real connectors return


def niche(db, nid, name, keywords=(), enabled=True, mood=None):
    db.col("niches").document(nid).set({"name": name, "keywords": list(keywords), "enabled": enabled, "mood": mood})


def run(db, connector=None, dry_run=False):
    return migrate_niches.migrate(db.client, db.uid, lambda uid: connector, dry_run)


def setup(db):
    categories.seed_shared_if_empty(db.client)


def test_default_niches_map_by_the_fixed_table(db):
    setup(db)
    niche(db, "a", "Relógios", ["relógio smart"], enabled=False, mood="jazz")
    summary = run(db)
    (cat,) = categories.of(db)
    assert (cat.id, cat.keywords, cat.enabled, cat.mood) == ("100534", ["relógio smart"], False, "jazz")
    assert summary["categories"] == {"Relógios": categories.name(db.client, "100534")}
    assert len(migrate_niches.DEFAULT_MAP) == 16


def test_two_niches_on_one_category_merge_keywords_and_keep_on(db):
    setup(db)
    niche(db, "a", "Casa e Decoração", ["organizador", "porta temperos"], enabled=False, mood="lofi")
    niche(db, "b", "casa e decoracao", ["organizador", "toalha"], enabled=True, mood="pop")  # matched by name
    run(db)
    (cat,) = categories.of(db)
    assert (cat.id, cat.keywords, cat.enabled, cat.mood) == ("100636", ["organizador", "porta temperos", "toalha"], True, "lofi")


def test_an_unknown_niche_goes_to_its_keyword_results_majority(db):
    setup(db)
    niche(db, "a", "Achados fitness", ["garrafa", "luva"])
    shopee = StubShopee({"garrafa": [offer(1, 100637), offer(2, 100637)], "luva": [offer(3, 100637), offer(4, 100630)]})
    summary = run(db, shopee)
    assert [c.id for c in categories.of(db)] == ["100637"]
    assert summary["skipped"] == []


def test_an_unmappable_niche_is_skipped_and_niches_are_kept(db):
    setup(db)
    niche(db, "a", "Beleza", ["batom"])
    niche(db, "b", "Coisas", ["x"])  # no keys: no keyword lookup
    niche(db, "c", "Empate", ["y"])
    db.col("products").document("p1").set({"niche_id": "b", "title": "t"})
    tie = StubShopee({"y": [offer(1, 100630), offer(2, 100631)]})
    summary = run(db, None)
    assert summary["skipped"] == ["Coisas", "Empate"]
    assert summary["niches_deleted"] is False
    assert db.col("niches").document("b").get().exists
    assert not db.col("niches").document("a").get().exists  # the mapped one is done; only the skipped ones wait
    assert db.col("products").document("p1").get().to_dict()["niche_id"] == "b"
    assert run(db, tie)["skipped"] == ["Coisas", "Empate"]
    assert [c.id for c in categories.of(db)] == ["100630"]


def test_a_rerun_with_niches_left_keeps_changes_made_in_the_new_screen(db):
    setup(db)
    niche(db, "a", "Beleza", ["batom"])
    niche(db, "b", "Coisas", ["x"])
    run(db)
    categories.save(db, [Category(id="100630", enabled=False, keywords=[])])  # switched off, keyword deleted
    run(db)
    (cat,) = categories.of(db)
    assert (cat.enabled, cat.keywords) == (False, [])


def test_labels_nothing_maps_wait_until_every_niche_is_mapped(db):
    setup(db)
    niche(db, "a", "Beleza", ["batom"])
    niche(db, "b", "Coisas", ["x"])
    db.col("posts").document("1").set({"niche": "Beleza"})
    db.col("posts").document("2").set({"niche": "Nicho apagado"})
    run(db)
    assert db.col("posts").document("1").get().to_dict() == {"category": "Beleza"}
    assert db.col("posts").document("2").get().to_dict() == {"niche": "Nicho apagado"}  # a later run may still map it


def test_backup_keeps_niches_from_earlier_runs(db):
    setup(db)
    niche(db, "a", "Beleza", ["batom"])
    niche(db, "b", "Coisas", ["x"])
    run(db)
    run(db, StubShopee({"x": [offer(1, 100636)]}))
    backup = Path(get_settings().data_dir) / "migrations" / f"niches-{db.uid}.json"
    assert sorted(n["id"] for n in json.loads(backup.read_text(encoding="utf-8"))) == ["a", "b"]


def test_a_card_added_while_the_migration_runs_is_kept(db, monkeypatch):
    setup(db)
    niche(db, "a", "Beleza", ["batom"])
    db.col("posts").document("1").set({"niche": "Beleza"})
    path = bio.items_path(db.uid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"config": {}, "items": [{"number": 1, "page": "instagram", "niche": "Beleza"}]}), encoding="utf-8")
    real = migrate_niches._commit

    def commit_while_a_post_goes_out(client, writes):
        data = json.loads(path.read_text(encoding="utf-8"))
        data["items"].append({"number": 2, "page": "instagram", "category": "Pets"})
        path.write_text(json.dumps(data), encoding="utf-8")
        real(client, writes)

    monkeypatch.setattr(migrate_niches, "_commit", commit_while_a_post_goes_out)
    run(db)
    items = json.loads(path.read_text(encoding="utf-8"))["items"]
    assert sorted((i["number"], i["category"]) for i in items) == [(1, "Beleza"), (2, "Pets")]


def test_products_posts_conversions_and_bio_cards_are_renamed(db):
    setup(db)
    niche(db, "a", "Animais Domésticos", ["cama pet"])
    db.col("products").document("p1").set({"niche_id": "a", "title": "Cama", "pinned": True, "excluded": False})
    db.col("posts").document("1").set({"niche": "Animais Domésticos", "title": "Cama"})
    db.col("posts").document("2").set({"niche": "Nicho apagado", "title": "Outro"})
    db.col("conversions").document("o1").set({"niche": "Animais Domésticos", "commission": "1"})
    path = bio.items_path(db.uid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"config": {}, "items": [{"number": 1, "page": "instagram", "niche": "Animais Domésticos"}]}), encoding="utf-8")
    summary = run(db)
    pet = categories.name(db.client, "100631")
    product = db.col("products").document("p1").get().to_dict()
    assert (product.get("category_id"), "niche_id" in product, product["pinned"]) == ("100631", False, True)
    assert db.col("posts").document("1").get().to_dict() == {"category": pet, "title": "Cama"}
    assert db.col("posts").document("2").get().to_dict() == {"category": "Nicho apagado", "title": "Outro"}  # label kept
    assert db.col("conversions").document("o1").get().to_dict() == {"category": pet, "commission": "1"}
    assert json.loads(path.read_text(encoding="utf-8"))["items"] == [{"number": 1, "page": "instagram", "category": pet}]
    assert (summary["products"], summary["posts"], summary["conversions"], summary["bio_cards"]) == (1, 2, 1, 1)
    assert summary["niches_deleted"] is True and not list(db.col("niches").stream())


def test_dry_run_changes_nothing(db):
    setup(db)
    niche(db, "a", "Beleza", ["batom"])
    db.col("products").document("p1").set({"niche_id": "a"})
    db.col("posts").document("1").set({"niche": "Beleza"})
    summary = run(db, dry_run=True)
    assert (summary["categories"], summary["products"], summary["posts"]) == ({"Beleza": "Beleza"}, 1, 1)
    assert categories.of(db) == []
    assert db.col("niches").document("a").get().exists
    assert db.col("products").document("p1").get().to_dict() == {"niche_id": "a"}
    assert db.col("posts").document("1").get().to_dict() == {"niche": "Beleza"}
    assert not (Path(get_settings().data_dir) / "migrations").exists()


def test_running_twice_changes_nothing_more(db):
    setup(db)
    niche(db, "a", "Beleza", ["batom"])
    db.col("products").document("p1").set({"niche_id": "a"})
    run(db)
    before = categories.of(db)
    again = run(db)
    assert categories.of(db) == before
    assert (again["categories"], again["products"], again["posts"], again["conversions"], again["bio_cards"]) == ({}, 0, 0, 0, 0)


def test_niches_are_backed_up_before_delete(db):
    setup(db)
    niche(db, "a", "Beleza", ["batom"], mood="pop")
    run(db)
    backup = Path(get_settings().data_dir) / "migrations" / f"niches-{db.uid}.json"
    assert json.loads(backup.read_text(encoding="utf-8")) == [
        {"id": "a", "name": "Beleza", "keywords": ["batom"], "enabled": True, "mood": "pop"}]


def test_one_failing_account_doesnt_stop_the_others(fs, monkeypatch, capsys):
    from app.store import Db

    categories.seed_shared_if_empty(fs)
    for uid in ("a", "b"):
        fs.collection("users").document(uid).set({"email": f"{uid}@example.com"})
        niche(Db(fs, uid), "n", "Beleza", ["batom"])

    def migrate(client, uid, connector_for, dry_run):
        if uid == "a":
            raise RuntimeError("Shopee 10030")
        return {"uid": uid}

    monkeypatch.setattr(migrate_niches, "migrate", migrate)
    monkeypatch.setattr("app.auth.get_firestore", lambda: fs)
    monkeypatch.setattr("sys.argv", ["migrate_niches", "--dry-run"])
    migrate_niches.main()
    out = capsys.readouterr().out
    assert '"error": "Shopee 10030"' in out and '{"uid": "b"}' in out
