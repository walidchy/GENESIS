"""Organisms that act from a table of action values: inborn, learned in life, or both.

Three controllers share one representation, so what differs between them is only *where the
values come from*:

``qlearning``
    Every organism is born with an empty table and fills it by Q-learning from its own
    experience. Nothing it learns is passed on: its offspring start empty again.
``instinct``
    Every organism is born with a table inherited from its parent, with mutation, and never
    changes it. Tables that feed their owners are copied more often: evolution only.
``hybrid``
    Born with an inherited table, then adjusted by Q-learning during life. Offspring inherit
    the *inborn* table of the parent, never what the parent learned (no Lamarckian
    inheritance), so the two sources stay separable.

**Where each lives.** Inborn values are the organism's ``weights`` (part of the genome, copied
and mutated at reproduction). Learned values are ``acquired["q"]`` (created at birth, lost at
death). The reward of a tick is the change in energy and health it brought, measured before
reproduction so that giving energy to a child is never felt as a loss.

Learning is not free: a learner pays ``learning.upkeep`` energy every tick.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.learning.qlearning import epsilon_greedy, q_update
from app.learning.states import ACTION_COUNT, MOTOR, STATE_COUNT, encode
from app.organisms.controllers import Controller
from app.organisms.population import Population
from app.simulation.config import SimulationConfig

FloatArray = NDArray[np.float64]

TABLE_SIZE = STATE_COUNT * ACTION_COUNT
KINDS = {"qlearning": (True, False), "instinct": (False, True), "hybrid": (True, True)}


class TabularController(Controller):
    """Action values per state; see the module docstring for the three kinds."""

    def __init__(self, config: SimulationConfig) -> None:
        self.kind = config.organisms.controller
        self.learns, self.inherits = KINDS[self.kind]
        self.cfg = config.organisms.learning
        self.food_radius = config.resources.food_radius
        self.upkeep = self.cfg.upkeep if self.learns else 0.0
        # The latest decision of every organism, kept for the inspector (not part of the state).
        self.last_state = np.empty(0, dtype=np.int64)
        self.last_choice = np.empty(0, dtype=np.int64)
        self.last_explored = np.empty(0, dtype=bool)

    # -- life cycle ---------------------------------------------------------
    def prepare(self, pop: Population) -> None:
        n = len(pop)
        if self.learns:
            pop.acquired["q"] = np.zeros((n, STATE_COUNT, ACTION_COUNT))
            pop.acquired["q_state"] = np.full(n, -1, dtype=np.int64)
            pop.acquired["q_action"] = np.zeros(n, dtype=np.int64)
            pop.acquired["q_reward"] = np.zeros(n)
        self.newborn(pop, 0)

    def newborn(self, pop: Population, first: int) -> None:
        if not self.learns:
            return
        rows = slice(first, None)
        if self.inherits:
            pop.acquired["q"][rows] = pop.weights[rows].reshape(-1, STATE_COUNT, ACTION_COUNT)
        else:
            pop.acquired["q"][rows] = 0.0
        pop.acquired["q_state"][rows] = -1  # nothing experienced yet
        pop.acquired["q_action"][rows] = 0
        pop.acquired["q_reward"][rows] = 0.0

    # -- the tick -----------------------------------------------------------
    def table(self, pop: Population) -> FloatArray:
        """The values each organism acts on now, shape ``(N, S, A)``."""
        if self.learns:
            return pop.acquired["q"]
        return pop.weights.reshape(-1, STATE_COUNT, ACTION_COUNT)

    def epsilon(self, age: FloatArray) -> FloatArray:
        """Chance of a random action: high at birth, falling with age to a floor."""
        cfg = self.cfg
        return np.maximum(cfg.epsilon_min, cfg.epsilon * cfg.epsilon_decay**age)

    def decide(self, pop: Population, sensors: FloatArray, gen: np.random.Generator) -> FloatArray:
        n = len(pop)
        reach = 1.0 - (pop.radius + self.food_radius) / np.maximum(
            pop.phenotype["sensor_range"], 1e-9
        )
        state = encode(sensors, reach)
        q = self.table(pop)
        if self.learns:
            previous = pop.acquired["q_state"]
            rows = np.flatnonzero(previous >= 0)
            q_update(
                q,
                previous[rows],
                pop.acquired["q_action"][rows],
                pop.acquired["q_reward"][rows],
                state[rows],
                self.cfg.learning_rate,
                self.cfg.discount,
                rows=rows,
            )
        epsilon = self.epsilon(pop.age) if self.learns else 0.0
        choice, explored = epsilon_greedy(q[np.arange(n), state], epsilon, gen)
        if self.learns:
            pop.acquired["q_state"] = state
            pop.acquired["q_action"] = choice
        self.last_state, self.last_choice, self.last_explored = state, choice, explored
        return MOTOR[choice]

    def observe(
        self,
        pop: Population,
        energy_before: FloatArray,
        health_before: FloatArray,
        capacity: FloatArray,
    ) -> None:
        if not self.learns:
            return
        cfg = self.cfg
        pop.acquired["q_reward"] = cfg.reward_energy * (pop.energy - energy_before) / np.maximum(
            capacity, 1e-9
        ) + cfg.reward_health * (pop.health - health_before)

    def founder_tables(self, gen: np.random.Generator, n: int) -> FloatArray | None:
        """Inborn tables of founders: small random values, so selection has variety to act on."""
        if not self.inherits:
            return None
        return gen.normal(0.0, self.cfg.innate_scale, (n, TABLE_SIZE))
