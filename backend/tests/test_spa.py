from fastapi.testclient import TestClient

from app.main import create_app


def test_spa_fallback(tmp_path):
    (tmp_path / "index.html").write_text("<html>hub</html>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    app = create_app(start_scheduler=False, migrate=False, static_dir=str(tmp_path))
    with TestClient(app) as c:
        assert c.get("/rascunhos").text == "<html>hub</html>"
        assert c.get("/").text == "<html>hub</html>"
        assert c.get("/assets/app.js").text == "console.log(1)"
        r = c.get("/api/nope")
        assert r.status_code == 404
        assert r.json() == {"detail": "Not Found"}


def test_no_static_dir_is_fine(tmp_path):
    app = create_app(start_scheduler=False, migrate=False, static_dir=str(tmp_path / "missing"))
    with TestClient(app) as c:
        assert c.get("/rascunhos").status_code == 404
