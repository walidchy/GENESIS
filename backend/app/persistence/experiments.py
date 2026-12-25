"""Repository for multi-seed experiments: the design, its status and every finished run.

An experiment row holds the design (``config``) and, once finished, the per-condition
statistics and provenance (``summary``). Each (condition, seed) cell is a ``Run`` row with its
own config, state hash and outcomes, so a result can be audited run by run.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.experiments.spec import ExperimentSpec
from app.persistence.db import Database
from app.persistence.models import Experiment, Run, utcnow

ACTIVE = ("queued", "running")


def _brief(row: Experiment) -> dict[str, Any]:
    spec = row.config
    return {
        "id": row.id,
        "name": row.name,
        "question": row.description,
        "status": row.status,
        "error": row.error,
        "conditions": [condition["label"] for condition in spec["conditions"]],
        "seeds": len(spec["seeds"]),
        "ticks": spec["ticks"],
        "primary_outcome": spec["primary_outcome"],
        "created_at": row.created_at.isoformat(timespec="seconds"),
    }


class ExperimentStore:
    def __init__(self, database: Database) -> None:
        self._db = database

    def create(self, spec: ExperimentSpec) -> dict[str, Any]:
        with self._db.session() as session:
            row = Experiment(
                name=spec.name,
                description=spec.question,
                preset_key=spec.preset,
                config=spec.model_dump(mode="json"),
                status="queued",
            )
            session.add(row)
            session.flush()
            return _brief(row)

    def set_status(self, experiment_id: int, status: str, error: str | None = None) -> None:
        with self._db.session() as session:
            row = session.get(Experiment, experiment_id)
            if row is not None:
                row.status, row.error = status, error

    def save_result(self, experiment_id: int, result: dict[str, Any]) -> None:
        """Store a finished experiment: one row per run, the rest as the summary."""
        configs = {
            (label, seed): config.model_dump(mode="json")
            for label, seed, config in ExperimentSpec.model_validate(result["spec"]).configs()
        }
        provenance = result["provenance"]
        with self._db.session() as session:
            row = session.get(Experiment, experiment_id)
            if row is None:  # deleted while it was running
                return
            row.status, row.error = "finished", None
            row.summary = {k: v for k, v in result.items() if k not in ("runs", "spec")}
            now = utcnow()
            for run in result["runs"]:
                session.add(
                    Run(
                        experiment_id=experiment_id,
                        seed=run["seed"],
                        mode="batch",
                        status="extinct" if run["extinct_at"] is not None else "finished",
                        tick=run["ticks_run"],
                        label=run["condition"],
                        config=configs[(run["condition"], run["seed"])],
                        engine_version=provenance["engine_version"],
                        algorithm_versions={"numpy": provenance["numpy"]},
                        git_commit=provenance["git_commit"],
                        results=run,
                        started_at=now,
                        finished_at=now,
                    )
                )

    def get(self, experiment_id: int) -> dict[str, Any] | None:
        with self._db.session() as session:
            row = session.get(Experiment, experiment_id)
            return None if row is None else {**_brief(row), "spec": row.config}

    def result(self, experiment_id: int) -> dict[str, Any] | None:
        """The full result of a finished experiment, exactly as the runner returned it."""
        with self._db.session() as session:
            row = session.get(Experiment, experiment_id)
            if row is None or row.status != "finished" or row.summary is None:
                return None
            runs = session.scalars(
                select(Run).where(Run.experiment_id == experiment_id).order_by(Run.id)
            ).all()
            return {**row.summary, "spec": row.config, "runs": [run.results for run in runs]}

    def list(self) -> list[dict[str, Any]]:
        with self._db.session() as session:
            rows = session.scalars(select(Experiment).order_by(Experiment.id.desc())).all()
            return [_brief(row) for row in rows]

    def delete(self, experiment_id: int) -> bool:
        with self._db.session() as session:
            row = session.get(Experiment, experiment_id)
            if row is None:
                return False
            session.delete(row)
            return True

    def interrupt_unfinished(self) -> int:
        """Mark experiments a previous process left queued or running. Returns how many."""
        with self._db.session() as session:
            rows = session.scalars(select(Experiment).where(Experiment.status.in_(ACTIVE))).all()
            for row in rows:
                row.status = "interrupted"
                row.error = "The server stopped before this experiment finished."
            return len(rows)
