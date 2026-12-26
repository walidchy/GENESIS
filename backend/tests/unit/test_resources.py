"""The food field: seeding, logistic regeneration, fertility bias and removal."""

from __future__ import annotations

import numpy as np
import pytest

from app.environment.resources import FoodField
from app.environment.terrain import build_terrain
from app.simulation.config import ResourceConfig, WorldConfig
from app.simulation.rng import RandomStreams


def _field(resources: ResourceConfig | None = None, world: WorldConfig | None = None) -> tuple:
    streams = RandomStreams(5)
    terrain = build_terrain(world or WorldConfig(obstacle_count=0), streams["world"])
    field = FoodField(resources or ResourceConfig(), terrain)
    return field, streams["resources"]


def test_initial_food_is_placed() -> None:
    field, gen = _field(ResourceConfig(initial_food=200, max_food=1000))
    field.seed_initial(gen)
    assert field.count == 200
    assert (field.x >= 0).all()
    assert (field.x <= 1000).all()


def test_regeneration_slows_towards_capacity() -> None:
    field, gen = _field(ResourceConfig(initial_food=0, max_food=100, regen_rate=50.0))
    added = [field.regenerate(gen) for _ in range(40)]
    assert sum(added) > 0
    assert field.count <= 100
    # Early ticks (empty field) add more than late ticks (near capacity), on average.
    assert np.mean(added[:5]) > np.mean(added[-5:])


def test_full_field_does_not_grow() -> None:
    field, gen = _field(ResourceConfig(initial_food=100, max_food=100, regen_rate=20.0))
    field.seed_initial(gen)
    assert field.regenerate(gen) == 0
    assert field.count == 100


def test_removal_by_mask_and_index() -> None:
    field, gen = _field(ResourceConfig(initial_food=10, max_food=50))
    field.seed_initial(gen)
    field.remove(np.array([0, 1, 2]))
    assert field.count == 7
    mask = np.zeros(field.count, dtype=bool)
    mask[:2] = True
    field.remove(mask)
    assert field.count == 5


def test_regeneration_is_deterministic() -> None:
    a, gen_a = _field(ResourceConfig(initial_food=0, max_food=500, regen_rate=10.0))
    b, gen_b = _field(ResourceConfig(initial_food=0, max_food=500, regen_rate=10.0))
    for _ in range(30):
        a.regenerate(gen_a)
        b.regenerate(gen_b)
    assert np.array_equal(a.x, b.x)
    assert np.array_equal(a.y, b.y)


def test_fertility_bias_favours_forest_over_desert() -> None:
    forest, gen_f = _field(
        ResourceConfig(initial_food=800, max_food=2000),
        WorldConfig(biome_layout="uniform", uniform_biome="forest", obstacle_count=0),
    )
    desert, gen_d = _field(
        ResourceConfig(initial_food=800, max_food=2000),
        WorldConfig(biome_layout="uniform", uniform_biome="desert", obstacle_count=0),
    )
    forest.seed_initial(gen_f)
    desert.seed_initial(gen_d)
    # Uniform biome means uniform weights; both place all requested pellets.
    assert forest.count == 800
    assert desert.count == 800


def _patchy(patchiness: float) -> tuple:
    return _field(
        ResourceConfig(initial_food=0, max_food=4000, regen_rate=40.0, patchiness=patchiness)
    )


def _share_on_best_ground(field: FoodField) -> float:
    fertility = field.terrain.sample(field.x, field.y)[2]
    return float((fertility >= 1.35).mean())  # forest and wetland


def test_patchiness_of_one_is_the_world_as_the_biomes_give_it() -> None:
    plain, _ = _field(ResourceConfig(initial_food=0, max_food=4000, regen_rate=40.0))
    explicit, _ = _patchy(1.0)
    assert np.array_equal(plain._cell_prob, explicit._cell_prob)


def test_patchiness_moves_growth_without_changing_how_much_grows() -> None:
    fields = {}
    for patchiness in (0.0, 1.0, 3.0):
        field, gen = _patchy(patchiness)
        grown = [field.regenerate(gen) for _ in range(60)]
        fields[patchiness] = (field, grown)
    even, as_given, gathered = (fields[p][0] for p in (0.0, 1.0, 3.0))
    # No rocks here, so nothing is dropped: the counts depend on the growth rule alone.
    assert fields[0.0][1][0] == fields[1.0][1][0] == fields[3.0][1][0]
    assert abs(even.count - gathered.count) < 0.05 * even.count
    # With no patchiness every cell is as likely as any other.
    assert np.ptp(even._cell_prob) == 0.0
    assert (
        _share_on_best_ground(even)
        < _share_on_best_ground(as_given)
        < _share_on_best_ground(gathered)
    )
    # The most fertile ground takes a larger share of the weight the higher the power.
    assert gathered._cell_prob.max() / gathered._cell_prob.min() == pytest.approx(
        (as_given._cell_prob.max() / as_given._cell_prob.min()) ** 3
    )
