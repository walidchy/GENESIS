"""A small grid world: the simple discrete environment Q-learning is checked on.

A learner walks on a grid with walls. Every step costs a little, reaching the goal pays a
reward and ends the episode. The world is small enough for dynamic programming to compute the
exact optimal values, so the learned table can be compared with the truth instead of with an
impression of "it seems to work".

This module is not used by the ecosystem. It exists to validate :mod:`app.learning.qlearning`
and as the worked example of the learning guide.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from app.learning.qlearning import epsilon_greedy, q_update

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

MOVES = ((-1, 0), (0, 1), (1, 0), (0, -1))  # up, right, down, left
MOVE_NAMES = ("up", "right", "down", "left")


@dataclass(frozen=True)
class GridWorld:
    """``layout`` rows use ``.`` free, ``#`` wall, ``S`` start, ``G`` goal."""

    layout: tuple[str, ...]
    step_reward: float = -0.04
    goal_reward: float = 1.0

    def __post_init__(self) -> None:
        widths = {len(row) for row in self.layout}
        cells = "".join(self.layout)
        if len(widths) != 1 or cells.count("S") != 1 or cells.count("G") != 1:
            raise ValueError("the layout needs equal rows, one start S and one goal G")
        if set(cells) - set(".#SG"):
            raise ValueError("the layout may only contain '.', '#', 'S' and 'G'")

    @property
    def shape(self) -> tuple[int, int]:
        return len(self.layout), len(self.layout[0])

    @property
    def states(self) -> int:
        rows, columns = self.shape
        return rows * columns

    def _find(self, mark: str) -> int:
        for r, row in enumerate(self.layout):
            if mark in row:
                return r * self.shape[1] + row.index(mark)
        raise ValueError(mark)

    @property
    def start(self) -> int:
        return self._find("S")

    @property
    def goal(self) -> int:
        return self._find("G")

    def free(self, state: int) -> bool:
        r, c = divmod(state, self.shape[1])
        return self.layout[r][c] != "#"

    def step(self, state: int, action: int) -> tuple[int, float, bool]:
        """One move: ``(next_state, reward, done)``. Walking into a wall or the edge stays put."""
        rows, columns = self.shape
        r, c = divmod(state, columns)
        dr, dc = MOVES[action]
        nr, nc = r + dr, c + dc
        if not (0 <= nr < rows and 0 <= nc < columns) or self.layout[nr][nc] == "#":
            nr, nc = r, c
        target = nr * columns + nc
        if target == self.goal:
            return target, self.goal_reward, True
        return target, self.step_reward, False


def transitions(world: GridWorld) -> tuple[IntArray, FloatArray, NDArray[np.bool_]]:
    """The whole world as lookup tables ``[state, action]``: next state, reward, done.

    Built from :meth:`GridWorld.step`, which stays the only place the rules are written.
    """
    target = np.zeros((world.states, len(MOVES)), dtype=np.int64)
    reward = np.zeros((world.states, len(MOVES)))
    done = np.zeros((world.states, len(MOVES)), dtype=bool)
    for state in range(world.states):
        if world.free(state):
            for action in range(len(MOVES)):
                target[state, action], reward[state, action], done[state, action] = world.step(
                    state, action
                )
    return target, reward, done


def value_iteration(world: GridWorld, gamma: float, tolerance: float = 1e-12) -> FloatArray:
    """The exact optimal action values ``Q*`` (S, 4) by dynamic programming (Bellman, 1957).

    Repeats ``Q(s, a) ← r + γ · max_a' Q(s', a')`` until no entry moves by more than
    ``tolerance``. Complexity: O(S · A) per sweep, about ``log(tolerance) / log(γ)`` sweeps.
    """
    target, reward, done = transitions(world)
    usable = np.array([world.free(s) and s != world.goal for s in range(world.states)])
    q = np.zeros((world.states, len(MOVES)))
    while True:
        future = np.where(done, 0.0, gamma * q.max(axis=1)[target])
        updated = np.where(usable[:, None], reward + future, 0.0)
        if np.abs(updated - q).max() <= tolerance:
            return updated
        q = updated


def train(
    world: GridWorld,
    learners: int,
    steps: int,
    alpha: float,
    gamma: float,
    epsilon: float,
    gen: np.random.Generator,
) -> tuple[FloatArray, IntArray]:
    """Let ``learners`` independent learners walk the world at once, by trial and error.

    Each has its own table and its own position; one that reaches the goal starts again.
    Returns the tables ``(learners, S, 4)`` and, for every step, how many learners reached the
    goal at that step. Complexity: O(steps · learners).
    """
    target, reward, done = transitions(world)
    q = np.zeros((learners, world.states, len(MOVES)))
    rows = np.arange(learners)
    state = np.full(learners, world.start, dtype=np.int64)
    goals = np.zeros(steps, dtype=np.int64)
    for step in range(steps):
        action, _ = epsilon_greedy(q[rows, state], epsilon, gen)
        arrived = done[state, action]
        q_update(
            q, state, action, reward[state, action], target[state, action], alpha, gamma, arrived
        )
        goals[step] = int(arrived.sum())
        state = np.where(arrived, world.start, target[state, action])
    return q, goals


def greedy_path(world: GridWorld, q: FloatArray, max_steps: int = 200) -> list[int]:
    """States visited from the start when always taking the best-valued move."""
    state, path = world.start, [world.start]
    for _ in range(max_steps):
        state, _, done = world.step(state, int(q[state].argmax()))
        path.append(state)
        if done:
            break
    return path
