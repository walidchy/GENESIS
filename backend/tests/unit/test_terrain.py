"""Terrain generation: determinism, structure and sampling."""

from __future__ import annotations

import numpy as np
import pytest

from app.environment.terrain import (
    BIOME_KEYS,
    FERTILITY,
    HAZARD,
    build_terrain,
    value_noise,
)
from app.simulation.config import WorldConfig
from app.simulation.rng import RandomStreams


def _world(**kw) -> WorldConfig:
    return WorldConfig(**kw)


def _gen(seed: int = 7) -> np.random.Generator:
    return RandomStreams(seed)["world"]


def test_value_noise_shape_and_range() -> None:
    field = value_noise(_gen(), 40, 30, period_cells=8)
    assert field.shape == (40, 30)
    assert field.min() >= 0.0
    assert field.max() <= 1.0
    # Deterministic for the same generator seed.
    assert np.array_equal(field, value_noise(_gen(), 40, 30, period_cells=8))


def test_terrain_is_deterministic() -> None:
    a = build_terrain(_world(), _gen(123))
    b = build_terrain(_world(), _gen(123))
    assert np.array_equal(a.biome, b.biome)
    assert np.array_equal(a.temperature, b.temperature)
    assert np.array_equal(a.obstacle_x, b.obstacle_x)


def test_different_seeds_differ() -> None:
    a = build_terrain(_world(), _gen(1))
    b = build_terrain(_world(), _gen(2))
    assert not np.array_equal(a.biome, b.biome) or not np.array_equal(a.temperature, b.temperature)


def test_grid_shape_matches_world() -> None:
    world = _world(width=800, height=600, terrain_cell_size=20)
    terrain = build_terrain(world, _gen())
    assert terrain.biome.shape == (terrain.ny, terrain.nx)
    assert terrain.nx == 40
    assert terrain.ny == 30


def test_uniform_layout_is_one_biome() -> None:
    world = _world(biome_layout="uniform", uniform_biome="desert", base_temperature=20.0)
    terrain = build_terrain(world, _gen())
    assert (terrain.biome == BIOME_KEYS.index("desert")).all()
    # Constant temperature = base + the desert offset.
    assert np.allclose(terrain.temperature, terrain.temperature.flat[0])


def test_sample_returns_per_point_fields() -> None:
    world = _world(biome_layout="uniform", uniform_biome="forest")
    terrain = build_terrain(world, _gen())
    x = np.array([10.0, 500.0, 990.0])
    y = np.array([10.0, 500.0, 990.0])
    biome, _temp, fert, hazard = terrain.sample(x, y)
    assert (biome == BIOME_KEYS.index("forest")).all()
    assert np.allclose(fert, FERTILITY[BIOME_KEYS.index("forest")])
    assert np.allclose(hazard, HAZARD[BIOME_KEYS.index("forest")])


def test_obstacles_block_their_interior() -> None:
    world = _world(obstacle_count=5, obstacle_radius_min=20, obstacle_radius_max=20)
    terrain = build_terrain(world, _gen())
    centre_hit = terrain.blocks(terrain.obstacle_x, terrain.obstacle_y)
    assert centre_hit.all()
    far = terrain.blocks(terrain.obstacle_x + 500, terrain.obstacle_y + 500, radius=1.0)
    assert far.shape == (5,)


def test_no_obstacles_block_nothing() -> None:
    terrain = build_terrain(_world(obstacle_count=0), _gen())
    assert not terrain.blocks(np.array([1.0, 2.0]), np.array([1.0, 2.0])).any()


@pytest.mark.parametrize("layout", ["procedural", "bands", "uniform"])
def test_temperature_is_finite_and_bounded(layout: str) -> None:
    terrain = build_terrain(_world(biome_layout=layout), _gen())
    assert np.isfinite(terrain.temperature).all()
    assert terrain.temperature.min() > -60
    assert terrain.temperature.max() < 80
