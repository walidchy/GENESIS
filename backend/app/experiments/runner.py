"""Run an experiment headless: every (condition, seed) cell is one independent simulation.

Cells run in worker processes, because the engine holds the interpreter lock while it steps.
A cell is sent as JSON and answered as plain data, so nothing is pickled but text and dicts.
The same spec gives the same results whatever the number of workers: each run depends only on
its own config and seed, and results are returned in the spec's order.
"""

from __future__ import annotations

import csv
import io
import json
import multiprocessing
import os
import platform
import threading
import time
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from datetime import UTC, datetime
from math import sqrt

import numpy as np

from app.analytics import stats
from app.analytics.compare import compare_groups, p_text
from app.analytics.distributions import t_ppf
from app.analytics.metrics import KEY_TRAITS
from app.analytics.survival import kaplan_meier, log_rank
from app.experiments.outcomes import OUTCOMES, measure_all
from app.experiments.spec import ExperimentSpec
from app.simulation.config import SimulationConfig
from app.simulation.engine import Engine
from app.version import ENGINE_VERSION

SERIES = ("population", "hunters", "food", "mean_pairwise_distance", "marked_share", *KEY_TRAITS)
# Quantities that describe organisms: they have no value when nobody is alive.
OF_THE_LIVING = frozenset({"mean_pairwise_distance", "marked_share", *KEY_TRAITS})
# Quantities with a ceiling, by the name they have as an outcome and as a series: a share
# cannot pass one. Nothing the runner records can fall below zero.
AT_MOST: dict[str, float] = {"marked_share": 1.0}
# 2: a world is simulated to its last tick even after its population died out. Before, the run
#    stopped there and the rest of its series was filled with zeros.
RESULT_VERSION = 2


class Cancelled(Exception):
    """The caller asked the experiment to stop before every run had finished."""


def _series(history: list[dict], ticks: int, interval: int, points: int) -> dict[str, list]:
    """The run on a fixed tick grid, so runs of one experiment line up sample by sample.

    Every value is one the engine recorded. After an extinction the counts are those of the
    empty world (nobody, and the food that regrew) and the quantities that describe organisms
    are ``None``: a trait or a diversity has no value in an empty population.
    """
    grid = np.arange(0, ticks + 1, interval)
    if grid.size > points:
        grid = grid[np.unique(np.linspace(0, grid.size - 1, points).round().astype(int))]
    by_tick = {record["tick"]: record for record in history}
    columns: dict[str, list] = {"tick": [int(t) for t in grid], **{name: [] for name in SERIES}}
    for tick in columns["tick"]:
        record = by_tick.get(tick)
        alive = record is not None and record["population"] > 0
        for name in SERIES:
            if record is None or (name in OF_THE_LIVING and not alive):
                value = None
            elif name in KEY_TRAITS:
                value = round(record["trait_means"][name], 5)
            else:
                value = round(record[name], 5) if isinstance(record[name], float) else record[name]
            columns[name].append(value)
    return columns


_stop_event = None  # in a worker process: the experiment's shared stop flag
CHECK_EVERY = 32  # ticks between looks at the stop flag


def _init_worker(event) -> None:  # type: ignore[no-untyped-def]
    global _stop_event
    _stop_event = event


def run_once(payload: str, should_stop: Callable[[], bool] | None = None) -> dict:
    """Run one cell. ``payload`` is JSON: condition, seed, ticks, points and the full config.

    The world is simulated to its last tick even when nobody is left in it: food regrows and
    scheduled events still happen, so what a result holds after an extinction is what the
    world held, never a filler value. An empty world costs almost nothing to step.

    Raises :class:`Cancelled` within ``CHECK_EVERY`` ticks of the stop flag being raised.
    """
    if should_stop is None and _stop_event is not None:
        should_stop = _stop_event.is_set
    job = json.loads(payload)
    config = SimulationConfig.model_validate(job["config"])
    engine = Engine(config)
    started = time.perf_counter()
    extinct_at = None
    for tick in range(job["ticks"]):
        if should_stop is not None and tick % CHECK_EVERY == 0 and should_stop():
            raise Cancelled
        engine.step()
        if extinct_at is None and len(engine.population) == 0 and not engine.queued_events:
            extinct_at = engine.tick  # the first time the population died out
    seconds = time.perf_counter() - started
    living = [record for record in engine.history if record["population"] > 0]
    final = dict(engine.latest)
    if final["tick"] != engine.tick:  # the last tick fell between two samples
        final = {
            **final,
            "tick": engine.tick,
            "population": len(engine.population),
            # the counters as they stand now, not as they stood at the last sample
            "births": engine.born_total,
            "deaths": engine.dead_total,
            "deaths_by_cause": dict(engine.deaths_by_cause),
            "blocked_births": engine.blocked_total,
            "mean_age_at_death": (
                engine.lifetime_total / engine.dead_total if engine.dead_total else 0.0
            ),
        }
    run = {
        "condition": job["condition"],
        "seed": job["seed"],
        "ticks": job["ticks"],
        "ticks_run": engine.tick,
        "extinct_at": extinct_at,
        "state_hash": engine.state_hash(),
        "seconds": round(seconds, 3),
        "final": final,
        "last_living": living[-1] if living else engine.history[0],
        "series": _series(
            engine.history, job["ticks"], config.metrics.sample_interval, job["points"]
        ),
    }
    run["outcomes"] = measure_all(run)
    del run["last_living"]
    return run


