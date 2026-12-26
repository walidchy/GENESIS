"""Controllers: how senses become an action. Strategy pattern, one per population.

Every controller maps the ``(N, SENSOR_COUNT)`` sensor matrix to an ``(N, 3)`` action matrix:

* ``turn``     ∈ [−1, 1] — desired turn this tick (+ left / − right), scaled by the turn rate
* ``throttle`` ∈ [0, 1]  — desired speed as a fraction of the organism's maximum
* ``eat``      ∈ {0, 1}  — whether to attempt to eat (contact is resolved by the engine)

The strategies share this interface so experiments can compare them on equal footing:
a **random** baseline, a hand-written **rule** forager, a **neural** controller whose weights
live in each organism's genome and evolve, and the tabular controllers of
:mod:`app.learning.controller`, whose action values are learned in life, inherited, or both.
The engine never scripts behaviour beyond these rules — what looks like foraging emerges from
senses and, depending on the controller, from selection or from an organism's own experience.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.neural.network import Architecture, forward
from app.organisms.sensors import SENSOR_COUNT, sensor_names
from app.simulation.config import SimulationConfig

FloatArray = NDArray[np.float64]

ACTION_OUTPUTS = 3
TURN, THROTTLE, EAT = 0, 1, 2


class Controller:
    """Base strategy. ``decide`` returns the ``(N, 3)`` action matrix."""

    kind: str = "base"
    upkeep: float = 0.0  # energy per tick an organism pays for having this controller

    def decide(self, pop, sensors: FloatArray, gen: np.random.Generator) -> FloatArray:
        raise NotImplementedError

    def prepare(self, pop) -> None:
        """Create whatever per-organism state the controller keeps, on a new population."""

    def newborn(self, pop, first: int) -> None:
        """Initialise that state for the organisms from row ``first`` on, just added."""

    def observe(self, pop, energy_before: FloatArray, health_before: FloatArray, capacity) -> None:
        """See what the tick's action led to, before anyone reproduces or dies."""

    def founder_tables(self, gen: np.random.Generator, n: int) -> FloatArray | None:
        """Inherited controller values of ``n`` founders, if this controller inherits any."""
        return None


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
    """A hand-written forager: flee hunters, chase prey when hungry, else graze or wander.

    Fleeing overrides everything. A hunter chases while its energy is below
    :data:`SATIETY`; a sated one ignores prey, so hunting pressure follows hunger.

    In a world with memory the forager has two more rules, both for when no food is in sight:
    it heads for the strongest food place it remembers, and it turns away from a remembered
    danger that lies close ahead. At a remembered place it wanders as usual, which keeps it
    searching there until the memory fades. These rules are programmed, like the rest of this
    controller; whether they pay for the upkeep of memory is for an experiment to say.
    """

    SATIETY = 0.8  # energy fraction above which a hunter stops chasing
    WARY = 0.5  # proximity from which a remembered danger ahead is steered away from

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

        if sensors.shape[1] > SENSOR_COUNT:  # this world's organisms remember places
            m_sin, m_cos, m_strength = (sensors[:, SENSOR_COUNT + i] for i in range(3))
            # A bearing is given only for a place the organism is not already at.
            recall = ~has_food & (m_strength > 0.0) & (np.hypot(m_sin, m_cos) > 0.5)
            action[recall, TURN] = np.clip(2.0 * m_sin[recall], -1.0, 1.0)
            behind = recall & (m_cos < 0.0)
            action[behind, TURN] = np.where(m_sin[behind] >= 0.0, 1.0, -1.0)
            d_sin, d_cos, d_near = (sensors[:, SENSOR_COUNT + i] for i in range(3, 6))
            wary = ~has_food & (d_near > self.WARY) & (d_cos > 0.0)
            action[wary, TURN] = np.where(d_sin[wary] >= 0.0, -1.0, 1.0)

        prey = sensors[:, 10]
        chase = (prey > 0.0) & (sensors[:, 5] < 2.0 * self.SATIETY - 1.0)
        action[chase, TURN] = np.clip(3.0 * sensors[chase, 8], -1.0, 1.0)
        # A target directly behind has sin ≈ 0: commit to a full turn instead of running away.
        behind = chase & (sensors[:, 9] < 0.0)
        action[behind, TURN] = np.where(sensors[behind, 8] >= 0.0, 1.0, -1.0)
        action[chase, THROTTLE] = 1.0
        action[chase, EAT] = (prey[chase] > 0.8).astype(np.float64)

        flee = sensors[:, 13] > 0.0
        # Turn away from the threat: hard when it is ahead, gently once it is behind.
        side = np.where(sensors[flee, 11] >= 0.0, -1.0, 1.0)
        action[flee, TURN] = side * np.where(sensors[flee, 12] > -0.7, 1.0, 0.1)
        action[flee, THROTTLE] = 1.0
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
    """One input per sense of this world: the memory senses are inputs like any other."""
    inputs = len(sensor_names(config.organisms.memory.slots > 0))
    return Architecture(inputs, config.organisms.neural.hidden, ACTION_OUTPUTS)


def make_controller(config: SimulationConfig) -> Controller:
    kind = config.organisms.controller
    if kind == "random":
        return RandomController()
    if kind == "rule":
        return RuleController()
    if kind == "neural":
        return NeuralController(neural_architecture(config))
    from app.learning.controller import TabularController  # imports this module's base class

    return TabularController(config)
