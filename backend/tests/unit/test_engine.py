"""The engine: determinism, emergent dynamics, death, extinction and invariants."""

from __future__ import annotations

from itertools import pairwise

import pytest

from app.simulation.config import SimulationConfig
from app.simulation.engine import Engine


def _config(**overrides) -> SimulationConfig:
    base = {
        "seed": 42,
        "world": {"width": 600, "height": 600, "obstacle_count": 5},
        "resources": {"initial_food": 300, "max_food": 800, "regen_rate": 6.0},
        "organisms": {"initial_population": 100, "max_population": 1000, "controller": "rule"},
    }
    base.update(overrides)
    return SimulationConfig.model_validate(base)


def test_same_seed_gives_identical_state() -> None:
    a = Engine(_config())
    b = Engine(_config())
    a.run(250)
    b.run(250)
    assert a.state_hash() == b.state_hash()
    assert a.latest["population"] == b.latest["population"]


def test_different_seeds_diverge() -> None:
    a = Engine(_config(seed=1))
    b = Engine(_config(seed=2))
    a.run(150)
    b.run(150)
    assert a.state_hash() != b.state_hash()


def test_population_grows_and_generations_advance() -> None:
    engine = Engine(_config())
    engine.run(400)
    assert engine.latest["population"] > 100  # reproduction outran death
    assert engine.born_total > 0
    assert engine.latest["max_generation"] >= 1


def test_scarce_food_starves_the_population() -> None:
    engine = Engine(
        _config(
            resources={"initial_food": 0, "max_food": 10, "regen_rate": 0.0},
            organisms={
                "initial_population": 60,
                "max_population": 1000,
                "controller": "rule",
                "initial_energy": 0.1,
                "metabolism": {"basal_rate": 1.5},
            },
        )
    )
    engine.run(80)
    assert len(engine.population) == 0  # extinction
    assert engine.deaths_by_cause["starvation"] > 0


def test_old_age_is_recorded() -> None:
    engine = Engine(
        _config(
            resources={"initial_food": 600, "max_food": 1500, "regen_rate": 12.0},
            organisms={
                "initial_population": 40,
                "max_population": 1000,
                "controller": "rule",
                "founders": {"lifespan": 500},
            },
        )
    )
    engine.run(520)
    assert engine.deaths_by_cause["old_age"] > 0


def test_population_cap_is_never_exceeded() -> None:
    engine = Engine(
        _config(
            resources={"initial_food": 500, "max_food": 2000, "regen_rate": 20.0},
            organisms={"initial_population": 90, "max_population": 150, "controller": "rule"},
        )
    )
    for _ in range(300):
        engine.step()
        assert len(engine.population) <= 150
    assert engine.blocked_total > 0


def test_max_ticks_stops_the_run() -> None:
    engine = Engine(_config(max_ticks=50))
    engine.run(500)
    assert engine.tick == 50


def test_organisms_stay_in_bounds_and_out_of_rocks() -> None:
    engine = Engine(_config())
    engine.run(200)
    pop = engine.population
    assert (pop.x >= 0).all()
    assert (pop.x <= 600).all()
    assert (pop.y >= 0).all()
    assert not engine.terrain.blocks(pop.x, pop.y, pop.radius).any()


def test_neural_controller_runs_and_inherits_weights() -> None:
    engine = Engine(
        _config(
            organisms={"initial_population": 80, "max_population": 1000, "controller": "neural"}
        )
    )
    width = engine.population.weights.shape[1]
    engine.run(150)
    assert engine.population.weights.shape[1] == width  # same architecture after births
    assert len(engine.population) > 0


def test_metrics_history_is_sampled_and_counters_are_monotonic() -> None:
    engine = Engine(_config(metrics={"sample_interval": 25}))
    births = [engine.born_total]
    for _ in range(200):
        engine.step()
        births.append(engine.born_total)
    assert len(engine.history) == 1 + 200 // 25  # tick 0 plus one per interval
    assert all(b <= c for b, c in pairwise(births))  # never decreases


@pytest.mark.parametrize("boundary", ["closed", "wrap"])
def test_both_boundaries_run(boundary: str) -> None:
    engine = Engine(
        _config(world={"width": 500, "height": 500, "boundary": boundary, "obstacle_count": 3})
    )
    engine.run(120)
    assert engine.tick == 120


def test_a_lethal_environment_kills_by_damage() -> None:
    engine = Engine(
        _config(
            world={"width": 400, "height": 400, "biome_layout": "uniform", "obstacle_count": 0}
            | {"uniform_biome": "volcanic"},
            organisms={"initial_population": 30, "metabolism": {"hazard_scale": 10}},
        )
    )
    engine.run(5)
    assert len(engine.population) == 0
    assert engine.deaths_by_cause["damage"] == 30


def test_founders_never_start_on_ground_that_cannot_be_survived():
    """Lava wounds faster than a body heals, so placing a founder there only wastes it."""
    from app.environment.terrain import HAZARD
    from app.simulation.presets import get_preset

    engine = Engine(get_preset("living-planet").config)
    cfg = engine.config.organisms.metabolism
    pop = engine.population
    hazard = engine.terrain.sample(pop.x, pop.y)[3]
    lava = HAZARD[engine.terrain.biome] * cfg.hazard_scale > cfg.health_regen
    assert lava.any(), "the world has no lava to avoid"
    assert (hazard * cfg.hazard_scale <= cfg.health_regen).all()
    assert not engine.terrain.blocks(pop.x, pop.y, 3.0).any()
