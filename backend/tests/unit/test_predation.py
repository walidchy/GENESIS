"""Predation: the diet trade-off, strikes, kill accounting and the senses that go with it."""

from __future__ import annotations

import numpy as np
import pytest
from pydantic import ValidationError

from app.evolution.predation import (
    MAX_SUCCESS,
    MIN_SUCCESS,
    hunt,
    hunter_mask,
    meat_yield,
    plant_yield,
    strike_probability,
)
from app.genetics.genome import normalize
from app.organisms.controllers import EAT, THROTTLE, TURN, RuleController
from app.organisms.population import Population
from app.organisms.sensors import SENSOR_COUNT, SENSOR_NAMES, sense
from app.simulation.config import FounderTraits, PredationConfig, SimulationConfig
from app.simulation.engine import Engine
from app.simulation.geometry import Geometry
from app.simulation.rng import RandomStreams
from app.simulation.spatial import NeighbourIndex

GEOMETRY = Geometry(1000, 1000, wrap=False)
CERTAIN = PredationConfig(enabled=True, strike_success=1.0)


def _pop(diets: list[float], xs: list[float], size: float = 1.0) -> Population:
    genes = np.array([normalize(FounderTraits(carnivory=c, size=size)) for c in diets])
    n = len(diets)
    x = np.array(xs, dtype=float)
    return Population.initial(genes, x, np.full(n, 500.0), np.zeros(n), np.full(n, 50.0))


def _hunt(pop: Population, cfg: PredationConfig, seed: int = 1) -> np.ndarray:
    everyone = np.ones(len(pop), dtype=bool)
    gen = RandomStreams(seed)["predation"]
    return hunt(pop, hunter_mask(pop, cfg), everyone, pop.capacity(100.0), cfg, GEOMETRY, gen)


def test_diet_is_a_trade_off_with_a_valley_in_between() -> None:
    diet = np.linspace(0, 1, 11)
    plants, meat = plant_yield(diet, CERTAIN), meat_yield(diet, CERTAIN)
    assert (np.diff(plants) < 0).all()
    assert (np.diff(meat) > 0).all()
    assert plants[0] == 1.0
    assert meat[0] == 0.0


def test_diet_is_neutral_and_nobody_hunts_while_disabled() -> None:
    off = PredationConfig()
    pop = _pop([1.0, 0.0], [500, 505])
    assert not hunter_mask(pop, off).any()
    assert (plant_yield(np.array([0.0, 1.0]), off) == 1.0).all()


def test_strike_odds_follow_size_and_stay_clipped() -> None:
    sizes = strike_probability(np.array([0.5, 1.0, 2.0]), np.ones(3), PredationConfig())
    assert (np.diff(sizes) > 0).all()
    extreme = strike_probability(np.array([0.01, 100.0]), np.ones(2), PredationConfig())
    assert extreme.tolist() == [MIN_SUCCESS, MAX_SUCCESS]


def test_a_kill_feeds_the_hunter_and_starts_digestion() -> None:
    pop = _pop([1.0, 0.0], [500, 505])
    for seed in range(20):  # 95 % success: find a landing strike without fixing the draw
        pop.energy[:] = 20.0
        pop.handling[:] = 0.0
        killed = _hunt(pop, CERTAIN, seed)
        if killed.size:
            break
    assert killed.tolist() == [1]
    carcass = 20.0 + CERTAIN.body_energy
    assert np.isclose(pop.energy[0], 20.0 - CERTAIN.strike_cost + carcass * CERTAIN.meat_efficiency)
    assert pop.handling[0] == CERTAIN.handling_time


def test_hunters_spare_each_other_and_need_contact() -> None:
    assert _hunt(_pop([1.0, 1.0], [500, 503]), CERTAIN).size == 0
    assert _hunt(_pop([1.0, 0.0], [500, 540]), CERTAIN).size == 0


def test_two_hunters_never_kill_the_same_prey_twice() -> None:
    for seed in range(10):
        pop = _pop([1.0, 1.0, 0.0], [497, 504, 500])
        assert _hunt(pop, CERTAIN, seed).size <= 1


def test_prey_and_threat_senses_are_reciprocal() -> None:
    pop = _pop([1.0, 0.0], [500, 530])
    hunters = np.array([True, False])
    food = NeighbourIndex(GEOMETRY, np.empty(0), np.empty(0))
    others = NeighbourIndex(GEOMETRY, pop.x, pop.y)
    out = sense(pop, food, others, np.full(2, 18.0), pop.capacity(100.0), hunters)
    prey, threat = SENSOR_NAMES.index("prey_sin"), SENSOR_NAMES.index("threat_sin")
    np.testing.assert_allclose(out[0, prey : prey + 3], [0, 1, 0.5], atol=1e-9)
    np.testing.assert_allclose(out[1, threat : threat + 3], [0, -1, 0.5], atol=1e-9)
    assert not out[0, threat : threat + 3].any()  # hunters fear nobody
    assert not out[1, prey : prey + 3].any()  # grazers chase nobody


def test_rule_controller_chases_when_hungry_and_flees_first() -> None:
    pop = _pop([1.0, 1.0, 0.0], [100, 200, 300])
    sensors = np.zeros((3, SENSOR_COUNT))
    sensors[:2, 8], sensors[:2, 9], sensors[:2, 10] = 0.5, 0.8, 0.9  # prey ahead-left, close
    sensors[0, 5], sensors[1, 5] = -0.5, 0.9  # hungry, sated
    sensors[2, 11], sensors[2, 12], sensors[2, 13] = 0.6, 0.7, 0.4  # threat ahead-left
    action = RuleController().decide(pop, sensors, RandomStreams(1)["controllers"])
    assert action[0, TURN] > 0
    assert action[0, EAT] == 1.0
    assert action[1, EAT] == 0.0
    assert action[2, TURN] < 0
    assert action[2, THROTTLE] == 1.0


def _world(**predation) -> SimulationConfig:
    return SimulationConfig.model_validate(
        {
            "seed": 5,
            "world": {"width": 500, "height": 500, "obstacle_count": 3},
            "resources": {"initial_food": 300, "max_food": 600, "regen_rate": 5.0},
            "organisms": {"initial_population": 90, "max_population": 600},
            "predation": {"enabled": True, "initial_hunters": 12, **predation},
        }
    )


def test_engine_counts_every_death_once_and_stays_deterministic() -> None:
    a, b = Engine(_world()), Engine(_world())
    a.run(200)
    b.run(200)
    assert a.state_hash() == b.state_hash()
    assert a.deaths_by_cause["predation"] > 0
    assert sum(a.deaths_by_cause.values()) == a.dead_total
    assert len(a.population) == 102 + a.born_total - a.dead_total


def test_hunters_need_predation_enabled() -> None:
    with pytest.raises(ValidationError, match=r"predation\.enabled"):
        SimulationConfig.model_validate({"predation": {"initial_hunters": 5}})
