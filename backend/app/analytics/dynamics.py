"""Two-species dynamics: the Lotka-Volterra model and how a measured run compares with it.

The classical predator-prey model (Lotka 1925, Volterra 1926) for prey ``x`` and predators
``y``::

    dx/dt = x (alpha - beta  y)      prey grow on their own and are eaten on encounter
    dy/dt = y (delta x - gamma)      predators grow by eating and die at a constant rate

GENESIS does not implement these equations. Its organisms move, sense, starve and strike one
at a time, prey are limited by food, and a hunter needs time to digest. The model is used here
only as a yardstick: :func:`fit_lotka_volterra` asks how much of a run's population changes
the two equations can describe, and :func:`dominant_period` and :func:`lag_correlation` test
the model's two signatures, a cycle and a predator peak that follows the prey peak.

Everything here is NumPy; ``tests/unit/test_dynamics.py`` checks it against SciPy.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

FloatArray = NDArray[np.float64]


def lotka_volterra(
    prey: float,
    predators: float,
    alpha: float,
    beta: float,
    delta: float,
    gamma: float,
    dt: float,
    steps: int,
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Integrate the model with the classical fourth-order Runge-Kutta method.

    Returns ``(t, x, y)``, each of shape ``(steps + 1,)`` float64, starting at the given state.
    The local error is O(dt^5) per step. Complexity: O(steps).
    """
    if dt <= 0 or steps < 0:
        raise ValueError("dt must be positive and steps non-negative")

    def flow(x: float, y: float) -> tuple[float, float]:
        return x * (alpha - beta * y), y * (delta * x - gamma)

    xs = np.empty(steps + 1)
    ys = np.empty(steps + 1)
    xs[0], ys[0] = prey, predators
    x, y = float(prey), float(predators)
    for i in range(steps):
        k1x, k1y = flow(x, y)
        k2x, k2y = flow(x + 0.5 * dt * k1x, y + 0.5 * dt * k1y)
        k3x, k3y = flow(x + 0.5 * dt * k2x, y + 0.5 * dt * k2y)
        k4x, k4y = flow(x + dt * k3x, y + dt * k3y)
        x += dt * (k1x + 2 * k2x + 2 * k3x + k4x) / 6.0
        y += dt * (k1y + 2 * k2y + 2 * k3y + k4y) / 6.0
        xs[i + 1], ys[i + 1] = x, y
    return np.arange(steps + 1) * dt, xs, ys


def conserved_quantity(
    x: ArrayLike, y: ArrayLike, alpha: float, beta: float, delta: float, gamma: float
) -> FloatArray:
    """``V = delta x - gamma ln x + beta y - alpha ln y``, constant along every exact orbit.

    Each orbit of the model is a closed curve ``V = const``; a numerical solution that drifts
    off its curve is wrong, which makes ``V`` a test of the integrator.
    """
    xs = np.asarray(x, dtype=np.float64)
    ys = np.asarray(y, dtype=np.float64)
    return delta * xs - gamma * np.log(xs) + beta * ys - alpha * np.log(ys)


@dataclass(frozen=True)
class LotkaVolterraFit:
    """Least-squares estimate of the four rates from a measured pair of series.

    ``r2_prey`` and ``r2_predators`` are the shares of the variance of each per-capita growth
    rate that the model's straight line explains. ``consistent`` is true only when all four
    rates have the sign the model requires; a run can be fitted and still not behave like it.
    """

    alpha: float
    beta: float
    delta: float
    gamma: float
    r2_prey: float
    r2_predators: float
    n: int
    consistent: bool
    prey_equilibrium: float | None
    predator_equilibrium: float | None
    period: float | None

    def as_dict(self) -> dict[str, float | int | bool | None]:
        return asdict(self)


def _line(x: FloatArray, y: FloatArray) -> tuple[float, float, float]:
    """Ordinary least squares ``y = a + b x``. Returns ``(a, b, r_squared)``."""
    mx, my = float(x.mean()), float(y.mean())
    sxx = float(np.sum((x - mx) ** 2))
    syy = float(np.sum((y - my) ** 2))
    if sxx <= 0.0:
        raise ValueError("the explanatory series does not vary")
    b = float(np.sum((x - mx) * (y - my))) / sxx
    a = my - b * mx
    r2 = 0.0 if syy <= 0.0 else 1.0 - float(np.sum((y - a - b * x) ** 2)) / syy
    return a, b, r2


