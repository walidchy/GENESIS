from pathlib import Path

import pytest
from sqlalchemy import inspect, select

from app.persistence.db import Database
from app.persistence.models import Experiment, Run

pytestmark = pytest.mark.integration


@pytest.fixture
def database(tmp_path: Path) -> Database:
    db = Database(f"sqlite:///{(tmp_path / 'genesis.db').as_posix()}")
    db.migrate()
    return db


def test_migrations_create_tables(database: Database) -> None:
    tables = set(inspect(database.engine).get_table_names())
    assert {"experiments", "runs", "alembic_version"} <= tables


def test_migrations_are_idempotent(database: Database) -> None:
    database.migrate()  # second upgrade to head must be a no-op
    assert database.ping()


def test_experiment_and_run_round_trip(database: Database) -> None:
    with database.session() as session:
        experiment = Experiment(name="First Life", description="", config={"seed": 1})
        experiment.runs.append(Run(seed=1, config={"seed": 1}, engine_version="0.1.0"))
        session.add(experiment)

    with database.session() as session:
        stored = session.scalars(select(Experiment)).one()
        assert stored.name == "First Life"
        assert stored.created_at is not None
        assert len(stored.runs) == 1
        assert stored.runs[0].status == "created"


def test_deleting_experiment_cascades_to_runs(database: Database) -> None:
    with database.session() as session:
        experiment = Experiment(name="tmp", description="", config={})
        experiment.runs.append(Run(seed=3, config={}, engine_version="0.1.0"))
        session.add(experiment)

    with database.session() as session:
        session.delete(session.scalars(select(Experiment)).one())

    with database.session() as session:
        assert session.scalars(select(Run)).all() == []


def test_health_reports_database(client) -> None:  # type: ignore[no-untyped-def]
    body = client.get("/api/v1/health").json()
    assert body["database"] == "ok"
    assert body["database_backend"] == "sqlite"
    assert body["status"] == "ok"
