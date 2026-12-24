"""Controllers: the action interface, the rule forager's steering, and dispatch."""

from __future__ import annotations

import numpy as np

from app.genetics.genome import found
from app.neural.network import init_weights
from app.organisms.controllers import (
    ACTION_OUTPUTS,
    EAT,
    THROTTLE,
    TURN,
    NeuralController,
    RandomController,
    RuleController,
    make_controller,
    neural_architecture,
)
from app.organisms.population import Population
from app.organisms.sensors import SENSOR_COUNT
from app.simulation.config import FounderTraits, SimulationConfig
from app.simulation.rng import RandomStreams


def _pop(n: int) -> Population:
    genes = found(RandomStreams(1)["founders"], n, FounderTraits(), 0.05)
    zeros = np.zeros(n)
    return Population.initial(genes, zeros + 500, zeros + 500, zeros, zeros + 50)


def test_random_actions_are_bounded_and_deterministic() -> None:
    pop = _pop(100)
    sensors = np.zeros((100, SENSOR_COUNT))
    a = RandomController().decide(pop, sensors, RandomStreams(2)["controllers"])
    b = RandomController().decide(pop, sensors, RandomStreams(2)["controllers"])
    assert a.shape == (100, ACTION_OUTPUTS)
    assert np.array_equal(a, b)
    assert a[:, TURN].min() >= -1.0
    assert a[:, THROTTLE].max() <= 1.0
    assert set(np.unique(a[:, EAT])).issubset({0.0, 1.0})


def test_rule_forager_turns_toward_food() -> None:
    pop = _pop(2)
    sensors = np.zeros((2, SENSOR_COUNT))
    sensors[0, 0] = 0.8  # food to the left  → turn left (positive)
    sensors[0, 2] = 0.3  # some proximity
    sensors[1, 0] = -0.8  # food to the right → turn right (negative)
    sensors[1, 2] = 0.3
    action = RuleController().decide(pop, sensors, RandomStreams(1)["controllers"])
    assert action[0, TURN] > 0
    assert action[1, TURN] < 0


def test_rule_forager_eats_only_when_close() -> None:
    pop = _pop(2)
    sensors = np.zeros((2, SENSOR_COUNT))
    sensors[0, 2] = 0.9  # right on top of the pellet
    sensors[1, 2] = 0.2  # far
    action = RuleController().decide(pop, sensors, RandomStreams(1)["controllers"])
    assert action[0, EAT] == 1.0
    assert action[1, EAT] == 0.0


def test_neural_controller_runs_each_brain() -> None:
    config = SimulationConfig(organisms={"controller": "neural"})
    arch = neural_architecture(config)
    pop = _pop(16)
    pop.weights = init_weights(RandomStreams(3)["controllers"], 16, arch, 0.8)
    sensors = RandomStreams(3)["controllers"].normal(size=(16, SENSOR_COUNT))
    action = NeuralController(arch).decide(pop, sensors, RandomStreams(3)["controllers"])
    assert action.shape == (16, ACTION_OUTPUTS)
    assert action[:, THROTTLE].min() >= 0.0
    assert action[:, THROTTLE].max() <= 1.0


def test_dispatch_selects_the_configured_controller() -> None:
    def controller(kind: str):
        return make_controller(SimulationConfig(organisms={"controller": kind}))

    assert isinstance(controller("random"), RandomController)
    assert isinstance(controller("rule"), RuleController)
    assert isinstance(controller("neural"), NeuralController)
