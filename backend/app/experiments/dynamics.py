"""Hunters and grazers over time, run by run, against the Lotka-Volterra model.

The engine has no predator-prey equations: populations change because single organisms eat,
starve, strike and reproduce. This report asks how far the classical model still describes
what the runs did, and says plainly when it does not.

For every run that had hunters, after dropping the opening quarter (the founders' transient):

* whether hunters and grazers were both alive at the end, and when either kind was lost,
* a least-squares fit of the model's four rates, with the share of variance it explains,
* whether each series has a dominant cycle, and by how much hunters trail grazers.

The unit is the run. Conditions are summarised by counting runs and taking medians.
"""

from __future__ import annotations

import contextlib

import numpy as np

from app.analytics.dynamics import dominant_period, fit_lotka_volterra, lag_correlation
from app.analytics.stats import quantile

SKIP = 0.25  # share of each run left out as the founders' transient
CYCLE_SHARE = 0.3  # part of a series' power its strongest cycle must hold to count as one


def _first_zero(ticks: list[int], values: np.ndarray, start: int) -> int | None:
    """Tick of the first sample, from ``start`` on, at which a kind was absent."""
    gone = np.flatnonzero(values[start:] <= 0)
    return int(ticks[start + int(gone[0])]) if gone.size else None


def run_dynamics(run: dict) -> dict | None:
    """The comparison for one run, or ``None`` when it never had a hunter."""
    series = run["series"]
    ticks = series["tick"]
    hunters = np.asarray(series["hunters"], dtype=np.float64)
    if not np.any(hunters > 0):
        return None
    grazers = np.asarray(series["population"], dtype=np.float64) - hunters
    start = int(len(ticks) * SKIP)
    t = np.asarray(ticks[start:], dtype=np.float64)
    prey, predators = grazers[start:], hunters[start:]
    step = float(t[1] - t[0]) if t.size > 1 else 1.0

    report: dict = {
        "condition": run["condition"],
        "seed": run["seed"],
        "coexisted": bool(prey[-1] > 0 and predators[-1] > 0),
        "grazers_lost_at": _first_zero(ticks, grazers, start),
        "hunters_lost_at": _first_zero(ticks, hunters, start),
        "mean_grazers": float(prey.mean()),
        "mean_hunters": float(predators.mean()),
        "fit": None,
        "grazer_period": None,
        "hunter_period": None,
        "lag": None,
        "lag_correlation": None,
    }
    # No fit when too few samples have both kinds alive, or one of them never changed.
    with contextlib.suppress(ValueError):
        report["fit"] = fit_lotka_volterra(t, prey, predators).as_dict()
    for name, values in (("grazer_period", prey), ("hunter_period", predators)):
        period, share = dominant_period(values, step)
        report[name] = period if period is not None and share >= CYCLE_SHARE else None
    if prey.size >= 12:
        lag, r = lag_correlation(prey, predators, max_lag=prey.size // 4)
        report["lag"], report["lag_correlation"] = lag * step, r
    return report


def _median(values: list[float]) -> float | None:
    return float(quantile(values, 0.5)) if values else None


def compare_dynamics(result: dict) -> dict | None:
    """The comparison for every condition of an experiment; ``None`` if no run had hunters."""
    runs = [report for run in result["runs"] if (report := run_dynamics(run)) is not None]
    if not runs:
        return None
    conditions = []
    for condition in result["conditions"]:
        mine = [run for run in runs if run["condition"] == condition["label"]]
        if not mine:
            continue
        fits = [run["fit"] for run in mine if run["fit"] is not None]
        conditions.append(
            {
                "label": condition["label"],
                "runs": len(mine),
                "coexisted": sum(run["coexisted"] for run in mine),
                "grazers_lost": sum(run["grazers_lost_at"] is not None for run in mine),
                "hunters_lost": sum(run["hunters_lost_at"] is not None for run in mine),
                "fitted": len(fits),
                "consistent": sum(fit["consistent"] for fit in fits),
                "median_r2_grazers": _median([fit["r2_prey"] for fit in fits]),
                "median_r2_hunters": _median([fit["r2_predators"] for fit in fits]),
                "cycles": sum(
                    run["grazer_period"] is not None and run["hunter_period"] is not None
                    for run in mine
                ),
            }
        )
    return {
        "skip": SKIP,
        "cycle_share": CYCLE_SHARE,
        "conditions": conditions,
        "runs": runs,
        "interpretation": _interpret(conditions),
        "cautions": [
            "The model is a yardstick, not the engine's rule. Its predators starve without "
            "prey; an organism above the hunting threshold still digests part of a plant "
            "pellet, so hunters can outlive the grazers.",
            "Growth rates are estimated between samples that are many ticks apart, which "
            "blurs fast changes and lowers the share of variance any model can explain.",
        ],
    }


def _interpret(conditions: list[dict]) -> str:
    total = sum(c["runs"] for c in conditions)
    coexisted = sum(c["coexisted"] for c in conditions)
    consistent = sum(c["consistent"] for c in conditions)
    cycles = sum(c["cycles"] for c in conditions)
    r2 = [c[key] for c in conditions for key in ("median_r2_grazers", "median_r2_hunters")]
    r2 = [value for value in r2 if value is not None]
    parts = [f"Hunters and grazers were both alive at the end in {coexisted} of {total} runs."]
    lost = [
        f"{c['label']}: grazers died out in {c['grazers_lost']} of {c['runs']}"
        for c in conditions
        if c["grazers_lost"]
    ] + [
        f"{c['label']}: hunters died out in {c['hunters_lost']} of {c['runs']}"
        for c in conditions
        if c["hunters_lost"]
    ]
    if lost:
        parts.append("; ".join(lost) + ".")
    parts.append(
        f"The Lotka-Volterra rates had the signs the model requires in {consistent} of "
        f"{total} runs"
        + (
            f", and its two lines explained at most {max(r2):.0%} of the variance of a "
            "per-capita growth rate (median per condition)."
            if r2
            else "."
        )
    )
    parts.append(
        f"A cycle in both series was found in {cycles} of {total} runs."
        if cycles
        else "No run showed a cycle in both series."
    )
    if consistent < total / 2:
        parts.append("These runs are not described by the classical model.")
    return " ".join(parts)
