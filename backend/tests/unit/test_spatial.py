"""The spatial hash grid must return exactly the brute-force answer."""

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy.spatial import cKDTree

from app.simulation.geometry import Geometry, wrap_angle
from app.simulation.spatial import NeighbourIndex, SpatialHashGrid, first_per_query


def brute_force_pairs(geom: Geometry, qx, qy, px, py, radius) -> set[tuple[int, int]]:
    dx, dy = geom.delta(qx[:, None], qy[:, None], px[None, :], py[None, :])
    within = np.hypot(dx, dy) <= np.broadcast_to(radius, qx.shape)[:, None]
    return {(int(i), int(j)) for i, j in zip(*np.nonzero(within), strict=True)}


@pytest.mark.parametrize("wrap", [False, True])
@pytest.mark.parametrize("cell_size", [25.0, 60.0, 400.0])
def test_query_matches_brute_force(wrap: bool, cell_size: float) -> None:
    rng = np.random.default_rng(0)
    geom = Geometry(500.0, 300.0, wrap)
    px, py = rng.uniform(0, 500, 800), rng.uniform(0, 300, 800)
    qx, qy = rng.uniform(0, 500, 120), rng.uniform(0, 300, 120)
    radius = rng.uniform(5, 70, 120)
    grid = SpatialHashGrid(geom, cell_size)
    grid.build(px, py)
    pairs = grid.query(qx, qy, radius)
    found = set(zip(pairs.query.tolist(), pairs.point.tolist(), strict=True))
    assert len(found) == len(pairs), "duplicate pairs returned"
    assert found == brute_force_pairs(geom, qx, qy, px, py, radius)
    dx, dy = geom.delta(qx[pairs.query], qy[pairs.query], px[pairs.point], py[pairs.point])
    np.testing.assert_allclose(pairs.dist, np.hypot(dx, dy))


@settings(max_examples=40, deadline=None)
@given(
    n_points=st.integers(0, 60),
    radius=st.floats(1.0, 250.0),
    wrap=st.booleans(),
    seed=st.integers(0, 10_000),
)
def test_property_matches_brute_force(n_points: int, radius: float, wrap: bool, seed: int) -> None:
    rng = np.random.default_rng(seed)
    geom = Geometry(220.0, 180.0, wrap)
    px, py = rng.uniform(0, 220, n_points), rng.uniform(0, 180, n_points)
    qx, qy = rng.uniform(0, 220, 15), rng.uniform(0, 180, 15)
    grid = SpatialHashGrid(geom, 30.0)
    grid.build(px, py)
    pairs = grid.query(qx, qy, radius)
    found = set(zip(pairs.query.tolist(), pairs.point.tolist(), strict=True))
    assert found == brute_force_pairs(geom, qx, qy, px, py, np.float64(radius))


@pytest.mark.parametrize("wrap", [False, True])
def test_nearest_neighbour_agrees_with_kdtree(wrap: bool) -> None:
    rng = np.random.default_rng(42)
    geom = Geometry(1000.0, 1000.0, wrap)
    px, py = rng.uniform(0, 1000, 2000), rng.uniform(0, 1000, 2000)
    qx, qy = rng.uniform(0, 1000, 500), rng.uniform(0, 1000, 500)
    grid = SpatialHashGrid(geom, 100.0)
    grid.build(px, py)
    pairs = grid.query(qx, qy, 100.0)
    best = first_per_query(pairs.query, pairs.dist, qx.size)
    grid_dist = np.where(best >= 0, pairs.dist[np.maximum(best, 0)], np.inf)

    tree = cKDTree(np.c_[px, py], boxsize=(1000.0, 1000.0) if wrap else None)
    kd_dist, _ = tree.query(np.c_[qx, qy], k=1, distance_upper_bound=100.0)
    np.testing.assert_allclose(grid_dist, kd_dist)


def test_exclude_skips_self() -> None:
    geom = Geometry(100.0, 100.0, False)
    x = np.array([10.0, 12.0, 80.0])
    y = np.array([10.0, 10.0, 80.0])
    grid = SpatialHashGrid(geom, 20.0)
    grid.build(x, y)
    pairs = grid.query(x, y, 5.0, exclude=np.arange(3))
    assert sorted(zip(pairs.query.tolist(), pairs.point.tolist(), strict=True)) == [(0, 1), (1, 0)]