def default_workers(jobs: int) -> int:
    """Leave two logical cores for the interface and the operating system."""
    return max(1, min(jobs, (os.cpu_count() or 2) - 2))


def _band(rows: list[list], confidence: float = 0.95) -> dict[str, list]:
    """Mean and t confidence band across runs at each sample; ``None`` where undefined."""
    mean, low, high = [], [], []
    for column in zip(*rows, strict=True):
        values = [v for v in column if v is not None]
        if not values:
            mean.append(None), low.append(None), high.append(None)
            continue
        m = sum(values) / len(values)
        half = 0.0
        if len(values) > 1:
            sd = sqrt(sum((v - m) ** 2 for v in values) / (len(values) - 1))
            half = t_ppf(0.5 + confidence / 2.0, len(values) - 1) * sd / sqrt(len(values))
        mean.append(round(m, 4)), low.append(round(m - half, 4)), high.append(round(m + half, 4))
    return {"mean": mean, "low": low, "high": high}


def summarize(spec: ExperimentSpec, runs: list[dict]) -> list[dict]:
    """Per condition: every outcome described across runs, and each series as a mean band."""
    summary = []
    for condition in spec.conditions:
        mine = [run for run in runs if run["condition"] == condition.label]
        summary.append(
            {
                "label": condition.label,
                "overrides": condition.overrides,
                "runs": len(mine),
                "extinctions": sum(run["extinct_at"] is not None for run in mine),
                # Runs in which the population cap refused births: there the cap, not the
                # ecology, set the population size.
                "capped": sum(run["final"]["blocked_births"] > 0 for run in mine),
                "outcomes": {
                    key: stats.describe([run["outcomes"][key] for run in mine]).to_dict()
                    for key in OUTCOMES
                },
                "series": {
                    "tick": mine[0]["series"]["tick"],
                    **{name: _band([run["series"][name] for run in mine]) for name in SERIES},
                },
            }
        )
    return summary


def run_experiment(
    spec: ExperimentSpec,
    workers: int | None = None,
    on_progress: Callable[[int, int], None] | None = None,
    cancel: threading.Event | None = None,
    git_commit: str | None = None,
    source_modified: bool | None = None,
) -> dict:
    """Run every cell and return the full, self-describing result (JSON-ready).

    ``git_commit`` and ``source_modified`` say which code is running; the caller knows, the
    engine does not ask. Raises :class:`Cancelled` if ``cancel`` is set before the last run
    finishes.
    """
    cells = spec.configs()
    payloads = [
        json.dumps(
            {
                "condition": label,
                "seed": seed,
                "ticks": spec.ticks,
                "points": spec.series_points,
                "config": config.model_dump(mode="json"),
            }
        )
        for label, seed, config in cells
    ]
    workers = default_workers(len(payloads)) if workers is None else max(1, workers)
    started_at = datetime.now(UTC)
    clock = time.perf_counter()
    runs: list[dict | None] = [None] * len(payloads)
    done = 0

    def finished(index: int, run: dict) -> None:
        nonlocal done
        runs[index] = run
        done += 1
        if on_progress:
            on_progress(done, len(payloads))

    if workers == 1:
        should_stop = cancel.is_set if cancel is not None else None
        for index, payload in enumerate(payloads):
            finished(index, run_once(payload, should_stop))
    else:
        context = multiprocessing.get_context("spawn")  # the same on every platform
        stop = context.Event()
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=context, initializer=_init_worker, initargs=(stop,)
        ) as pool:
            pending = {pool.submit(run_once, payload): i for i, payload in enumerate(payloads)}
            while pending:
                ready, _ = wait(pending, timeout=0.25, return_when=FIRST_COMPLETED)
                if cancel is not None and cancel.is_set():
                    stop.set()  # running cells stop within a few ticks
                    pool.shutdown(wait=True, cancel_futures=True)
                    raise Cancelled
                for future in ready:
                    finished(pending.pop(future), future.result())

    complete = [run for run in runs if run is not None]
    return {
        "result_version": RESULT_VERSION,
        "spec": spec.model_dump(mode="json"),
        "outcomes": {
            key: {"label": o.label, "unit": o.unit, "description": o.description}
            for key, o in OUTCOMES.items()
        },
        "runs": complete,
        "conditions": summarize(spec, complete),
        "provenance": {
            "engine_version": ENGINE_VERSION,
            "python": platform.python_version(),
            "numpy": np.__version__,
            "platform": platform.platform(),
            "git_commit": git_commit,
            "source_modified": source_modified,
            "workers": workers,
            "started_at": started_at.isoformat(timespec="seconds"),
            "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "wall_seconds": round(time.perf_counter() - clock, 2),
            "run_seconds": round(sum(run["seconds"] for run in complete), 2),
        },
    }


