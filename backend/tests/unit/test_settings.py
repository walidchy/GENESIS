from pathlib import Path

import pytest

from app.core.settings import Settings


def test_default_database_is_sqlite_inside_data_dir(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path, database_url=None)
    assert settings.is_sqlite
    assert settings.database_url is not None
    assert settings.database_url.endswith("/genesis.db")
    assert settings.snapshot_dir == tmp_path / "snapshots"


def test_environment_variables_override_defaults(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("GENESIS_PORT", "9123")
    monkeypatch.setenv("GENESIS_DATABASE_URL", "postgresql+psycopg://u:p@localhost/genesis")
    settings = Settings(data_dir=tmp_path)
    assert settings.port == 9123
    assert not settings.is_sqlite


def test_binds_to_localhost_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GENESIS_HOST", raising=False)
    assert Settings(_env_file=None).host == "127.0.0.1"


def test_relative_paths_resolve_against_backend_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.settings import BACKEND_DIR

    monkeypatch.setenv("GENESIS_DATA_DIR", "../data-test")
    monkeypatch.setenv("GENESIS_FRONTEND_DIST", "../frontend/dist")
    settings = Settings(_env_file=None)
    assert settings.data_dir == (BACKEND_DIR / "../data-test").resolve()
    assert settings.frontend_dist == (BACKEND_DIR / "../frontend/dist").resolve()


def test_empty_frontend_dist_disables_static_serving(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GENESIS_FRONTEND_DIST", "")
    assert Settings(_env_file=None).frontend_dist is None
