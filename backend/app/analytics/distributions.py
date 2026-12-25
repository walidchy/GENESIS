"""Probability distributions needed by the statistical tests, written from first principles.

Everything reduces to three special functions:

* the regularized incomplete beta function ``I_x(a, b)`` gives Student's t and Fisher's F;
* the regularized incomplete gamma function ``P(a, x)`` gives chi-square;
* the complementary error function (standard library) gives the normal distribution.

Both incomplete functions are evaluated with continued fractions (modified Lentz algorithm) or
a power series, whichever converges quickly for the argument. The cost is O(sqrt(max(a, b)))
iterations in the worst case and a few dozen in practice. Results agree with SciPy to about
1e-12; ``tests/unit/test_distributions.py`` checks that across the whole usable range.
"""

from __future__ import annotations

from math import erfc, exp, lgamma, log, log1p, pi, sqrt

_TINY = 1e-300
_EPS = 1e-15
_MAX_ITER = 20000


def _beta_fraction(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (Lentz's method)."""
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > _TINY else _TINY)
    h = d
    for m in range(1, _MAX_ITER):
        m2 = 2 * m
        for numerator in (
            m * (b - m) * x / ((qam + m2) * (a + m2)),
            -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2)),
        ):
            d = 1.0 + numerator * d
            d = 1.0 / (d if abs(d) > _TINY else _TINY)
            c = 1.0 + numerator / c
            c = c if abs(c) > _TINY else _TINY
            delta = d * c
            h *= delta
        if abs(delta - 1.0) < _EPS:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function ``I_x(a, b)`` for ``a, b > 0`` and ``0 <= x <= 1``."""
    if a <= 0 or b <= 0:
        raise ValueError("a and b must be positive")
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    front = exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * log(x) + b * log1p(-x))
    # The fraction converges fast below the mean of the beta distribution; above it, use the
    # symmetry I_x(a, b) = 1 - I_{1-x}(b, a).
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _beta_fraction(a, b, x) / a
    return 1.0 - front * _beta_fraction(b, a, 1.0 - x) / b


def gammainc(a: float, x: float) -> float:
    """Regularized lower incomplete gamma function ``P(a, x)`` for ``a > 0`` and ``x >= 0``."""
    return 1.0 - gammaincc(a, x)


def gammaincc(a: float, x: float) -> float:
    """Regularized upper incomplete gamma function ``Q(a, x) = 1 - P(a, x)``."""
    if a <= 0:
        raise ValueError("a must be positive")
    if x <= 0.0:
        return 1.0
    front = exp(-x + a * log(x) - lgamma(a))
    if x < a + 1.0:  # power series for P
        term = total = 1.0 / a
        n = a
        for _ in range(_MAX_ITER):
            n += 1.0
            term *= x / n
            total += term
            if abs(term) < abs(total) * _EPS:
                break
        return 1.0 - total * front
    b = x + 1.0 - a  # continued fraction for Q
    c = 1.0 / _TINY
    d = 1.0 / b
    h = d
    for i in range(1, _MAX_ITER):
        numerator = -i * (i - a)
        b += 2.0
        d = numerator * d + b
        d = 1.0 / (d if abs(d) > _TINY else _TINY)
        c = b + numerator / c
        c = c if abs(c) > _TINY else _TINY
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < _EPS:
            break
    return front * h


# -- normal -------------------------------------------------------------------------------
def normal_cdf(z: float) -> float:
    return 0.5 * erfc(-z / sqrt(2.0))


def normal_sf(z: float) -> float:
    """Upper tail ``P(Z > z)``, accurate far into the tail."""
    return 0.5 * erfc(z / sqrt(2.0))


_A = (
    -3.969683028665376e01,
    2.209460984245205e02,
    -2.759285104469687e02,
    1.383577518672690e02,
    -3.066479806614716e01,
    2.506628277459239e00,
)
_B = (
    -5.447609879822406e01,
    1.615858368580409e02,
    -1.556989798598866e02,
    6.680131188771972e01,
    -1.328068155288572e01,
)
_C = (
    -7.784894002430293e-03,
    -3.223964580411365e-01,
    -2.400758277161838e00,
    -2.549732539343734e00,
    4.374664141464968e00,
    2.938163982698783e00,
)
_D = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00, 3.754408661907416e00)


def _horner(coefficients: tuple[float, ...], x: float) -> float:
    total = 0.0
    for value in coefficients:
        total = total * x + value
    return total


def normal_ppf(p: float) -> float:
    """Quantile of the standard normal: Acklam's rational approximation plus one Halley step."""
    if not 0.0 < p < 1.0:
        raise ValueError("p must lie strictly between 0 and 1")
    low = 0.02425
    if p < low:
        q = sqrt(-2.0 * log(p))
        x = _horner(_C, q) / (_horner(_D, q) * q + 1.0)
    elif p <= 1.0 - low:
        q = p - 0.5
        r = q * q
        x = _horner(_A, r) * q / (_horner(_B, r) * r + 1.0)
    else:
        q = sqrt(-2.0 * log1p(-p))
        x = -_horner(_C, q) / (_horner(_D, q) * q + 1.0)
    error = normal_cdf(x) - p
    step = error * sqrt(2.0 * pi) * exp(x * x / 2.0)
    return x - step / (1.0 + x * step / 2.0)


# -- Student's t --------------------------------------------------------------------------
def t_sf(t: float, df: float) -> float:
    """Upper tail ``P(T > t)`` of Student's t with ``df`` degrees of freedom."""
    if df <= 0:
        raise ValueError("df must be positive")
    tail = 0.5 * betainc(df / 2.0, 0.5, df / (df + t * t))
    return tail if t >= 0 else 1.0 - tail


def t_cdf(t: float, df: float) -> float:
    return t_sf(-t, df)


def t_two_sided(t: float, df: float) -> float:
    """Two-sided p-value ``P(|T| >= |t|)``."""
    return betainc(df / 2.0, 0.5, df / (df + t * t))


def t_ppf(p: float, df: float) -> float:
    """Quantile of Student's t by bisection on the CDF (monotone, so it cannot fail)."""
    if not 0.0 < p < 1.0:
        raise ValueError("p must lie strictly between 0 and 1")
    if p == 0.5:
        return 0.0
    if p < 0.5:
        return -t_ppf(1.0 - p, df)
    low, high = 0.0, max(1.0, 2.0 * normal_ppf(p))
    while t_cdf(high, df) < p:  # heavy tails need a wider bracket than the normal suggests
        low, high = high, high * 2.0
    for _ in range(200):
        middle = 0.5 * (low + high)
        if t_cdf(middle, df) < p:
            low = middle
        else:
            high = middle
        if high - low <= 1e-13 * max(1.0, high):
            break
    return 0.5 * (low + high)


# -- F and chi-square ---------------------------------------------------------------------
def f_sf(f: float, df1: float, df2: float) -> float:
    """Upper tail of Fisher's F distribution."""
    if df1 <= 0 or df2 <= 0:
        raise ValueError("degrees of freedom must be positive")
    if f <= 0.0:
        return 1.0
    return betainc(df2 / 2.0, df1 / 2.0, df2 / (df2 + df1 * f))


def chi2_sf(x: float, df: float) -> float:
    """Upper tail of the chi-square distribution."""
    if df <= 0:
        raise ValueError("df must be positive")
    return gammaincc(df / 2.0, x / 2.0)
