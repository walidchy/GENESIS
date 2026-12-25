"""Kaplan-Meier and log-rank, checked against SciPy and a textbook data set."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import stats as sp

from app.analytics.survival import kaplan_meier, log_rank

# Freireich et al. (1963), weeks in remission; the standard teaching example for both methods.
TREATED = [6, 6, 6, 6, 7, 9, 10, 10, 11, 13, 16, 17, 19, 20, 22, 23, 25, 32, 32, 34, 35]
TREATED_SEEN = [1, 1, 1, 0, 1, 0, 1, 0, 0, 1, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0]
PLACEBO = [1, 1, 2, 2, 3, 4, 4, 5, 5, 8, 8, 8, 8, 11, 11, 12, 12, 15, 17, 22, 23]
PLACEBO_SEEN = [1] * 21


def _random_sample(seed: int, n: int = 40) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    life = np.round(rng.exponential(300, n))
    watched = np.round(rng.uniform(100, 700, n))
    return np.minimum(life, watched), life <= watched


def test_textbook_survival_curve() -> None:
    curve = kaplan_meier(TREATED, TREATED_SEEN)
    assert curve.time.tolist() == [6, 7, 10, 13, 16, 22, 23]
    assert curve.at_risk.tolist() == [21, 17, 15, 12, 11, 7, 6]
    assert curve.events.tolist() == [3, 1, 1, 1, 1, 1, 1]
    assert curve.survival == pytest.approx(
        [0.8571, 0.8067, 0.7529, 0.6902, 0.6275, 0.5378, 0.4482], abs=5e-5
    )
    assert curve.n == 21
    assert curve.observed == 9
    assert curve.median() == 23
    assert kaplan_meier(PLACEBO, PLACEBO_SEEN).median() == 8


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_curve_and_band_match_scipy(seed: int) -> None:
    durations, seen = _random_sample(seed)
    curve = kaplan_meier(durations, seen, confidence=0.9)

    data = sp.CensoredData.right_censored(durations, ~seen)
    reference = sp.ecdf(data)
    steps = dict(zip(reference.sf.quantiles, reference.sf.probabilities, strict=True))
    assert curve.survival == pytest.approx([steps[t] for t in curve.time])

    band = reference.sf.confidence_interval(confidence_level=0.9, method="log-log")
    low = dict(zip(band.low.quantiles, band.low.probabilities, strict=True))
    high = dict(zip(band.high.quantiles, band.high.probabilities, strict=True))
    defined = ~np.isnan(curve.low)
    assert defined.sum() >= curve.time.size - 1
    for t, lo, hi in zip(curve.time[defined], curve.low[defined], curve.high[defined], strict=True):
        assert lo == pytest.approx(low[t])
        assert hi == pytest.approx(high[t])


def test_without_censoring_the_curve_is_the_empirical_survival_function() -> None:
    durations = [5, 3, 9, 3, 7]
    curve = kaplan_meier(durations, [True] * 5)
    assert curve.time.tolist() == [3, 5, 7, 9]
    assert curve.survival == pytest.approx([0.6, 0.4, 0.2, 0.0])
    assert math.isnan(curve.low[-1])  # nobody is left: no variance to speak of


def test_a_censored_run_at_an_event_time_counts_as_at_risk() -> None:
    curve = kaplan_meier([4, 4, 6], [True, False, True])
    assert curve.at_risk.tolist() == [3, 1]
    assert curve.survival == pytest.approx([2 / 3, 0.0])


def test_runs_that_all_survive_give_a_flat_curve() -> None:
    curve = kaplan_meier([3000, 3000, 3000], [False, False, False])
    assert curve.time.size == 0
    assert curve.at(2500) == 1.0
    assert curve.median() is None
    assert curve.restricted_mean(3000) == 3000
    assert curve.to_dict()["survival"] == []


def test_lookup_and_restricted_mean() -> None:
    curve = kaplan_meier([2, 4, 4, 8], [True, True, False, True])
    assert curve.at(1.9) == 1.0
    assert curve.at(2) == pytest.approx(0.75)
    assert curve.at(5) == pytest.approx(0.5)
    assert curve.at(100) == 0.0
    # 1 until t=2, 0.75 until t=4, 0.5 until t=8, 0 afterwards
    assert curve.restricted_mean(8) == pytest.approx(2 * 1 + 2 * 0.75 + 4 * 0.5)
    assert curve.restricted_mean(3) == pytest.approx(2 * 1 + 1 * 0.75)
    assert curve.restricted_mean(50) == pytest.approx(5.5)
    with pytest.raises(ValueError, match="horizon"):
        curve.restricted_mean(-1)


def test_curve_rejects_bad_input() -> None:
    with pytest.raises(ValueError, match="equally long"):
        kaplan_meier([1, 2], [True])
    with pytest.raises(ValueError, match="at least one run"):
        kaplan_meier([], [])
    with pytest.raises(ValueError, match="not negative"):
        kaplan_meier([-1, 2], [True, True])
    with pytest.raises(ValueError, match="confidence"):
        kaplan_meier([1, 2], [True, True], confidence=1.0)


def test_textbook_log_rank() -> None:
    result = log_rank({"6-MP": (TREATED, TREATED_SEEN), "placebo": (PLACEBO, PLACEBO_SEEN)})
    assert result.statistic == pytest.approx(16.793, abs=5e-4)
    assert result.df == (1.0,)
    assert result.p_value == pytest.approx(4.17e-5, rel=0.01)
    assert result.n == (21, 21)
    assert "6-MP: 9 extinctions observed, 19.25 expected" in result.notes[0]
    assert "placebo: 21 extinctions observed, 10.75 expected" in result.notes[1]


@pytest.mark.parametrize("seed", [5, 6, 7])
def test_two_group_log_rank_matches_scipy(seed: int) -> None:
    a, seen_a = _random_sample(seed, 30)
    b, seen_b = _random_sample(seed + 100, 25)
    b = np.round(b * 0.6)
    result = log_rank({"a": (a, seen_a), "b": (b, seen_b)})
    reference = sp.logrank(
        sp.CensoredData.right_censored(a, ~seen_a), sp.CensoredData.right_censored(b, ~seen_b)
    )
    assert result.statistic == pytest.approx(reference.statistic**2)
    assert result.p_value == pytest.approx(reference.pvalue)


def test_three_group_log_rank_matches_the_generalised_inverse_form() -> None:
    """The same statistic written with the full covariance matrix and its pseudo-inverse."""
    samples = [_random_sample(seed, 20) for seed in (11, 12, 13)]
    samples[2] = (np.round(samples[2][0] * 0.5), samples[2][1])
    result = log_rank({f"g{i}": sample for i, sample in enumerate(samples)})

    times = np.unique(np.concatenate([d[o] for d, o in samples]))
    excess, covariance = np.zeros(3), np.zeros((3, 3))
    for t in times:
        risk = np.array([np.sum(d >= t) for d, _ in samples], dtype=float)
        died = np.array([np.sum((d == t) & o) for d, o in samples], dtype=float)
        n, total = risk.sum(), died.sum()
        excess += died - total * risk / n
        for i in range(3):
            for j in range(3):
                same = 1.0 if i == j else 0.0
                covariance[i, j] += (
                    total * (n - total) / (n - 1) * risk[i] / n * (same - risk[j] / n)
                    if n > 1
                    else 0.0
                )
    reference = float(excess @ np.linalg.pinv(covariance) @ excess)
    assert result.statistic == pytest.approx(reference)
    assert result.df == (2.0,)
    assert result.p_value == pytest.approx(sp.chi2.sf(reference, 2))


def test_log_rank_does_not_depend_on_the_order_of_the_groups() -> None:
    samples = {name: _random_sample(seed, 15) for name, seed in (("a", 21), ("b", 22), ("c", 23))}
    forward = log_rank(samples)
    backward = log_rank(dict(reversed(list(samples.items()))))
    assert forward.statistic == pytest.approx(backward.statistic)


def test_identical_groups_give_no_evidence() -> None:
    sample = _random_sample(31, 20)
    result = log_rank({"a": sample, "b": sample})
    assert result.statistic == pytest.approx(0.0, abs=1e-12)
    assert result.p_value == pytest.approx(1.0)


def test_log_rank_refuses_what_it_cannot_answer() -> None:
    alive = ([3000, 3000], [False, False])
    with pytest.raises(ValueError, match="no extinction"):
        log_rank({"a": alive, "b": alive})
    with pytest.raises(ValueError, match="two groups"):
        log_rank({"a": alive})
    with pytest.raises(ValueError, match="cannot be compared"):
        # the only extinction happens when a single run is still being watched
        log_rank({"a": ([5], [True]), "b": ([1], [False])})
