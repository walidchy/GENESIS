"""Sensing: bearings relative to heading, proximity, and interoceptive senses."""

from __future__ import annotations

import numpy as np

from app.genetics.genome import found, gene_index
from app.organisms.population import Population
from app.organisms.sensors import SENSOR_COUNT, sense
from app.simulation.config import FounderTraits
from app.simulation.geometry import Geometry
from app.simulation.rng import RandomStreams
from app.simulation.spatial import SpatialHashGrid


def _one_organism(heading: float = 0.0, sensor_range: float = 60.0) -> Population:
    genes = found(RandomStreams(1)["founders"], 1, FounderTraits(), 0.0)
    # Pin the sensor_range gene so proximity maths is exact.
    from app.genetics.genome import express_matrix, normalize

    template = normalize(FounderTraits(sensor_range=sensor_range))
    genes[0] = template
    pop = Population.initial(
        genes, np.array([500.0]), np.array([500.0]), np.array([heading]), np.array([60.0])
    )
    assert np.isclose(express_matrix(genes)[0, gene_index("sensor_range")], sensor_range)
    return pop


def _grids(pop: Population, food_x, food_y, geometry) -> tuple[SpatialHashGrid, SpatialHashGrid]:
    food_grid = SpatialHashGrid(geometry, 70.0)
    food_grid.build(np.asarray(food_x, float), np.asarray(food_y, float))
    org_grid = SpatialHashGrid(geometry, 70.0)
    org_grid.build(pop.x, pop.y)
    return food_grid, org_grid


def _sense(pop: Population, food_x, food_y) -> np.ndarray:
    geometry = Geometry(1000, 1000, wrap=False)
    food_grid, org_grid = _grids(pop, food_x, food_y, geometry)
    temperature = np.array([18.0])
    capacity = pop.capacity(100.0)
    return sense(pop, food_grid, org_grid, geometry, temperature, capacity)


def test_food_straight_ahead_reads_cos_one() -> None:
    pop = _one_organism(heading=0.0)  # facing +x
    out = _sense(pop, [530.0], [500.0])  # 30u ahead, range 60
    assert np.isclose(out[0, 0], 0.0, atol=1e-6)  # sin
    assert np.isclose(out[0, 1], 1.0, atol=1e-6)  # cos
    assert np.isclose(out[0, 2], 0.5, atol=1e-6)  # proximity 1 - 30/60


def test_heading_rotates_the_bearing() -> None:
    pop = _one_organism(heading=np.pi / 2)  # facing +y; food at +x is to the right
    out = _sense(pop, [540.0], [500.0])
    assert np.isclose(out[0, 0], -1.0, atol=1e-6)  # sin = -1 (to the right)
    assert np.isclose(out[0, 1], 0.0, atol=1e-6)


def test_food_out_of_range_reads_zero() -> None:
    pop = _one_organism(sensor_range=40.0)
    out = _sense(pop, [600.0], [500.0])  # 100u away, range 40
    assert out[0, 0] == 0.0
    assert out[0, 2] == 0.0


def test_shape_and_interoception() -> None:
    pop = _one_organism()
    out = _sense(pop, [], [])
    assert out.shape == (1, SENSOR_COUNT)
    # energy 60 of capacity 100 → centred to 2*0.6-1 = 0.2
    assert np.isclose(out[0, 5], 0.2, atol=1e-6)
    assert np.isclose(out[0, 6], 1.0)  # full health → 2*1-1
    assert np.isclose(out[0, 7], 0.0)  # at thermal optimum


def test_empty_population_returns_empty_matrix() -> None:
    pop = Population()
    out = _sense(pop, [10.0], [10.0])
    assert out.shape == (0, SENSOR_COUNT)