def fit_lotka_volterra(t: ArrayLike, prey: ArrayLike, predators: ArrayLike) -> LotkaVolterraFit:
    """Estimate ``alpha, beta, delta, gamma`` from sampled populations.

    Dividing each equation by its own variable makes it linear::

        d(ln x)/dt = alpha - beta  y
        d(ln y)/dt = -gamma + delta x

    The left sides are estimated with central differences of the logarithms, and each line is
    fitted by ordinary least squares. Samples where either population is zero are skipped,
    together with their neighbours, because the logarithm does not exist there.

    Central differences smooth the growth rate over two sampling steps, so rates are biased
    towards zero when the sampling step is not small against the cycle. Complexity: O(n).
    """
    ts = np.asarray(t, dtype=np.float64)
    xs = np.asarray(prey, dtype=np.float64)
    ys = np.asarray(predators, dtype=np.float64)
    if not (ts.shape == xs.shape == ys.shape) or ts.ndim != 1:
        raise ValueError("t, prey and predators must be one-dimensional and equally long")
    alive = (xs > 0) & (ys > 0) & np.isfinite(xs) & np.isfinite(ys)
    inner = alive[1:-1] & alive[:-2] & alive[2:]
    if int(inner.sum()) < 4:
        raise ValueError("at least four interior samples with both populations alive are needed")
    # Samples without a living population are masked out below; 1 stands in so the logarithm
    # is defined everywhere.
    lx, ly = np.log(np.where(alive, xs, 1.0)), np.log(np.where(alive, ys, 1.0))
    span = ts[2:] - ts[:-2]
    if np.any(span[inner] <= 0):
        raise ValueError("t must be strictly increasing")
    growth_x = ((lx[2:] - lx[:-2]) / span)[inner]
    growth_y = ((ly[2:] - ly[:-2]) / span)[inner]
    x_mid, y_mid = xs[1:-1][inner], ys[1:-1][inner]

    alpha, minus_beta, r2_prey = _line(y_mid, growth_x)
    minus_gamma, delta, r2_predators = _line(x_mid, growth_y)
    beta, gamma = -minus_beta, -minus_gamma
    consistent = alpha > 0 and beta > 0 and delta > 0 and gamma > 0
    return LotkaVolterraFit(
        alpha=alpha,
        beta=beta,
        delta=delta,
        gamma=gamma,
        r2_prey=r2_prey,
        r2_predators=r2_predators,
        n=int(inner.sum()),
        consistent=consistent,
        prey_equilibrium=gamma / delta if consistent else None,
        predator_equilibrium=alpha / beta if consistent else None,
        period=2.0 * math.pi / math.sqrt(alpha * gamma) if consistent else None,
    )


def dominant_period(series: ArrayLike, dt: float) -> tuple[float | None, float]:
    """The strongest cycle in a series, from its periodogram.

    The mean and a straight-line trend are removed, the series is tapered with a Hann window
    and transformed; the frequency with the most power is returned as ``(period, share)``,
    where ``share`` is that frequency's part of the total power (0 to 1). A share near
    ``1 / (n / 2)`` is what noise produces; a clear cycle concentrates most of the power.

    The period is ``None`` when the series is too short or flat, or when the strongest
    component is the slowest one the series can resolve, which is a trend and not a cycle.
    Complexity: O(n log n).
    """
    values = np.asarray(series, dtype=np.float64)
    n = values.size
    if n < 8 or dt <= 0:
        return None, 0.0
    index = np.arange(n, dtype=np.float64)
    slope, intercept = np.polyfit(index, values, 1)
    residual = values - (slope * index + intercept)
    if not np.any(np.abs(residual) > 1e-12 * max(1.0, float(np.abs(values).max()))):
        return None, 0.0
    power = np.abs(np.fft.rfft(residual * np.hanning(n))) ** 2
    power[0] = 0.0
    total = float(power.sum())
    if total <= 0.0:
        return None, 0.0
    peak = int(np.argmax(power))
    share = float(power[peak]) / total
    if peak <= 1:
        return None, share
    return n * dt / peak, share


def lag_correlation(leader: ArrayLike, follower: ArrayLike, max_lag: int) -> tuple[int, float]:
    """Shift at which ``follower`` matches ``leader`` best, and Pearson's r at that shift.

    A positive lag ``k`` means ``follower[i + k]`` resembles ``leader[i]``: the follower is
    late by ``k`` samples. In the Lotka-Volterra model the predators trail the prey by a
    quarter of a period. Complexity: O(n · max_lag).
    """
    a = np.asarray(leader, dtype=np.float64)
    b = np.asarray(follower, dtype=np.float64)
    if a.shape != b.shape or a.ndim != 1:
        raise ValueError("both series must be one-dimensional and equally long")
    if max_lag < 0 or max_lag > a.size - 3:
        raise ValueError("max_lag must leave at least three overlapping samples")
    best_lag, best_r = 0, -math.inf
    for lag in range(-max_lag, max_lag + 1):
        left, right = (a[: a.size - lag], b[lag:]) if lag >= 0 else (a[-lag:], b[: b.size + lag])
        sl, sr = float(left.std()), float(right.std())
        if sl <= 0.0 or sr <= 0.0:
            continue
        r = float(np.mean((left - left.mean()) * (right - right.mean()))) / (sl * sr)
        if r > best_r:
            best_lag, best_r = lag, r
    if best_r == -math.inf:
        return 0, 0.0
    return best_lag, best_r
