"""Controllers: how senses become an action. Strategy pattern, one per population.

Every controller maps the ``(N, SENSOR_COUNT)`` sensor matrix to an ``(N, 3)`` action matrix:

* ``turn``     ∈ [−1, 1] — desired turn this tick (+ left / − right), scaled by the turn rate
* ``throttle`` ∈ [0, 1]  — desired speed as a fraction of the organism's maximum
* ``eat``      ∈ {0, 1}  — whether to attempt to eat (contact is resolved by the engine)

Three strategies share this interface so experiments can compare them on equal footing:
a **random** baseline, a hand-written **rule** forager, and a **neural** controller whose
weights live in each organism's genome and evolve. The engine never scripts behaviour beyond
these rules — what looks like foraging emerges from senses and (for the neural kind) selection.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.neural.network import Architecture, forward
from app.organisms.sensors import SENSOR_COUNT
from app.simulation.config import SimulationConfig

FloatArray = NDArray[np.float64]

ACTION_OUTPUTS = 3
TURN, THROTTLE, EAT = 0, 1, 2


class Controller:
    """Base strategy. ``decide`` returns the ``(N, 3)`` action matrix."""

    kind: str = "base"

    def decide(self, pop, sensors: FloatArray, gen: np.random.Generator) -> FloatArray:
        raise NotImplementedError


class RandomController(Controller):
    """Uniform random actions — the null model behaviour evolves against."""

    kind = "random"

    def decide(self, pop, sensors: FloatArray, gen: np.random.Generator) -> FloatArray:
        n = len(pop)
        action = np.empty((n, ACTION_OUTPUTS))
        action[:, TURN] = gen.uniform(-1.0, 1.0, n)
        action[:, THROTTLE] = gen.uniform(0.0, 1.0, n)
        action[:, EAT] = (gen.random(n) < 0.5).astype(np.float64)
        return action


class RuleController(Controller):
    """A hand-written forager: steer toward the nearest food, slow on arrival, else wander."""

    kind = "rule"

    def decide(self, pop, sensors: FloatArray, gen: np.random.Generator) -> FloatArray:
        n = len(pop)
        food_sin = sensors[:, 0]
        proximity = sensors[:, 2]
        has_food = proximity > 0.0
        action = np.zeros((n, ACTION_OUTPUTS))
        # Turn toward food (sin>0 → food to the left → turn left), else a small random wander.
        wander = gen.uniform(-0.3, 0.3, n)
        action[:, TURN] = np.where(has_food, np.clip(2.0 * food_sin, -1.0, 1.0), wander)
        # Push forward when exploring; ease off as the pellet gets close.
        action[:, THROTTLE] = np.where(has_food, np.clip(1.0 - 0.6 * proximity, 0.3, 1.0), 0.85)
        action[:, EAT] = (proximity > 0.55).astype(np.float64)
        return action


class NeuralController(Controller):
    """Each organism's own MLP (weights in its genome) maps senses to the three actions."""

    kind = "neural"

    def __init__(self, arch: Architecture) -> None:
        self.arch = arch

    def decide(self, pop, sensors: FloatArray, gen: np.random.Generator) -> FloatArray:
        out = forward(pop.weights, sensors, self.arch)
        action = np.empty_like(out)
        action[:, TURN] = out[:, TURN]
        action[:, THROTTLE] = (out[:, THROTTLE] + 1.0) * 0.5
        action[:, EAT] = (out[:, EAT] > 0.0).astype(np.float64)
        return action


def neural_architecture(config: SimulationConfig) -> Architecture:
    return Architecture(SENSOR_COUNT, config.organisms.neural.hidden, ACTION_OUTPUTS)


def make_controller(config: SimulationConfig) -> Controller:
    kind = config.organisms.controller
    if kind == "random":
        return RandomController()
    if kind == "rule":
        return RuleController()
    return NeuralController(neural_architecture(config))