def outcome_values(result: dict, outcome: str) -> dict[str, list[float]]:
    """``{condition: [one value per run, in seed order]}`` for one outcome."""
    if outcome not in result["outcomes"]:
        raise KeyError(f"unknown outcome {outcome!r}")
    values: dict[str, list[float]] = {c["label"]: [] for c in result["conditions"]}
    for run in result["runs"]:
        values[run["condition"]].append(run["outcomes"][outcome])
    return values


def compare_outcome(result: dict, outcome: str, alpha: float = 0.05, paired: bool = False) -> dict:
    """The guided comparison of one outcome across the conditions of a finished experiment."""
    label = result["outcomes"][outcome]["label"].lower() if outcome in result["outcomes"] else ""
    control = result["spec"].get("control")
    report = compare_groups(outcome_values(result, outcome), label, alpha, paired, control)
    report["cautions"] = design_cautions(result) + report["cautions"]
    return report


def design_cautions(result: dict) -> list[str]:
    """Warnings about the design itself, whatever outcome is compared."""
    cautions = []
    if result["provenance"].get("source_modified"):
        cautions.append(
            "The engine's code had changes that were not committed when these runs were made, "
            "so the recorded commit alone does not reproduce them."
        )
    for condition in result["conditions"]:
        if condition.get("capped"):
            cautions.append(
                f"In {condition['capped']} of {condition['runs']} runs of "
                f"{condition['label']!r} the population cap blocked births. There the cap, "
                "not the ecology, limited the population: raise organisms.max_population "
                "and run again before drawing conclusions."
            )
    return cautions


def survival_times(result: dict) -> dict[str, tuple[list[float], list[bool]]]:
    """Per condition: how long each run was watched, and whether it ended in an extinction.

    A run that was still alive at its last tick is censored: it lasted at least that long.
    """
    times: dict[str, tuple[list[float], list[bool]]] = {
        condition["label"]: ([], []) for condition in result["conditions"]
    }
    for run in result["runs"]:
        durations, seen = times[run["condition"]]
        extinct = run["extinct_at"] is not None
        durations.append(float(run["extinct_at"] if extinct else run["ticks_run"]))
        seen.append(extinct)
    return times


def compare_survival(result: dict, alpha: float = 0.05) -> dict:
    """Did runs of some conditions die out more often, or sooner?

    Two questions, two tests. *How many* runs went extinct is a chi-square test on the counts.
    *When* they did is a log-rank test on the Kaplan-Meier curves, which also uses the runs
    that survived to the end as "lasted at least this long".
    """
    table = [
        [condition["runs"] - condition["extinctions"], condition["extinctions"]]
        for condition in result["conditions"]
    ]
    labels = [condition["label"] for condition in result["conditions"]]
    times = survival_times(result)
    horizon = float(result["spec"]["ticks"])
    curves = {}
    for label, (durations, seen) in times.items():
        if not durations:
            continue
        curve = kaplan_meier(durations, seen)
        curves[label] = {**curve.to_dict(), "restricted_mean": curve.restricted_mean(horizon)}
    report: dict = {
        "labels": labels,
        "columns": ["survived", "extinct"],
        "table": table,
        "horizon": horizon,
        "curves": curves,
        "test": None,
        "time_test": None,
    }
    survived, extinct = (sum(row[i] for row in table) for i in (0, 1))
    if len(table) < 2 or extinct == 0:
        report["interpretation"] = (
            "Every run survived." if extinct == 0 else "One condition cannot be compared."
        )
        return report

    sentences = []
    if survived == 0:
        sentences.append("Every run went extinct.")
    else:
        test = stats.chi_square(table)
        report["test"] = test.to_dict()
        sentences.append(
            f"The share of runs that went extinct "
            f"{'differed' if test.p_value < alpha else 'did not clearly differ'} between "
            f"conditions (χ²({test.df[0]:.0f}) = {test.statistic:.3g}, "
            f"{p_text(test.p_value)}, Cramér's V = {test.effect_size:.2f})."
            + (" Expected counts are small, so that p-value is approximate." if test.notes else "")
        )
    try:
        timing = log_rank(times)
    except ValueError:
        sentences.append("The times of extinction could not be compared.")
    else:
        report["time_test"] = timing.to_dict()
        sentences.append(
            f"Time to extinction "
            f"{'differed' if timing.p_value < alpha else 'did not clearly differ'} "
            f"(log-rank χ²({timing.df[0]:.0f}) = {timing.statistic:.3g}, "
            f"{p_text(timing.p_value)}); runs alive at the end count as lasting at least "
            "that long."
        )
    report["interpretation"] = " ".join(sentences)
    return report


def to_csv(result: dict) -> str:
    """One row per run: condition, seed, ticks, extinction, state hash and every outcome."""
    keys = list(result["outcomes"])
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["condition", "seed", "ticks_run", "extinct_at", "state_hash", *keys])
    for run in result["runs"]:
        writer.writerow(
            [
                run["condition"],
                run["seed"],
                run["ticks_run"],
                "" if run["extinct_at"] is None else run["extinct_at"],
                run["state_hash"],
                *(run["outcomes"][key] for key in keys),
            ]
        )
    return out.getvalue()