def test_empty_inputs() -> None:
    grid = SpatialHashGrid(Geometry(100.0, 100.0, True), 10.0)
    grid.build(np.empty(0), np.empty(0))
    assert len(grid.query(np.array([1.0]), np.array([1.0]), 50.0)) == 0
    grid.build(np.array([5.0]), np.array([5.0]))
    assert len(grid.query(np.empty(0), np.empty(0), 50.0)) == 0


def test_first_per_query_picks_minimum_and_marks_missing() -> None:
    query = np.array([2, 0, 2, 0, 2])
    key = np.array([5.0, 3.0, 1.0, 4.0, 9.0])
    best = first_per_query(query, key, 4)
    assert best.tolist() == [1, -1, 2, -1]


class TestGeometry:
    def test_wrap_delta_takes_short_way(self) -> None:
        geom = Geometry(100.0, 100.0, True)
        dx, dy = geom.delta(np.array([95.0]), np.array([2.0]), np.array([5.0]), np.array([98.0]))
        assert dx[0] == pytest.approx(10.0)
        assert dy[0] == pytest.approx(-4.0)

    def test_closed_confine_reflects_heading(self) -> None:
        geom = Geometry(100.0, 100.0, False)
        x, _y, heading, hit = geom.confine(
            np.array([105.0]), np.array([50.0]), np.array([0.0]), 2.0
        )
        assert x[0] == pytest.approx(98.0)
        assert hit[0]
        assert abs(heading[0]) == pytest.approx(np.pi)

    def test_wrap_confine_folds_positions(self) -> None:
        geom = Geometry(100.0, 50.0, True)
        x, y, _, hit = geom.confine(np.array([-1.0]), np.array([51.0]), np.array([0.3]), 1.0)
        assert (x[0], y[0]) == pytest.approx((99.0, 1.0))
        assert not hit[0]

    def test_wrap_angle_range(self) -> None:
        angles = wrap_angle(np.linspace(-20, 20, 101))
        assert angles.min() >= -np.pi
        assert angles.max() < np.pi


@settings(max_examples=60, deadline=None)
@given(
    n_points=st.integers(0, 200),
    clumped=st.booleans(),
    wrap=st.booleans(),
    seed=st.integers(0, 10_000),
)
def test_growing_disc_finds_the_brute_force_nearest(
    n_points: int, clumped: bool, wrap: bool, seed: int
) -> None:
    rng = np.random.default_rng(seed)
    geom = Geometry(400.0, 300.0, wrap)
    if clumped:  # everyone in one corner: the density estimate is badly wrong on purpose
        px, py = rng.uniform(0, 15, n_points), rng.uniform(0, 15, n_points)
    else:
        px, py = rng.uniform(0, 400, n_points), rng.uniform(0, 300, n_points)
    qx, qy = rng.uniform(0, 400, 25), rng.uniform(0, 300, 25)
    radius = rng.uniform(1, 200, 25)
    near = NeighbourIndex(geom, px, py).nearest(qx, qy, radius)
    if n_points == 0:
        assert not near.found.any()
        return
    dx, dy = geom.delta(qx[:, None], qy[:, None], px[None, :], py[None, :])
    dist = np.hypot(dx, dy)
    best = dist.min(axis=1)
    np.testing.assert_array_equal(near.found, best <= radius)
    np.testing.assert_allclose(near.dist[near.found], best[near.found])


def test_nearest_skips_the_excluded_point() -> None:
    geom = Geometry(400.0, 400.0, False)
    x, y = np.array([10.0, 14.0, 200.0]), np.array([10.0, 10.0, 200.0])
    near = NeighbourIndex(geom, x, y).nearest(x, y, 60.0, exclude=np.arange(3))
    assert near.index.tolist() == [1, 0, -1]


def test_first_per_query_breaks_ties_by_original_order_for_ungrouped_input() -> None:
    query = np.array([2, 0, 2, 0, 2])
    key = np.array([1.0, 5.0, 1.0, 3.0, 9.0])
    assert first_per_query(query, key, 4).tolist() == [3, -1, 0, -1]
