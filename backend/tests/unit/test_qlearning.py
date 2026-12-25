"""Q-learning itself, checked against exact dynamic programming on a small grid world."""

from __future__ import annotations

import itertools

import numpy as np
import pytest

from app.learning.gridworld import GridWorld, greedy_path, train, transitions, value_iteration
from app.learning.qlearning import epsilon_greedy, greedy, q_update

MAZE = GridWorld(
    (
        "S..#....",
        ".#.#.##.",
        ".#...#..",
        ".####.#.",
        "......#G",
    )
)
GAMMA = 0.95


def test_one_update_follows_the_rule_by_hand() -> None:
    q = np.zeros((1, 3, 2))
    q[0, 1] = [0.5, 2.0]  # the next state's best action is worth 2
    error = q_update(
        q, np.array([0]), np.array([1]), np.array([1.0]), np.array([1]), alpha=0.1, gamma=0.9
    )
    # target = 1 + 0.9 * 2 = 2.8; the estimate moves a tenth of the way from 0
    assert error == pytest.approx([2.8])
    assert q[0, 0, 1] == pytest.approx(0.28)
    assert q[0, 0, 0] == 0.0
    assert q[0, 1].tolist() == [0.5, 2.0]


def test_a_terminal_transition_has_no_future() -> None:
    q = np.zeros((1, 2, 2))
    q[0, 1] = [5.0, 5.0]
    q_update(
        q,
        np.array([0]),
        np.array([0]),
        np.array([1.0]),
        np.array([1]),
        alpha=1.0,
        gamma=0.9,
        terminal=np.array([True]),
    )
    assert q[0, 0, 0] == 1.0


def test_learners_do_not_share_what_they_learn() -> None:
    q = np.zeros((3, 2, 2))
    q_update(
        q,
        np.array([0]),
        np.array([1]),
        np.array([1.0]),
        np.array([1]),
        alpha=0.5,
        gamma=0.0,
        rows=np.array([1]),
    )
    assert q[1, 0, 1] == 0.5
    assert np.count_nonzero(q) == 1


def test_ties_are_broken_without_favouring_an_action() -> None:
    gen = np.random.default_rng(0)
    picks = greedy(np.zeros((20_000, 4)), gen)
    assert np.bincount(picks, minlength=4) == pytest.approx([5000] * 4, rel=0.05)
    mixed = np.tile([0.0, 1.0, 1.0, -3.0], (20_000, 1))
    assert np.bincount(greedy(mixed, gen), minlength=4)[[0, 3]].tolist() == [0, 0]
    assert greedy(np.array([[0.0, 0.2, 0.1]]), gen).tolist() == [1]


def test_exploration_happens_as_often_as_asked() -> None:
    gen = np.random.default_rng(1)
    values = np.tile([0.0, 0.0, 1.0], (40_000, 1))
    actions, explored = epsilon_greedy(values, 0.3, gen)
    assert explored.mean() == pytest.approx(0.3, abs=0.01)
    # a third of the explorations land on the best action by chance
    assert (actions == 2).mean() == pytest.approx(0.7 + 0.3 / 3, abs=0.01)
    assert not epsilon_greedy(values, 0.0, gen)[1].any()
    assert epsilon_greedy(values, 1.0, gen)[1].all()
    per_learner = np.array([0.0, 1.0] * 20_000)
    _, explored = epsilon_greedy(values, per_learner, gen)
    assert explored.reshape(-1, 2).all(axis=0).tolist() == [False, True]


def test_exploring_or_not_uses_the_same_number_of_random_draws() -> None:
    """Otherwise changing epsilon would shift every later random number of a run."""
    values = np.random.default_rng(2).normal(size=(50, 5))
    a, b = np.random.default_rng(3), np.random.default_rng(3)
    epsilon_greedy(values, 0.0, a)
    epsilon_greedy(values, 1.0, b)
    assert a.random() == b.random()


