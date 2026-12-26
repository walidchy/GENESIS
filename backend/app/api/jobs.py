"""Background execution of experiments, one at a time.

An experiment already uses several worker processes, so experiments queue behind each other
on a single thread instead of competing for the same cores. Progress lives in memory; the
design, the status and the finished result live in the database.
"""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from app.experiments.runner import Cancelled, run_experiment
from app.experiments.spec import ExperimentSpec
from app.persistence.experiments import ExperimentStore

logger = logging.getLogger(__name__)


class ExperimentJobs:
    def __init__(
        self,
        store: ExperimentStore,
        workers: int,
        git_commit: str | None,
        source_modified: bool | None = None,
    ) -> None:
        self.store = store
        self._workers = workers
        self._git_commit = git_commit
        self._source_modified = source_modified
        self._queue = ThreadPoolExecutor(max_workers=1, thread_name_prefix="experiment")
        self._lock = threading.Lock()
        self._progress: dict[int, tuple[int, int]] = {}
        self._cancel: dict[int, threading.Event] = {}

    def start(self, spec: ExperimentSpec) -> dict:
        brief = self.store.create(spec)
        experiment_id = brief["id"]
        with self._lock:
            self._progress[experiment_id] = (0, len(spec.conditions) * len(spec.seeds))
            self._cancel[experiment_id] = threading.Event()
        self._queue.submit(self._run, experiment_id, spec)
        return self.describe(brief)

    def describe(self, brief: dict) -> dict:
        """A stored experiment with its live progress, if it is still waiting or running."""
        with self._lock:
            done, total = self._progress.get(
                brief["id"], (0, len(brief["conditions"]) * brief["seeds"])
            )
        if brief["status"] == "finished":
            done = total
        return {**brief, "runs_done": done, "runs_total": total}

    def cancel(self, experiment_id: int) -> bool:
        with self._lock:
            event = self._cancel.get(experiment_id)
        if event is None:
            return False
        event.set()
        return True

    def shutdown(self) -> None:
        with self._lock:
            for event in self._cancel.values():
                event.set()
        self._queue.shutdown(wait=True, cancel_futures=True)

    def _run(self, experiment_id: int, spec: ExperimentSpec) -> None:
        with self._lock:
            cancel = self._cancel[experiment_id]

        def progress(done: int, total: int) -> None:
            with self._lock:
                self._progress[experiment_id] = (done, total)

        try:
            if cancel.is_set():
                raise Cancelled
            self.store.set_status(experiment_id, "running")
            result = run_experiment(
                spec, self._workers, progress, cancel, self._git_commit, self._source_modified
            )
            self.store.save_result(experiment_id, result)
        except Cancelled:
            self.store.set_status(experiment_id, "cancelled")
        except Exception as error:  # a failed experiment must not take the queue down
            logger.exception("Experiment %s failed", experiment_id)
            self.store.set_status(experiment_id, "failed", f"{type(error).__name__}: {error}")
        finally:
            with self._lock:
                self._progress.pop(experiment_id, None)
                self._cancel.pop(experiment_id, None)
