"""Descriptive and inferential statistics, hand-written on NumPy.

The experimental unit is always one independent run (one seed). A run contributes one number
per outcome; ticks of the same run are correlated and must never be fed in as if they were
separate observations. Every function here takes such per-run values.

Tail probabilities come from :mod:`app.analytics.distributions`. Each test is validated
against SciPy in ``tests/unit/test_stats.py``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from math import sqrt

import numpy as np
from numpy.typing import ArrayLike, NDArray

from app.analytics.distributions import chi2_sf, f_sf, normal_sf, t_ppf, t_two_sided

FloatArray = NDArray[np.float64]


def _sample(values: ArrayLike, minimum: int = 1) -> FloatArray:
    x = np.asarray(values, dtype=np.float64).ravel()
    if x.size < minimum:
        raise ValueError(f"need at least {minimum} observations, got {x.size}")
    if not np.isfinite(x).all():
        raise ValueError("observations must be finite numbers")
    return x


# -- description --------------------------------------------------------------------------
def quantile(values: ArrayLike, q: float) -> float:
    """Quantile by linear interpolation between order statistics (NumPy's default). O(n log n)."""
    x = np.sort(_sample(values))
    position = (x.size - 1) * q
    below = int(np.floor(position))
    above = min(below + 1, x.size - 1)
    return float(x[below] + (x[above] - x[below]) * (position - below))


@dataclass(frozen=True)
class Summary:
    n: int
    mean: float
    median: float
    variance: float  # unbiased (n - 1); 0 for a single observation
    sd: float
    sem: float
    minimum: float
    q1: float
    q3: float
    maximum: float
    ci_low: float  # confidence interval of the mean (Student's t)
    ci_high: float
    confidence: float

    def to_dict(self) -> dict:
        return asdict(self)


def mean_ci(values: ArrayLike, confidence: float = 0.95) -> tuple[float, float]:
    """Confidence interval of the mean: ``mean ± t(1 - α/2, n - 1) · s / sqrt(n)``."""
    x = _sample(values)
    mean = float(x.mean())
    if x.size < 2:
        return mean, mean
    half = t_ppf(0.5 + confidence / 2.0, x.size - 1) * float(x.std(ddof=1)) / sqrt(x.size)
    return mean - half, mean + half


def describe(values: ArrayLike, confidence: float = 0.95) -> Summary:
    x = _sample(values)
    variance = float(x.var(ddof=1)) if x.size > 1 else 0.0
    low, high = mean_ci(x, confidence)
    return Summary(
        n=int(x.size),
        mean=float(x.mean()),
        median=quantile(x, 0.5),
        variance=variance,
        sd=sqrt(variance),
        sem=sqrt(variance / x.size),
        minimum=float(x.min()),
        q1=quantile(x, 0.25),
        q3=quantile(x, 0.75),
        maximum=float(x.max()),
        ci_low=low,
        ci_high=high,
        confidence=confidence,
    )


def rank(values: ArrayLike) -> tuple[FloatArray, NDArray[np.int64]]:
    """Ranks from 1, ties sharing the mean of the ranks they span, and the size of each tie
    group. O(n log n)."""
    x = _sample(values)
    order = np.argsort(x, kind="stable")
    ordered = x[order]
    start = np.flatnonzero(np.r_[True, ordered[1:] != ordered[:-1]])
    end = np.r_[start[1:], x.size]
    ranks = np.empty(x.size)
    ranks[order] = np.repeat((start + end + 1) / 2.0, end - start)
    return ranks, (end - start).astype(np.int64)


# -- results ------------------------------------------------------------------------------
@dataclass(frozen=True)
class TestResult:
    """What a test found. ``p_value`` is two-sided unless the test has no direction."""

    __test__ = False  # not a pytest class

    test: str
    statistic: float
    p_value: float
    df: tuple[float, ...] = ()
    effect: str = ""
    effect_size: float | None = None
    estimate: float | None = None  # e.g. difference of means, in the outcome's units
    ci_low: float | None = None
    ci_high: float | None = None
    n: tuple[int, ...] = ()
    notes: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        # A result holds plain Python numbers, whatever NumPy scalars the arithmetic produced.
        for name in ("statistic", "p_value", "effect_size", "estimate", "ci_low", "ci_high"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, float(value))
        object.__setattr__(self, "df", tuple(float(d) for d in self.df))
        object.__setattr__(self, "n", tuple(int(size) for size in self.n))

    def to_dict(self) -> dict:
        return asdict(self)


# -- two groups, parametric ---------------------------------------------------------------
def cohens_d(a: ArrayLike, b: ArrayLike) -> float:
    """Standardized mean difference with the pooled standard deviation."""
    x, y = _sample(a, 2), _sample(b, 2)
    pooled = ((x.size - 1) * x.var(ddof=1) + (y.size - 1) * y.var(ddof=1)) / (x.size + y.size - 2)
    if pooled == 0:
        return 0.0 if x.mean() == y.mean() else float(np.sign(x.mean() - y.mean()) * np.inf)
    return float((x.mean() - y.mean()) / sqrt(pooled))


def hedges_g(a: ArrayLike, b: ArrayLike) -> float:
    """Cohen's d with the small-sample correction ``1 - 3 / (4(n1 + n2) - 9)``."""
    n = np.asarray(a).size + np.asarray(b).size
    return cohens_d(a, b) * (1.0 - 3.0 / (4.0 * n - 9.0))


def _t_result(
    name: str, x: FloatArray, y: FloatArray, se: float, df: float, confidence: float
) -> TestResult:
    difference = float(x.mean() - y.mean())
    if se == 0:
        t = 0.0 if difference == 0 else float(np.sign(difference) * np.inf)
        p = 1.0 if difference == 0 else 0.0
        low = high = difference
    else:
        t = difference / se
        p = t_two_sided(t, df)
        half = t_ppf(0.5 + confidence / 2.0, df) * se
        low, high = difference - half, difference + half
    return TestResult(
        test=name,
        statistic=t,
        p_value=p,
        df=(df,),
        effect="Hedges' g",
        effect_size=hedges_g(x, y),
        estimate=difference,
        ci_low=low,
        ci_high=high,
        n=(int(x.size), int(y.size)),
    )


def welch_t(a: ArrayLike, b: ArrayLike, confidence: float = 0.95) -> TestResult:
    """Welch's t-test: two independent groups, variances not assumed equal.

    ``t = (m1 - m2) / sqrt(v1/n1 + v2/n2)`` with Welch–Satterthwaite degrees of freedom.
    """
    x, y = _sample(a, 2), _sample(b, 2)
    vx, vy = x.var(ddof=1) / x.size, y.var(ddof=1) / y.size
    se = sqrt(vx + vy)
    if se == 0:
        df = float(x.size + y.size - 2)
    else:
        df = float((vx + vy) ** 2 / (vx**2 / (x.size - 1) + vy**2 / (y.size - 1)))
    return _t_result("Welch's t-test", x, y, se, df, confidence)


def student_t(a: ArrayLike, b: ArrayLike, confidence: float = 0.95) -> TestResult:
    """Student's t-test: two independent groups with a common variance."""
    x, y = _sample(a, 2), _sample(b, 2)
    df = float(x.size + y.size - 2)
    pooled = ((x.size - 1) * x.var(ddof=1) + (y.size - 1) * y.var(ddof=1)) / df
    se = sqrt(pooled * (1.0 / x.size + 1.0 / y.size))
    return _t_result("Student's t-test", x, y, se, df, confidence)


def paired_t(a: ArrayLike, b: ArrayLike, confidence: float = 0.95) -> TestResult:
    """Paired t-test: the same seeds run under two conditions, compared seed by seed."""
    x, y = _sample(a, 2), _sample(b, 2)
    if x.size != y.size:
        raise ValueError("paired samples must have the same length")
    diff = x - y
    se = float(diff.std(ddof=1)) / sqrt(diff.size)
    df = float(diff.size - 1)
    mean = float(diff.mean())
    if se == 0:
        t, p, half = (0.0, 1.0, 0.0) if mean == 0 else (float(np.sign(mean) * np.inf), 0.0, 0.0)
    else:
        t = mean / se
        p = t_two_sided(t, df)
        half = t_ppf(0.5 + confidence / 2.0, df) * se
    return TestResult(
        test="Paired t-test",
        statistic=t,
        p_value=p,
        df=(df,),
        effect="Cohen's dz",
        effect_size=mean / float(diff.std(ddof=1)) if se else None,
        estimate=mean,
        ci_low=mean - half,
        ci_high=mean + half,
        n=(int(diff.size),),
    )


# -- several groups -----------------------------------------------------------------------
def _groups(groups: Sequence[ArrayLike], minimum: int = 2) -> list[FloatArray]:
    samples = [_sample(g, minimum) for g in groups]
    if len(samples) < 2:
        raise ValueError("need at least two groups")
    return samples


def one_way_anova(groups: Sequence[ArrayLike]) -> TestResult:
    """One-way analysis of variance: ``F = (SSB / (k - 1)) / (SSW / (N - k))``.

    It assumes that every group has the same variance; :func:`welch_anova` does not.
    The effect size is eta squared, the share of the total variance between groups.
    Complexity: O(N) for N observations.
    """
    samples = _groups(groups)
    everything = np.concatenate(samples)
    grand = everything.mean()
    between = sum(s.size * (s.mean() - grand) ** 2 for s in samples)
    within = sum(((s - s.mean()) ** 2).sum() for s in samples)
    df1, df2 = len(samples) - 1, everything.size - len(samples)
    if df2 <= 0:
        raise ValueError("need more observations than groups")
    if within == 0:
        f, p = (0.0, 1.0) if between == 0 else (float("inf"), 0.0)
    else:
        f = float((between / df1) / (within / df2))
        p = f_sf(f, df1, df2)
    total = between + within
    return TestResult(
        test="One-way ANOVA",
        statistic=f,
        p_value=p,
        df=(float(df1), float(df2)),
        effect="eta squared",
        effect_size=float(between / total) if total > 0 else 0.0,
        n=tuple(int(s.size) for s in samples),
    )


def welch_anova(groups: Sequence[ArrayLike]) -> TestResult:
    """Welch's analysis of variance: do several means differ, whatever their variances?

    Each group mean is weighted by its precision ``w = n / s²``, so a noisy group counts for
    less. With ``W = Σw``, the weighted mean ``m_w = Σ w m / W`` and
    ``Λ = Σ (1 - w / W)² / (n - 1)``::

        F = [Σ w (m - m_w)² / (k - 1)] / [1 + 2 (k - 2) Λ / (k² - 1)]

    is referred to an F distribution with ``k - 1`` and ``(k² - 1) / (3 Λ)`` degrees of freedom
    (Welch, 1951). The second is rarely a whole number. With two groups ``F`` is the square of
    Welch's t and the p-value is the same.

    The effect size is eta squared ``SSB / SST``, the share of the sample's total variance that
    lies between the group means. It describes the sample and assumes nothing.

    Raises ``ValueError`` if a group has no variance: its weight would be infinite.
    Complexity: O(N) for N observations.
    """
    samples = _groups(groups)
    k = len(samples)
    sizes = np.array([s.size for s in samples], dtype=np.float64)
    means = np.array([s.mean() for s in samples])
    variances = np.array([s.var(ddof=1) for s in samples])
    if (variances == 0).any():
        raise ValueError("Welch's ANOVA is undefined when a group has no variance")
    weights = sizes / variances
    total_weight = weights.sum()
    weighted_mean = float((weights * means).sum() / total_weight)
    spread = float(((1.0 - weights / total_weight) ** 2 / (sizes - 1.0)).sum())
    df1 = k - 1.0
    df2 = (k * k - 1.0) / (3.0 * spread)
    numerator = float((weights * (means - weighted_mean) ** 2).sum()) / df1
    f = numerator / (1.0 + 2.0 * (k - 2.0) * spread / (k * k - 1.0))
    everything = np.concatenate(samples)
    grand = everything.mean()
    between = float((sizes * (means - grand) ** 2).sum())
    total = float(((everything - grand) ** 2).sum())
    return TestResult(
        test="Welch's ANOVA",
        statistic=f,
        p_value=f_sf(f, df1, df2),
        df=(df1, float(df2)),
        effect="eta squared",
        effect_size=between / total if total > 0 else 0.0,
        n=tuple(int(s.size) for s in samples),
    )


def brown_forsythe(groups: Sequence[ArrayLike]) -> TestResult:
    """Brown–Forsythe test of equal variances: ANOVA on absolute deviations from the median.

    It is the median-centred Levene test, robust to non-normal data.
    """
    samples = _groups(groups)
    spread = [np.abs(s - np.median(s)) for s in samples]
    result = one_way_anova(spread)
    return TestResult(
        test="Brown–Forsythe test",
        statistic=result.statistic,
        p_value=result.p_value,
        df=result.df,
        n=result.n,
    )


def kruskal_wallis(groups: Sequence[ArrayLike]) -> TestResult:
    """Kruskal–Wallis H: do several groups share one distribution? Rank-based, tie-corrected."""
    samples = _groups(groups, 1)
    sizes = [s.size for s in samples]
    ranks, ties = rank(np.concatenate(samples))
    n = ranks.size
    total = 0.0
    start = 0
    for size in sizes:
        total += ranks[start : start + size].sum() ** 2 / size
        start += size
    h = 12.0 / (n * (n + 1)) * total - 3.0 * (n + 1)
    correction = 1.0 - float((ties**3 - ties).sum()) / (n**3 - n)
    if correction == 0:  # every value is identical
        return TestResult("Kruskal–Wallis H", 0.0, 1.0, (float(len(samples) - 1),), n=tuple(sizes))
    h /= correction
    return TestResult(
        test="Kruskal–Wallis H",
        statistic=float(h),
        p_value=chi2_sf(h, len(samples) - 1),
        df=(float(len(samples) - 1),),
        effect="epsilon squared",
        effect_size=float(h / (n - 1)),
        n=tuple(int(s) for s in sizes),
    )


# -- two groups, rank-based ---------------------------------------------------------------
def _u_counts(n1: int, n2: int) -> FloatArray:
    """How many of the C(n1 + n2, n1) orderings give each U in 0..n1·n2 (no ties).

    The generating function is the Gaussian binomial coefficient
    ``prod_{i=1..n1} (1 - q^(n2+i)) / (1 - q^i)``, built factor by factor. O(n1 · n1 · n2).
    """
    counts = np.zeros(n1 * n2 + 1)
    counts[0] = 1.0
    for i in range(1, n1 + 1):
        shift = n2 + i
        if shift < counts.size:
            counts[shift:] -= counts[:-shift].copy()
        for residue in range(min(i, counts.size)):  # divide by (1 - q^i): a running sum
            counts[residue::i] = np.cumsum(counts[residue::i])
    return counts


def cliffs_delta(a: ArrayLike, b: ArrayLike) -> float:
    """``P(a > b) - P(a < b)`` over all pairs: −1 (always smaller) to +1 (always larger)."""
    x, y = _sample(a), _sample(b)
    return float(np.sign(x[:, None] - y[None, :]).mean())


def mann_whitney_u(a: ArrayLike, b: ArrayLike, exact: bool | None = None) -> TestResult:
    """Mann–Whitney U test: does one group tend to give larger values than the other?

    The exact null distribution is used when there are no ties and the samples are small
    (``n1 · n2 <= 400``); otherwise the normal approximation with tie and continuity corrections.
    ``statistic`` is U for the first sample.
    """
    x, y = _sample(a), _sample(b)
    n1, n2 = x.size, y.size
    ranks, ties = rank(np.concatenate([x, y]))
    u1 = float(ranks[:n1].sum() - n1 * (n1 + 1) / 2.0)
    larger = max(u1, n1 * n2 - u1)
    tied = bool((ties > 1).any())
    if exact is None:
        exact = not tied and n1 * n2 <= 400
    if exact:
        if tied:
            raise ValueError("the exact test needs data without ties")
        counts = _u_counts(n1, n2)
        p = min(1.0, 2.0 * float(counts[int(np.ceil(larger)) :].sum() / counts.sum()))
        note = "exact null distribution"
    else:
        n = n1 + n2
        variance = n1 * n2 / 12.0 * ((n + 1) - float((ties**3 - ties).sum()) / (n * (n - 1)))
        if variance == 0:
            p = 1.0
        else:
            p = min(1.0, 2.0 * normal_sf((larger - n1 * n2 / 2.0 - 0.5) / sqrt(variance)))
        note = "normal approximation with tie and continuity corrections"
    return TestResult(
        test="Mann–Whitney U",
        statistic=u1,
        p_value=p,
        effect="Cliff's delta",
        effect_size=2.0 * u1 / (n1 * n2) - 1.0,
        n=(int(n1), int(n2)),
        notes=(note,),
    )


# -- counts -------------------------------------------------------------------------------
def chi_square(table: ArrayLike) -> TestResult:
    """Pearson's chi-square test of independence on a table of counts (no Yates correction).

    The effect size is Cramér's V. A note is added when an expected count is below 5, where
    the chi-square approximation becomes unreliable.
    """
    observed = np.asarray(table, dtype=np.float64)
    if observed.ndim != 2 or min(observed.shape) < 2:
        raise ValueError("need a table with at least two rows and two columns")
    if (observed < 0).any() or observed.sum() == 0:
        raise ValueError("counts must be non-negative and not all zero")
    rows, columns = observed.sum(axis=1, keepdims=True), observed.sum(axis=0, keepdims=True)
    if (rows == 0).any() or (columns == 0).any():
        raise ValueError("every row and column needs at least one observation")
    total = observed.sum()
    expected = rows * columns / total
    statistic = float(((observed - expected) ** 2 / expected).sum())
    df = (observed.shape[0] - 1) * (observed.shape[1] - 1)
    notes = ("an expected count is below 5",) if (expected < 5).any() else ()
    return TestResult(
        test="Chi-square test of independence",
        statistic=statistic,
        p_value=chi2_sf(statistic, df),
        df=(float(df),),
        effect="Cramér's V",
        effect_size=sqrt(statistic / (total * (min(observed.shape) - 1))),
        n=(int(total),),
        notes=notes,
    )


# -- association --------------------------------------------------------------------------
def pearson_r(a: ArrayLike, b: ArrayLike) -> TestResult:
    """Pearson correlation with its t-test (``df = n - 2``)."""
    x, y = _sample(a, 3), _sample(b, 3)
    if x.size != y.size:
        raise ValueError("both variables need the same number of observations")
    dx, dy = x - x.mean(), y - y.mean()
    scale = sqrt(float((dx**2).sum() * (dy**2).sum()))
    if scale == 0:
        raise ValueError("a constant variable has no correlation")
    r = max(-1.0, min(1.0, float((dx * dy).sum() / scale)))
    df = float(x.size - 2)
    p = 0.0 if abs(r) == 1.0 else t_two_sided(r * sqrt(df / (1.0 - r * r)), df)
    return TestResult("Pearson correlation", r, p, (df,), "r", r, n=(int(x.size),))


def spearman_rho(a: ArrayLike, b: ArrayLike) -> TestResult:
    """Spearman rank correlation: Pearson's r on the ranks."""
    result = pearson_r(rank(a)[0], rank(b)[0])
    return TestResult(
        "Spearman correlation",
        result.statistic,
        result.p_value,
        result.df,
        "rho",
        n=result.n,
        effect_size=result.statistic,
    )


def correlation_matrix(columns: Sequence[ArrayLike]) -> FloatArray:
    """Pearson correlations between variables, shape ``(k, k)``; NaN for a constant variable."""
    data = np.stack([_sample(c, 2) for c in columns])
    centred = data - data.mean(axis=1, keepdims=True)
    norm = np.sqrt((centred**2).sum(axis=1))
    with np.errstate(invalid="ignore", divide="ignore"):
        return (centred @ centred.T) / np.outer(norm, norm)


# -- resampling ---------------------------------------------------------------------------
def bootstrap_ci(
    values: ArrayLike,
    gen: np.random.Generator,
    statistic: Callable[..., FloatArray] = np.mean,
    resamples: int = 5000,
    confidence: float = 0.95,
) -> tuple[float, float]:
    """Percentile bootstrap interval of a statistic. ``statistic`` must accept ``axis=``."""
    x = _sample(values, 2)
    draws = statistic(x[gen.integers(0, x.size, size=(resamples, x.size))], axis=1)
    tail = (1.0 - confidence) / 2.0
    return quantile(draws, tail), quantile(draws, 1.0 - tail)


def permutation_test(
    a: ArrayLike, b: ArrayLike, gen: np.random.Generator, resamples: int = 10000
) -> TestResult:
    """Permutation test of a difference in means: shuffle the group labels and count how often
    the shuffled difference is at least as large. Assumes only exchangeability under H0.

    ``p = (1 + hits) / (1 + resamples)``, which can never be exactly zero.
    """
    x, y = _sample(a), _sample(b)
    observed = float(x.mean() - y.mean())
    pooled = np.concatenate([x, y])
    shuffled = gen.permuted(np.tile(pooled, (resamples, 1)), axis=1)
    differences = shuffled[:, : x.size].mean(axis=1) - shuffled[:, x.size :].mean(axis=1)
    hits = int((np.abs(differences) >= abs(observed) - 1e-12).sum())
    return TestResult(
        test="Permutation test",
        statistic=observed,
        p_value=(1 + hits) / (1 + resamples),
        estimate=observed,
        n=(int(x.size), int(y.size)),
        notes=(f"{resamples} random relabellings",),
    )


# -- multiple comparisons -----------------------------------------------------------------
def holm(p_values: Sequence[float]) -> list[float]:
    """Holm's step-down adjustment: controls the family-wise error rate without assuming
    independence. Returns adjusted p-values in the original order."""
    p = np.asarray(p_values, dtype=np.float64)
    order = np.argsort(p, kind="stable")
    scaled = (p.size - np.arange(p.size)) * p[order]
    adjusted = np.empty(p.size)
    adjusted[order] = np.minimum(1.0, np.maximum.accumulate(scaled))
    return [float(v) for v in adjusted]