def test_value_iteration_solves_a_corridor_exactly() -> None:
    world = GridWorld(("S..G",), step_reward=-1.0, goal_reward=10.0)
    q = value_iteration(world, gamma=0.5)
    # from the cell beside the goal: 10. one further: -1 + 0.5 * 10 = 4. From the start: 1.
    assert q[2, 1] == pytest.approx(10.0)
    assert q[1, 1] == pytest.approx(4.0)
    assert q[0, 1] == pytest.approx(1.0)
    assert q[1, 3] == pytest.approx(-1 + 0.5 * 1.0)  # stepping back first
    assert q[0, 0] == pytest.approx(-1 + 0.5 * 1.0)  # bumping into the edge wastes a step
    assert np.all(q[world.goal] == 0)


def test_q_learning_converges_to_the_optimal_values() -> None:
    exact = value_iteration(MAZE, GAMMA)
    tables, goals = train(
        MAZE, learners=40, steps=6000, alpha=0.2, gamma=GAMMA, epsilon=0.3,
        gen=np.random.default_rng(7),
    )  # fmt: skip
    best = greedy_path(MAZE, exact)
    assert best[-1] == MAZE.goal
    for learned in tables:  # every learner, each from its own experience
        path = greedy_path(MAZE, learned)
        assert path[-1] == MAZE.goal
        assert len(path) == len(best)  # as short as the best possible route
        # along that route the learned values are the exact ones
        for state, following in itertools.pairwise(path):
            action = int(learned[state].argmax())
            assert MAZE.step(state, action)[0] == following
            assert learned[state, action] == pytest.approx(exact[state, action], abs=0.02)
    # trial and error pays off: the goal is reached far more often late than early
    assert goals[-1000:].sum() > 3 * goals[:1000].sum()


def test_without_exploration_the_table_can_stay_wrong() -> None:
    """Why exploration matters: a greedy learner may never try the action that is better."""
    world = GridWorld(("S.G",), step_reward=-0.1, goal_reward=1.0)
    exact = value_iteration(world, 0.9)
    never = train(world, 20, 400, alpha=0.5, gamma=0.9, epsilon=0.0, gen=np.random.default_rng(1))
    always = train(world, 20, 400, alpha=0.5, gamma=0.9, epsilon=1.0, gen=np.random.default_rng(1))
    # random behaviour still learns the best values: the update does not follow the behaviour
    assert np.abs(always[0] - exact).max() < 0.01
    # greedy behaviour reaches the goal but leaves the pairs it never tried at zero
    assert never[1].sum() > 0
    assert np.abs(never[0] - exact).max() > 0.05


def test_learning_is_reproducible_from_the_seed() -> None:
    first = train(MAZE, 8, 500, 0.2, GAMMA, 0.2, np.random.default_rng(11))
    again = train(MAZE, 8, 500, 0.2, GAMMA, 0.2, np.random.default_rng(11))
    other = train(MAZE, 8, 500, 0.2, GAMMA, 0.2, np.random.default_rng(12))
    assert np.array_equal(first[0], again[0])
    assert np.array_equal(first[1], again[1])
    assert not np.array_equal(first[0], other[0])


def test_lookup_tables_repeat_the_rules() -> None:
    target, reward, done = transitions(MAZE)
    for state in range(MAZE.states):
        if MAZE.free(state):
            for action in range(4):
                expected = MAZE.step(state, action)
                assert (
                    target[state, action],
                    reward[state, action],
                    done[state, action],
                ) == expected


def test_grid_world_rules() -> None:
    assert MAZE.shape == (5, 8)
    assert MAZE.start == 0
    assert MAZE.goal == 39
    assert MAZE.step(0, 0) == (0, -0.04, False)  # the edge
    assert MAZE.step(0, 2) == (8, -0.04, False)
    assert MAZE.step(1, 2) == (1, -0.04, False)  # a wall
    assert MAZE.step(31, 2) == (39, 1.0, True)
    assert not MAZE.free(3)
    with pytest.raises(ValueError, match="one start"):
        GridWorld(("S.", ".."))
    with pytest.raises(ValueError, match="only contain"):
        GridWorld(("S?G",))
