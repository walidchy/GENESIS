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


# -- experiment store ---------------------------------------------------------------------
def _spec():  # type: ignore[no-untyped-def]
    from app.experiments.spec import ExperimentSpec

    return ExperimentSpec.model_validate(
        {
            "name": "Stored",
            "question": "Is a finished experiment stored exactly?",
            "base": {
                "world": {"width": 300, "height": 300},
                "organisms": {"initial_population": 20, "max_population": 100},
            },
            "conditions": [
                {"label": "a", "overrides": {"resources.initial_food": 30}},
                {"label": "b", "overrides": {"resources.initial_food": 150}},
            ],
            "seeds": [1, 2],
            "ticks": 60,
            "series_points": 4,
        }
    )


def test_experiment_store_round_trips_a_finished_result(database: Database) -> None:
    from app.experiments.runner import run_experiment
    from app.persistence.experiments import ExperimentStore

    store = ExperimentStore(database)
    created = store.create(_spec())
    assert created["status"] == "queued"
    assert created["conditions"] == ["a", "b"]
    assert store.result(created["id"]) is None  # nothing to show before it finishes

    result = run_experiment(_spec(), workers=1, git_commit="abc123")
    store.save_result(created["id"], result)
    stored = store.result(created["id"])
    assert stored == result  # JSON in the database equals what the runner returned
    assert store.get(created["id"])["status"] == "finished"
    with database.session() as session:
        runs = session.query(Run).order_by(Run.id).all()
        assert [(r.label, r.seed, r.mode) for r in runs] == [
            ("a", 1, "batch"), ("a", 2, "batch"), ("b", 1, "batch"), ("b", 2, "batch"),
        ]  # fmt: skip
        assert runs[0].config["resources"]["initial_food"] == 30
        assert runs[2].config["seed"] == 1
        assert runs[0].git_commit == "abc123"
    assert [e["id"] for e in store.list()] == [created["id"]]
    assert store.delete(created["id"])
    assert not store.delete(created["id"])
    with database.session() as session:
        assert session.query(Run).count() == 0


def test_unfinished_experiments_are_marked_after_a_restart(database: Database) -> None:
    from app.persistence.experiments import ExperimentStore

    store = ExperimentStore(database)
    first, second = store.create(_spec()), store.create(_spec())
    store.set_status(first["id"], "running")
    store.set_status(second["id"], "failed", "boom")
    assert store.interrupt_unfinished() == 1
    assert store.get(first["id"])["status"] == "interrupted"
    assert store.get(second["id"])["error"] == "boom"
    assert store.get(999) is None
