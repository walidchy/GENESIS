"""Every statistical routine against SciPy or NumPy on seeded random data."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import stats as sp

from app.analytics import stats as st

RTOL = 1e-8


def samples(seed: int, sizes=(7, 12), shift=0.6, scale=(1.0, 2.3)):
    gen = np.random.default_rng(seed)
    return [gen.normal(i * shift, scale[i % len(scale)], n) for i, n in enumerate(sizes)]


# -- description --------------------------------------------------------------------------
@pytest.mark.parametrize("seed", range(4))
def test_describe_matches_numpy_and_scipy(seed):
    x = np.random.default_rng(seed).gamma(2.0, 3.0, 5 + 9 * seed)
    s = st.describe(x, confidence=0.9)
    assert s.n == x.size
    assert s.mean == pytest.approx(x.mean())
    assert s.median == pytest.approx(np.median(x))
    assert s.variance == pytest.approx(x.var(ddof=1))
    assert s.sem == pytest.approx(sp.sem(x))
    assert (s.q1, s.q3) == pytest.approx(tuple(np.quantile(x, [0.25, 0.75])))
    low, high = sp.t.interval(0.9, x.size - 1, loc=x.mean(), scale=sp.sem(x))
    assert (s.ci_low, s.ci_high) == pytest.approx((low, high), rel=RTOL)
    assert s.to_dict()["maximum"] == x.max()


def test_one_observation_has_no_spread_and_a_degenerate_interval():
    s = st.describe([4.0])
    assert (s.variance, s.sd, s.ci_low, s.ci_high) == (0.0, 0.0, 4.0, 4.0)
    with pytest.raises(ValueError):
        st.describe([])
    with pytest.raises(ValueError):
        st.describe([1.0, float("nan")])


def test_quantile_and_ranks_match_the_reference():
    x = np.array([3.0, 1.0, 4.0, 1.0, 5.0, 9.0, 2.0, 6.0, 5.0, 3.0, 5.0])
    for q in (0.0, 0.1, 0.33, 0.5, 0.9, 1.0):
        assert st.quantile(x, q) == pytest.approx(np.quantile(x, q))
    ranks, ties = st.rank(x)
    assert ranks == pytest.approx(sp.rankdata(x))
    assert sorted(ties.tolist()) == [1, 1, 1, 1, 2, 2, 3]  # 1,1 | 2 | 3,3 | 4 | 5,5,5 | 6 | 9


# -- t-tests ------------------------------------------------------------------------------
@pytest.mark.parametrize("seed", range(5))
def test_welch_and_student_t_match_scipy(seed):
    a, b = samples(seed)
    for ours, equal in ((st.welch_t(a, b), False), (st.student_t(a, b), True)):
        ref = sp.ttest_ind(a, b, equal_var=equal)
        assert ours.statistic == pytest.approx(ref.statistic, rel=RTOL)
        assert ours.p_value == pytest.approx(ref.pvalue, rel=RTOL)
        assert ours.df[0] == pytest.approx(ref.df, rel=RTOL)
        interval = ref.confidence_interval(0.95)
        assert (ours.ci_low, ours.ci_high) == pytest.approx((interval.low, interval.high), rel=1e-7)
        assert ours.estimate == pytest.approx(a.mean() - b.mean())
        assert ours.n == (a.size, b.size)


@pytest.mark.parametrize("seed", range(3))
def test_paired_t_matches_scipy(seed):
    gen = np.random.default_rng(seed)
    a = gen.normal(10, 2, 9)
    b = a + gen.normal(0.8, 1.0, 9)
    ours, ref = st.paired_t(a, b), sp.ttest_rel(a, b)
    assert ours.statistic == pytest.approx(ref.statistic, rel=RTOL)
    assert ours.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    with pytest.raises(ValueError):
        st.paired_t(a, b[:-1])


def test_identical_constant_groups_are_not_different():
    result = st.welch_t([2.0, 2.0, 2.0], [2.0, 2.0, 2.0])
    assert (result.statistic, result.p_value, result.effect_size) == (0.0, 1.0, 0.0)
    assert st.one_way_anova([[1.0, 1.0], [1.0, 1.0]]).p_value == 1.0


def test_effect_sizes():
    a, b = [2.0, 4.0, 6.0, 8.0], [1.0, 3.0, 5.0, 7.0]
    pooled_sd = np.sqrt((np.var(a, ddof=1) + np.var(b, ddof=1)) / 2)
    assert st.cohens_d(a, b) == pytest.approx(1.0 / pooled_sd)
    assert st.hedges_g(a, b) == pytest.approx(st.cohens_d(a, b) * (1 - 3 / 23))
    assert st.cliffs_delta([5, 6, 7], [1, 2, 3]) == 1.0
    assert st.cliffs_delta([1, 2, 3], [1, 2, 3]) == 0.0


# -- several groups -----------------------------------------------------------------------
@pytest.mark.parametrize("seed", range(4))
def test_anova_kruskal_and_brown_forsythe_match_scipy(seed):
    groups = samples(seed, sizes=(6, 9, 5, 11), shift=0.5, scale=(1.0, 1.6, 0.7))
    anova, ref = st.one_way_anova(groups), sp.f_oneway(*groups)
    assert anova.statistic == pytest.approx(ref.statistic, rel=RTOL)
    assert anova.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    assert anova.df == (3.0, 27.0)
    assert 0.0 <= anova.effect_size <= 1.0

    kruskal, ref = st.kruskal_wallis(groups), sp.kruskal(*groups)
    assert kruskal.statistic == pytest.approx(ref.statistic, rel=RTOL)
    assert kruskal.p_value == pytest.approx(ref.pvalue, rel=RTOL)

    spread, ref = st.brown_forsythe(groups), sp.levene(*groups, center="median")
    assert spread.statistic == pytest.approx(ref.statistic, rel=RTOL)
    assert spread.p_value == pytest.approx(ref.pvalue, rel=RTOL)


@pytest.mark.parametrize("seed", range(6))
def test_welch_anova_matches_scipy(seed):
    # unequal sizes and very unequal spreads: the case the classical test is not made for
    groups = samples(seed, sizes=(6, 9, 5, 11), shift=0.5, scale=(1.0, 4.0, 0.3))
    ours, ref = st.welch_anova(groups), sp.f_oneway(*groups, equal_var=False)
    assert ours.test == "Welch's ANOVA"
    assert ours.statistic == pytest.approx(ref.statistic, rel=RTOL)
    assert ours.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    assert ours.df[0] == 3.0
    assert 0.0 < ours.df[1] < 27.0  # never more than the classical N - k, usually far fewer
    assert ours.effect_size == pytest.approx(st.one_way_anova(groups).effect_size)
    assert ours.n == (6, 9, 5, 11)


def test_welch_anova_of_two_groups_is_welch_t_squared():
    a, b = samples(11, sizes=(7, 13), scale=(0.4, 2.5))
    anova, t = st.welch_anova([a, b]), st.welch_t(a, b)
    assert anova.statistic == pytest.approx(t.statistic**2)
    assert anova.df == pytest.approx((1.0, t.df[0]))
    assert anova.p_value == pytest.approx(t.p_value)


def test_welch_anova_needs_variance_in_every_group():
    with pytest.raises(ValueError, match="no variance"):
        st.welch_anova([[1.0, 2.0, 3.0], [5.0, 5.0, 5.0], [2.0, 4.0, 9.0]])
    with pytest.raises(ValueError):
        st.welch_anova([[1.0, 2.0, 3.0]])


def test_a_result_holds_plain_python_numbers():
    groups = samples(2, sizes=(6, 9, 5), scale=(1.0, 2.0, 0.5))
    results = [
        st.welch_t(groups[0], groups[1]),
        st.mann_whitney_u(groups[0], groups[1]),
        st.one_way_anova(groups),
        st.welch_anova(groups),
        st.kruskal_wallis(groups),
        st.brown_forsythe(groups),
        st.chi_square([[8, 2], [3, 7]]),
        st.pearson_r(groups[0], groups[1][:6]),
    ]
    for result in results:
        numbers = [result.statistic, result.p_value, *result.df]
        numbers += [v for v in (result.effect_size, result.estimate) if v is not None]
        assert all(type(value) is float for value in numbers), result.test
        assert all(type(size) is int for size in result.n), result.test


def test_kruskal_wallis_corrects_for_ties():
    groups = [[1, 2, 2, 3, 3, 3], [2, 3, 4, 4, 5], [3, 3, 5, 6, 6, 7]]
    ours, ref = st.kruskal_wallis(groups), sp.kruskal(*groups)
    assert ours.statistic == pytest.approx(ref.statistic, rel=RTOL)
    assert ours.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    assert st.kruskal_wallis([[4, 4], [4, 4]]).p_value == 1.0


# -- Mann–Whitney -------------------------------------------------------------------------
@pytest.mark.parametrize(("seed", "sizes"), [(0, (4, 5)), (1, (8, 8)), (2, (3, 12)), (3, (10, 7))])
def test_mann_whitney_exact_matches_scipy(seed, sizes):
    a, b = samples(seed, sizes=sizes)
    ours, ref = st.mann_whitney_u(a, b), sp.mannwhitneyu(a, b, method="exact")
    assert ours.statistic == ref.statistic
    assert ours.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    assert ours.effect_size == pytest.approx(st.cliffs_delta(a, b))
    assert "exact" in ours.notes[0]


@pytest.mark.parametrize("seed", range(4))
def test_mann_whitney_with_ties_matches_the_asymptotic_reference(seed):
    gen = np.random.default_rng(seed)
    a, b = gen.integers(0, 9, 14).astype(float), gen.integers(2, 12, 17).astype(float)
    ours, ref = st.mann_whitney_u(a, b), sp.mannwhitneyu(a, b, method="asymptotic")
    assert ours.statistic == ref.statistic
    assert ours.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    with pytest.raises(ValueError):
        st.mann_whitney_u(a, b, exact=True)


def test_the_exact_u_distribution_counts_every_ordering():
    from math import comb

    for n1, n2 in ((1, 1), (3, 4), (6, 5), (9, 12)):
        counts = st._u_counts(n1, n2)
        assert counts.sum() == comb(n1 + n2, n1)
        assert counts == pytest.approx(counts[::-1])  # the null distribution is symmetric
        assert counts[0] == 1


# -- counts and association ---------------------------------------------------------------
@pytest.mark.parametrize("table", [[[12, 30], [25, 18]], [[40, 22, 9], [31, 35, 20], [5, 14, 28]]])
def test_chi_square_matches_scipy(table):
    ours = st.chi_square(table)
    ref = sp.chi2_contingency(table, correction=False)
    assert ours.statistic == pytest.approx(ref.statistic, rel=RTOL)
    assert ours.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    assert ours.df == (float(ref.dof),)
    assert ours.effect_size == pytest.approx(sp.contingency.association(np.array(table)))
    assert ours.notes == ()


def test_chi_square_flags_small_expected_counts_and_rejects_bad_tables():
    assert st.chi_square([[1, 2], [3, 4]]).notes == ("an expected count is below 5",)
    for bad in ([[1, 2]], [[0, 0], [1, 2]], [[-1, 2], [3, 4]]):
        with pytest.raises(ValueError):
            st.chi_square(bad)


@pytest.mark.parametrize("seed", range(3))
def test_correlations_match_scipy(seed):
    gen = np.random.default_rng(seed)
    x = gen.normal(size=15)
    y = 0.6 * x + gen.normal(size=15)
    z = gen.exponential(size=15)
    pearson, ref = st.pearson_r(x, y), sp.pearsonr(x, y)
    assert pearson.statistic == pytest.approx(ref.statistic, rel=RTOL)
    assert pearson.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    spearman, ref = st.spearman_rho(x, z), sp.spearmanr(x, z)
    assert spearman.statistic == pytest.approx(ref.statistic, rel=RTOL)
    assert spearman.p_value == pytest.approx(ref.pvalue, rel=RTOL)
    assert st.correlation_matrix([x, y, z]) == pytest.approx(np.corrcoef([x, y, z]))
    with pytest.raises(ValueError):
        st.pearson_r(x, np.ones(15))


# -- resampling and corrections -----------------------------------------------------------
def test_bootstrap_interval_agrees_with_scipy_and_is_reproducible():
    x = np.random.default_rng(3).gamma(2.0, 2.0, 40)
    low, high = st.bootstrap_ci(x, np.random.default_rng(11), resamples=8000)
    ref = sp.bootstrap(
        (x,), np.mean, n_resamples=8000, method="percentile", random_state=11
    ).confidence_interval
    assert (low, high) == pytest.approx((ref.low, ref.high), abs=0.08)
    assert low < x.mean() < high
    assert st.bootstrap_ci(x, np.random.default_rng(11), resamples=8000) == (low, high)
    median = st.bootstrap_ci(x, np.random.default_rng(1), statistic=np.median, resamples=2000)
    assert median[0] < np.median(x) < median[1]


def test_permutation_test_approaches_the_exact_answer():
    a, b = [9.1, 9.4, 9.9, 10.3, 10.8, 11.2], [1.0, 1.3, 2.2, 2.8, 3.1, 3.9]
    result = st.permutation_test(a, b, np.random.default_rng(7), resamples=20000)
    # Only the true labelling and its mirror are this extreme: 2 of C(12, 6) = 924.
    assert result.p_value == pytest.approx(2 / 924, abs=1.2e-3)
    same = st.permutation_test([1.0, 2.0, 3.0, 4.0], [1.5, 2.5, 3.5, 2.0], np.random.default_rng(7))
    assert same.p_value > 0.3


def test_holm_adjustment():
    assert st.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert st.holm([0.5, 0.9]) == pytest.approx([1.0, 1.0])
    assert st.holm([]) == []
    adjusted = st.holm([0.001, 0.2, 0.012, 0.03])
    assert all(a >= p for a, p in zip(adjusted, [0.001, 0.2, 0.012, 0.03], strict=True))
