def test_health_ok_without_touching_the_database(client, db, monkeypatch):
    monkeypatch.setattr(db.client, "collection", lambda *a, **k: (_ for _ in ()).throw(AssertionError("read")))
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "scheduler": False}
