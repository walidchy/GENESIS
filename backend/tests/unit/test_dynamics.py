"""Lotka-Volterra integration, fitting and cycle detection, checked against SciPy."""

from __future__ import annotations

import math
import warnings

import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.signal import periodogram

from app.analytics.dynamics import (
    conserved_quantity,
    dominant_period,
    fit_lotka_volterra,
    lag_correlation,
    lotka_volterra,
)

RATES = {"alpha": 0.08, "beta": 0.002, "delta": 0.0004, "gamma": 0.05}


def _orbit(dt: float = 0.5, steps: int = 4000, prey: float = 200.0, predators: float = 25.0):
    return lotka_volterra(prey, predators, dt=dt, steps=steps, **RATES)


def test_integration_matches_scipy() -> None:
    t, x, y = _orbit()

    def flow(_, state):
        px, py = state
        return [
            px * (RATES["alpha"] - RATES["beta"] * py),
            py * (RATES["delta"] * px - RATES["gamma"]),
        ]

    reference = solve_ivp(
        flow, (0.0, t[-1]), [200.0, 25.0], t_eval=t, method="DOP853", rtol=1e-11, atol=1e-11
    )
    assert np.allclose(x, reference.y[0], rtol=1e-6)
    assert np.allclose(y, reference.y[1], rtol=1e-6)


def test_orbit_stays_on_its_level_curve() -> None:
    _, x, y = _orbit()
    v = conserved_quantity(x, y, **RATES)
    assert np.ptp(v) / abs(v[0]) < 1e-8


def test_equilibrium_does_not_move() -> None:
    prey, predators = RATES["gamma"] / RATES["delta"], RATES["alpha"] / RATES["beta"]
    _, x, y = lotka_volterra(prey, predators, dt=1.0, steps=500, **RATES)
    assert np.allclose(x, prey)
    assert np.allclose(y, predators)


def test_halving_the_step_cuts_the_error_sixteenfold() -> None:
    """Fourth order: the error at a fixed time is proportional to dt^4."""

    def end(dt: float) -> float:
        _, x, _ = lotka_volterra(200.0, 25.0, dt=dt, steps=round(200 / dt), **RATES)
        return float(x[-1])

    exact = end(0.0625)
    errors = [abs(end(dt) - exact) for dt in (4.0, 2.0, 1.0)]
    assert 13 < errors[0] / errors[1] < 19
    assert 13 < errors[1] / errors[2] < 19


def test_rejects_a_step_that_is_not_positive() -> None:
    with pytest.raises(ValueError, match="dt must be positive"):
        lotka_volterra(1.0, 1.0, 1.0, 1.0, 1.0, 1.0, dt=0.0, steps=3)


def test_fit_recovers_the_rates_of_a_simulated_orbit() -> None:
    t, x, y = _orbit(dt=0.5)
    fit = fit_lotka_volterra(t, x, y)
    for name, value in RATES.items():
        assert getattr(fit, name) == pytest.approx(value, rel=0.01)
    assert fit.consistent
    assert fit.r2_prey > 0.999
    assert fit.r2_predators > 0.999
    assert fit.prey_equilibrium == pytest.approx(125.0, rel=0.02)
    assert fit.predator_equilibrium == pytest.approx(40.0, rel=0.02)
    assert fit.period == pytest.approx(2 * math.pi / math.sqrt(0.08 * 0.05), rel=0.02)


def test_fit_lines_match_numpy_least_squares() -> None:
    rng = np.random.default_rng(5)
    t = np.arange(60.0)
    x = 100 + 20 * np.sin(t / 5) + rng.normal(0, 3, 60)
    y = 30 + 8 * np.sin(t / 5 - 1.2) + rng.normal(0, 1, 60)
    fit = fit_lotka_volterra(t, x, y)

    growth_x = (np.log(x[2:]) - np.log(x[:-2])) / 2
    growth_y = (np.log(y[2:]) - np.log(y[:-2])) / 2
    slope_x, intercept_x = np.polyfit(y[1:-1], growth_x, 1)
    slope_y, intercept_y = np.polyfit(x[1:-1], growth_y, 1)
    assert fit.alpha == pytest.approx(intercept_x)
    assert fit.beta == pytest.approx(-slope_x)
    assert fit.delta == pytest.approx(slope_y)
    assert fit.gamma == pytest.approx(-intercept_y)
    assert fit.r2_prey == pytest.approx(np.corrcoef(y[1:-1], growth_x)[0, 1] ** 2)
    assert fit.n == 58


