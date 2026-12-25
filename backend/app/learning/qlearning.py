"""Tabular Q-learning (Watkins, 1989), written for many independent learners at once.

A learner keeps a table ``Q[s, a]``: its running estimate of the reward it will collect if it
takes action ``a`` in state ``s`` and acts greedily afterwards. After every step it has seen
one transition ``(s, a, r, s')`` and moves the estimate towards what that transition suggests::

    Q[s, a] ← Q[s, a] + α · (r + γ · max_a' Q[s', a'] − Q[s, a])

``α`` (learning rate) is how far one experience moves the estimate, ``γ`` (discount) how much
a reward one step later is worth. The update is *off-policy*: it bootstraps from the best
next action, whatever the learner actually does next, so exploring does not bias what is
learned. With every state-action pair visited without end and a suitably decreasing ``α``,
the table converges to the optimal values (Watkins and Dayan, 1992).

Arrays carry one learner per row so a whole population learns in a few vectorised operations:
``q`` has shape ``(N, S, A)``. Nothing is shared between learners.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]


def greedy(values: FloatArray, gen: np.random.Generator) -> IntArray:
    """Best action per row of ``values`` (N, A); ties are broken at random, not by index.

    Without random tie-breaking an untrained table (all zeros) would always pick action 0,
    which is a bias the learner never chose. Complexity: O(N · A).
    """
    best = values.max(axis=1, keepdims=True)
    # Among the best actions, the largest random key wins; the others are pushed below zero.
    keys = np.where(values >= best, gen.random(values.shape), -1.0)
    return keys.argmax(axis=1).astype(np.int64)


def epsilon_greedy(
    values: FloatArray, epsilon: FloatArray | float, gen: np.random.Generator
) -> tuple[IntArray, NDArray[np.bool_]]:
    """Explore with probability ``epsilon``, otherwise exploit.

    Returns ``(actions, explored)``. ``epsilon`` may be one number or one value per learner.
    The same number of random draws is made whatever is chosen, so a run stays reproducible.
    Complexity: O(N · A).
    """
    n, actions = values.shape
    chosen = greedy(values, gen)
    random_action = gen.integers(0, actions, n)
    explored = gen.random(n) < epsilon
    return np.where(explored, random_action, chosen).astype(np.int64), explored


def q_update(
    q: FloatArray,
    state: IntArray,
    action: IntArray,
    reward: FloatArray,
    next_state: IntArray,
    alpha: float,
    gamma: float,
    terminal: NDArray[np.bool_] | None = None,
    rows: IntArray | None = None,
) -> FloatArray:
    """Apply one Q-learning step to each learner, in place. Returns the temporal-difference errors.

    ``q`` is ``(N, S, A)``. ``rows`` selects which learners are updated (default: all); the
    other arguments have one entry per selected learner. After a ``terminal`` transition
    nothing follows, so the target is the reward alone. Complexity: O(n · A).
    """
    if rows is None:
        rows = np.arange(q.shape[0])
    future = q[rows, next_state].max(axis=1)
    if terminal is not None:
        future = np.where(terminal, 0.0, future)
    error = reward + gamma * future - q[rows, state, action]
    q[rows, state, action] += alpha * error
    return error
