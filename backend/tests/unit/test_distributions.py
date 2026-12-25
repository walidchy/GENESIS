"""The hand-written distributions against SciPy, across the range the tests actually use."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import special, stats

from app.analytics import distributions as d

RTOL = 1e-9


@pytest.mark.parametrize("a", [0.5, 1.0, 2.5, 9.0, 40.0, 500.0, 5000.0])
@pytest.mark.parametrize("b", [0.5, 1.0, 3.0, 25.0, 800.0])
def test_incomplete_beta_matches_scipy(a, b):
    for x in (1e-6, 0.01, 0.2, 0.5, 0.8, 0.99, 1 - 1e-6):
        assert d.betainc(a, b, x) == pytest.approx(special.betainc(a, b, x), rel=RTOL, abs=1e-300)


@pytest.mark.parametrize("a", [0.5, 1.0, 3.5, 20.0, 250.0])
def test_incomplete_gamma_matches_scipy(a):
    for x in (1e-4, 0.3, 1.0, 5.0, 30.0, 400.0):
        assert d.gammainc(a, x) == pytest.approx(special.gammainc(a, x), rel=RTOL, abs=1e-14)
        assert d.gammaincc(a, x) == pytest.approx(special.gammaincc(a, x), rel=RTOL, abs=1e-300)


def test_incomplete_functions_at_their_limits():
    assert d.betainc(2.0, 3.0, 0.0) == 0.0
    assert d.betainc(2.0, 3.0, 1.0) == 1.0
    assert d.gammaincc(2.0, 0.0) == 1.0
    with pytest.raises(ValueError):
        d.betainc(0.0, 1.0, 0.5)
    with pytest.raises(ValueError):
        d.gammainc(-1.0, 0.5)


def test_normal_distribution_matches_scipy():
    for z in (-8.0, -3.0, -1.0, 0.0, 0.4, 2.0, 6.0):
        assert d.normal_cdf(z) == pytest.approx(stats.norm.cdf(z), rel=RTOL)
        assert d.normal_sf(z) == pytest.approx(stats.norm.sf(z), rel=RTOL)
    for p in (1e-12, 1e-5, 0.01, 0.025, 0.3, 0.5, 0.9, 0.975, 1 - 1e-9):
        assert d.normal_ppf(p) == pytest.approx(stats.norm.ppf(p), rel=1e-9, abs=1e-12)


@pytest.mark.parametrize("df", [1, 2, 3.7, 9, 29, 120, 5000])
def test_student_t_matches_scipy(df):
    for t in (-30.0, -2.5, -0.3, 0.0, 0.7, 1.96, 4.0, 60.0):
        assert d.t_sf(t, df) == pytest.approx(stats.t.sf(t, df), rel=RTOL, abs=1e-300)
        assert d.t_cdf(t, df) == pytest.approx(stats.t.cdf(t, df), rel=RTOL, abs=1e-300)
        assert d.t_two_sided(t, df) == pytest.approx(2 * stats.t.sf(abs(t), df), rel=RTOL)
    for p in (0.001, 0.025, 0.2, 0.5, 0.8, 0.975, 0.9995):
        assert d.t_ppf(p, df) == pytest.approx(stats.t.ppf(p, df), rel=1e-9, abs=1e-11)


@pytest.mark.parametrize(("df1", "df2"), [(1, 4), (2, 12), (3, 36), (7, 200), (20, 5)])
def test_fisher_f_matches_scipy(df1, df2):
    for f in (0.01, 0.5, 1.0, 3.2, 12.0, 90.0):
        assert d.f_sf(f, df1, df2) == pytest.approx(stats.f.sf(f, df1, df2), rel=RTOL)
    assert d.f_sf(0.0, df1, df2) == 1.0


@pytest.mark.parametrize("df", [1, 2, 5, 17, 80])
def test_chi_square_matches_scipy(df):
    for x in (0.001, 0.5, 3.84, 11.0, 60.0, 300.0):
        assert d.chi2_sf(x, df) == pytest.approx(stats.chi2.sf(x, df), rel=RTOL, abs=1e-300)


def test_quantiles_invert_their_cdf():
    gen = np.random.default_rng(5)
    for p in gen.uniform(0.001, 0.999, 40):
        df = float(gen.uniform(1.0, 60.0))
        assert d.t_cdf(d.t_ppf(float(p), df), df) == pytest.approx(float(p), abs=1e-10)
        assert d.normal_cdf(d.normal_ppf(float(p))) == pytest.approx(float(p), abs=1e-12)
