from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app

pytestmark = pytest.mark.integration


@pytest.fixture
def spa_client(tmp_path: Path) -> TestClient:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>GENESIS SPA</html>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("do not serve", encoding="utf-8")
    settings = Settings(
        environment="test",
        data_dir=tmp_path / "data",
        database_url=f"sqlite:///{(tmp_path / 'db.sqlite').as_posix()}",
        frontend_dist=dist,
    )
    with TestClient(create_app(settings)) as client:
        yield client


def test_serves_index_and_assets(spa_client: TestClient) -> None:
    assert "GENESIS SPA" in spa_client.get("/").text
    assert spa_client.get("/assets/app.js").text == "console.log(1)"


def test_client_routes_fall_back_to_index(spa_client: TestClient) -> None:
    response = spa_client.get("/lab/run/3")
    assert response.status_code == 200
    assert "GENESIS SPA" in response.text


def test_api_routes_are_not_shadowed(spa_client: TestClient) -> None:
    assert spa_client.get("/api/v1/health").json()["service"] == "genesis"
    missing = spa_client.get("/api/v1/unknown")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_path_traversal_is_rejected(spa_client: TestClient) -> None:
    response = spa_client.get("/..%2Fsecret.txt")
    assert "do not serve" not in response.text
