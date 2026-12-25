"""Survival analysis: how long independent runs last before their population dies out.

A run that reaches its last tick with organisms still alive has not shown *when* it would go
extinct, only that it lasted at least that long. Such a run is **right-censored**. Dropping
censored runs, or treating their last tick as an extinction, both bias the answer; the
methods here use exactly the information each run carries.

* :func:`kaplan_meier` estimates the survival curve ``S(t)``, the share of runs still alive
  after tick ``t`` (Kaplan and Meier, 1958), with Greenwood's variance.
* :func:`log_rank` tests whether several conditions share one survival curve (Mantel, 1966;
  Peto and Peto, 1972).

The unit is the run, never the organism: organisms of one run share a world and a history, so
they are not independent observations.

Checked against SciPy (``scipy.stats.ecdf`` with censored data, ``scipy.stats.logrank``) in
``tests/unit/test_survival.py``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from app.analytics.distributions import chi2_sf, normal_ppf
from app.analytics.stats import TestResult

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class SurvivalCurve:
    """A Kaplan-Meier estimate. All arrays have one entry per distinct event time.

    ``time``      float64, when at least one extinction was observed, increasing
    ``at_risk``   int64, runs still under observation just before that time
    ``events``    int64, extinctions at that time
    ``survival``  float64, estimated share still alive just after that time
    ``low``, ``high``  float64, pointwise confidence band (log-log transform)
    """

    time: FloatArray
    at_risk: NDArray[np.int64]
    events: NDArray[np.int64]
    survival: FloatArray
    low: FloatArray
    high: FloatArray
    n: int
    observed: int
    confidence: float

    def at(self, t: float) -> float:
        """Estimated survival just after time ``t`` (1 before the first event)."""
        index = int(np.searchsorted(self.time, t, side="right")) - 1
        return 1.0 if index < 0 else float(self.survival[index])

    def median(self) -> float | None:
        """First time at which at most half survive, or ``None`` if the curve stays above."""
        below = np.flatnonzero(self.survival <= 0.5)
        return float(self.time[below[0]]) if below.size else None

    def restricted_mean(self, horizon: float) -> float:
        """Area under the curve up to ``horizon``: mean lifetime counted no further than it."""
        if horizon < 0:
            raise ValueError("horizon must not be negative")
        edges = np.concatenate(([0.0], self.time[self.time < horizon], [horizon]))
        heights = np.concatenate(([1.0], self.survival[self.time < horizon]))
        return float(np.sum(np.diff(edges) * heights))

    def to_dict(self) -> dict:
        return {
            "time": self.time.tolist(),
            "at_risk": self.at_risk.tolist(),
            "events": self.events.tolist(),
            "survival": self.survival.tolist(),
            "low": self.low.tolist(),
            "high": self.high.tolist(),
            "n": self.n,
            "observed": self.observed,
            "confidence": self.confidence,
            "median": self.median(),
        }


def _clean(durations: ArrayLike, observed: ArrayLike) -> tuple[FloatArray, NDArray[np.bool_]]:
    d = np.asarray(durations, dtype=np.float64)
    o = np.asarray(observed, dtype=bool)
    if d.ndim != 1 or d.shape != o.shape:
        raise ValueError("durations and observed must be one-dimensional and equally long")
    if d.size == 0:
        raise ValueError("at least one run is needed")
    if not np.all(np.isfinite(d)) or np.any(d < 0):
        raise ValueError("durations must be finite and not negative")
    return d, o


def kaplan_meier(
    durations: ArrayLike, observed: ArrayLike, confidence: float = 0.95
) -> SurvivalCurve:
    """Product-limit estimate of the survival function.

    ``durations[i]`` is how long run ``i`` was watched and ``observed[i]`` whether it ended in
    an extinction (``True``) or was still alive when watching stopped (``False``, censored).

    At each event time ``t`` with ``d`` extinctions among ``n`` runs at risk::

        S(t) = S(t-) · (1 - d / n)

    A run censored at ``t`` counts as at risk at ``t``. Greenwood's formula gives
    ``Var[S(t)] = S(t)² · Σ d / (n (n - d))``; the band is computed on the ``log(-log S)``
    scale so it stays inside ``[0, 1]``, and is undefined (NaN) where ``S`` is 0 or 1.

    Complexity: O(n log n) for the sort.
    """
    if not 0 < confidence < 1:
        raise ValueError("confidence must lie strictly between 0 and 1")
    d, o = _clean(durations, observed)
    times = np.unique(d[o])
    at_risk = np.array([int(np.sum(d >= t)) for t in times], dtype=np.int64)
    events = np.array([int(np.sum((d == t) & o)) for t in times], dtype=np.int64)
    survival = np.cumprod(1.0 - events / at_risk) if times.size else np.empty(0)

    low = np.full(times.size, math.nan)
    high = np.full(times.size, math.nan)
    z = normal_ppf(0.5 + confidence / 2.0)
    greenwood = 0.0
    for i in range(times.size):
        n_i, d_i, s = int(at_risk[i]), int(events[i]), float(survival[i])
        if n_i == d_i or s <= 0.0 or s >= 1.0:
            continue  # the variance is undefined once nobody is left, or before any loss
        greenwood += d_i / (n_i * (n_i - d_i))
        spread = z * math.sqrt(greenwood) / abs(math.log(s))
        low[i] = s ** math.exp(spread)
        high[i] = s ** math.exp(-spread)
    return SurvivalCurve(
        time=times,
        at_risk=at_risk,
        events=events,
        survival=survival,
        low=low,
        high=high,
        n=int(d.size),
        observed=int(o.sum()),
        confidence=confidence,
    )


def log_rank(groups: Mapping[str, tuple[Sequence[float], Sequence[bool]]]) -> TestResult:
    """Test that every group has the same survival curve.

    ``groups`` maps a label to ``(durations, observed)``. At each distinct event time the
    extinctions seen in a group are compared with the number expected if all groups shared
    one hazard, ``E = d · n_group / n``. With ``O - E`` summed over time for the first
    ``k - 1`` groups and ``V`` its hypergeometric covariance matrix, the statistic
    ``(O - E)ᵀ V⁻¹ (O - E)`` follows a chi-square distribution with ``k - 1`` degrees of
    freedom when the curves are equal.

    The test has little power when curves cross, and none when no extinction was observed.
    Complexity: O(T · k²) for T distinct event times.
    """
    if len(groups) < 2:
        raise ValueError("at least two groups are needed")
    labels = list(groups)
    cleaned = [_clean(*groups[label]) for label in labels]
    k = len(labels)
    pooled = np.concatenate([d[o] for d, o in cleaned])
    if pooled.size == 0:
        raise ValueError("no extinction was observed in any group")
    excess = np.zeros(k)
    expected_total = np.zeros(k)
    covariance = np.zeros((k, k))
    for t in np.unique(pooled):
        risk = np.array([float(np.sum(d >= t)) for d, _ in cleaned])
        died = np.array([float(np.sum((d == t) & o)) for d, o in cleaned])
        n, total = float(risk.sum()), float(died.sum())
        expected = total * risk / n
        excess += died - expected
        expected_total += expected
        if n > 1:
            scale = total * (n - total) / (n - 1)
            share = risk / n
            covariance += scale * (np.diag(share) - np.outer(share, share))
    reduced = covariance[:-1, :-1]
    if np.linalg.matrix_rank(reduced) < k - 1:
        raise ValueError("the groups cannot be compared: too few runs were at risk together")
    statistic = float(excess[:-1] @ np.linalg.solve(reduced, excess[:-1]))
    observed = [int(np.sum(o)) for _, o in cleaned]
    notes = [
        f"{label}: {seen} extinctions observed, {want:.2f} expected under one shared curve"
        for label, seen, want in zip(labels, observed, expected_total, strict=True)
    ]
    return TestResult(
        test="Log-rank test",
        statistic=statistic,
        p_value=chi2_sf(statistic, k - 1),
        df=(float(k - 1),),
        n=tuple(int(d.size) for d, _ in cleaned),
        notes=tuple(notes),
    )