def test_fit_of_unrelated_noise_explains_little() -> None:
    rng = np.random.default_rng(11)
    t = np.arange(200.0)
    fit = fit_lotka_volterra(t, rng.uniform(50, 150, 200), rng.uniform(10, 40, 200))
    assert fit.r2_prey < 0.1
    assert fit.r2_predators < 0.1


def test_fit_reports_when_the_signs_are_not_those_of_the_model() -> None:
    """Predators that grow when prey are rare cannot be Lotka-Volterra predators."""
    t, x, y = _orbit(dt=0.5)
    fit = fit_lotka_volterra(t, x, y[::-1].copy())
    assert not fit.consistent
    assert fit.period is None
    assert fit.prey_equilibrium is None


def test_fit_skips_samples_around_an_empty_population() -> None:
    t, x, y = _orbit(dt=0.5, steps=400)
    y = y.copy()
    y[100] = 0.0
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # the logarithm of zero must never be taken
        fit = fit_lotka_volterra(t, x, y)
    assert fit.n == 399 - 3
    assert fit.alpha == pytest.approx(RATES["alpha"], rel=0.02)


def test_fit_needs_living_populations_and_matching_shapes() -> None:
    t = np.arange(10.0)
    with pytest.raises(ValueError, match="four interior samples"):
        fit_lotka_volterra(t, np.zeros(10), np.ones(10))
    with pytest.raises(ValueError, match="equally long"):
        fit_lotka_volterra(t, np.ones(9), np.ones(10))
    with pytest.raises(ValueError, match="does not vary"):
        fit_lotka_volterra(t, np.linspace(1, 2, 10), np.full(10, 3.0))


def test_dominant_period_of_a_sine() -> None:
    t = np.arange(400.0)
    period, share = dominant_period(50 + 10 * np.sin(2 * math.pi * t / 40), dt=1.0)
    assert period == pytest.approx(40.0)
    assert share > 0.6


def test_dominant_period_agrees_with_scipy_periodogram() -> None:
    rng = np.random.default_rng(3)
    t = np.arange(512.0)
    series = 5 * np.sin(2 * math.pi * t / 64) + rng.normal(0, 2, 512) + 0.01 * t
    period, _ = dominant_period(series, dt=2.0)
    frequency, power = periodogram(series, fs=0.5, window="hann", detrend="linear")
    assert period == pytest.approx(1.0 / frequency[np.argmax(power)])


def test_dominant_period_of_a_small_oscillation_matches_the_linearised_model() -> None:
    """Near the equilibrium the period tends to 2 pi / sqrt(alpha gamma)."""
    prey, predators = RATES["gamma"] / RATES["delta"], RATES["alpha"] / RATES["beta"]
    _, x, _ = lotka_volterra(prey * 1.02, predators, dt=1.0, steps=2000, **RATES)
    period, share = dominant_period(x, dt=1.0)
    assert period == pytest.approx(2 * math.pi / math.sqrt(0.08 * 0.05), rel=0.03)
    assert share > 0.5


def test_dominant_period_refuses_flat_short_and_trending_series() -> None:
    assert dominant_period(np.full(100, 7.0), dt=1.0) == (None, 0.0)
    assert dominant_period(np.arange(5.0), dt=1.0) == (None, 0.0)
    assert dominant_period(np.arange(100.0) * 3 + 2, dt=1.0)[0] is None
    period, _ = dominant_period(np.sin(np.arange(100.0) / 100 * math.pi), dt=1.0)
    assert period is None


def test_predators_trail_prey_by_a_quarter_period() -> None:
    _, x, y = _orbit(dt=1.0, steps=1000)
    period, _ = dominant_period(x, dt=1.0)
    assert period is not None
    lag, r = lag_correlation(x, y, max_lag=60)
    assert lag == pytest.approx(period / 4, abs=4)
    assert r > 0.9


def test_lag_correlation_finds_a_known_shift_in_either_direction() -> None:
    rng = np.random.default_rng(9)
    base = rng.normal(size=300)
    late = np.roll(base, 7)
    assert lag_correlation(base, late, max_lag=20)[0] == 7
    assert lag_correlation(late, base, max_lag=20)[0] == -7
    assert lag_correlation(base, base, max_lag=20) == (0, pytest.approx(1.0))


def test_lag_correlation_handles_flat_series_and_bad_arguments() -> None:
    assert lag_correlation(np.ones(20), np.arange(20.0), max_lag=3) == (0, 0.0)
    with pytest.raises(ValueError, match="max_lag"):
        lag_correlation(np.arange(5.0), np.arange(5.0), max_lag=4)
    with pytest.raises(ValueError, match="equally long"):
        lag_correlation(np.arange(5.0), np.arange(6.0), max_lag=1)
