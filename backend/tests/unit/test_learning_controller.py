"""Organisms that act from action values: what is inborn, what is learned, and what is lost."""

from __future__ import annotations

import numpy as np
import pytest
from pydantic import ValidationError

from app.analytics.inspect import inspect_organism
from app.learning.controller import TABLE_SIZE, TabularController
from app.learning.states import (
    ACTION_COUNT,
    ACTIONS,
    AHEAD,
    MOTOR,
    STATE_COUNT,
    describe,
    encode,
)
from app.organisms.controllers import EAT, THROTTLE, TURN, make_controller
from app.organisms.sensors import SENSOR_COUNT
from app.simulation import snapshot
from app.simulation.config import SimulationConfig
from app.simulation.engine import Engine

SMALL = {
    "world": {"width": 400, "height": 400, "obstacle_count": 0},
    "resources": {"initial_food": 220, "max_food": 400, "regen_rate": 2.0},
    "organisms": {"initial_population": 40, "max_population": 300},
}


def config(kind: str, seed: int = 5, **organisms) -> SimulationConfig:
    base = SimulationConfig().with_overrides(SMALL)
    return base.with_overrides({"seed": seed, "organisms": {"controller": kind, **organisms}})


def senses(**values: float) -> np.ndarray:
    names = {
        "food_sin": 0, "food_cos": 1, "food": 2, "energy": 5,
        "prey_sin": 8, "prey_cos": 9, "prey": 10,
        "threat_sin": 11, "threat_cos": 12, "threat": 13,
    }  # fmt: skip
    row = np.zeros((1, SENSOR_COUNT))
    row[0, 5] = -1.0  # an empty stomach unless told otherwise
    for name, value in values.items():
        row[0, names[name]] = value
    return row


# -- states and actions -------------------------------------------------------------------
def test_states_are_the_product_of_three_readings() -> None:
    assert STATE_COUNT == 50
    assert ACTION_COUNT == 5
    seen = {tuple(describe(state).values()) for state in range(STATE_COUNT)}
    assert len(seen) == STATE_COUNT
    assert describe(0) == {"food": "no food", "energy": "hungry", "other": "nobody"}
    assert describe(49) == {"food": "food in reach", "energy": "fed", "other": "other close"}
    with pytest.raises(ValueError, match="outside"):
        describe(50)


@pytest.mark.parametrize(
    ("reading", "expected"),
    [
        ({}, "no food"),
        ({"food": 0.4, "food_cos": 1.0}, "food ahead"),
        ({"food": 0.4, "food_sin": 0.6, "food_cos": 0.8}, "food left"),
        ({"food": 0.4, "food_sin": -0.6, "food_cos": 0.8}, "food right"),
        ({"food": 0.4, "food_sin": 0.1, "food_cos": -0.99}, "food left"),  # behind, a bit left
        ({"food": 0.95, "food_sin": 0.6, "food_cos": 0.8}, "food in reach"),
    ],
)
def test_food_reading(reading: dict, expected: str) -> None:
    state = int(encode(senses(**reading), np.array([0.9]))[0])
    assert describe(state)["food"] == expected
    assert describe(state)["energy"] == "hungry"
    assert describe(state)["other"] == "nobody"


def test_energy_and_the_other_organism() -> None:
    reach = np.array([0.9])
    assert describe(int(encode(senses(energy=0.2), reach)[0]))["energy"] == "fed"
    assert describe(int(encode(senses(energy=-0.01), reach)[0]))["energy"] == "hungry"
    hunter = senses(prey=0.5, prey_sin=-0.9, prey_cos=0.3)
    assert describe(int(encode(hunter, reach)[0]))["other"] == "other right"
    grazer = senses(threat=0.5, threat_sin=0.0, threat_cos=1.0)
    assert describe(int(encode(grazer, reach)[0]))["other"] == "other ahead"
    assert describe(int(encode(senses(threat=0.85), reach)[0]))["other"] == "other close"
    edge = senses(food=0.4, food_sin=float(np.sqrt(1 - AHEAD**2)), food_cos=AHEAD)
    assert describe(int(encode(edge, reach)[0]))["food"] == "food ahead"


def test_actions_are_motor_commands_inside_the_engine_s_ranges() -> None:
    assert ACTIONS == ("forward", "turn left", "turn right", "eat", "rest")
    assert MOTOR.shape == (ACTION_COUNT, 3)
    assert np.all(np.abs(MOTOR[:, TURN]) <= 1)
    assert np.all((MOTOR[:, THROTTLE] >= 0) & (MOTOR[:, THROTTLE] <= 1))
    assert MOTOR[:, EAT].tolist() == [0, 0, 0, 1, 0]
    assert MOTOR[1, TURN] == -MOTOR[2, TURN] > 0  # left is the positive turn


# -- the three kinds ----------------------------------------------------------------------
def test_kinds_differ_only_in_where_values_come_from() -> None:
    kinds = {kind: make_controller(config(kind)) for kind in ("qlearning", "instinct", "hybrid")}
    assert all(isinstance(controller, TabularController) for controller in kinds.values())
    assert [(c.learns, c.inherits) for c in kinds.values()] == [
        (True, False),
        (False, True),
        (True, True),
    ]
    assert kinds["instinct"].upkeep == 0.0  # no learning, nothing to pay for
    assert kinds["qlearning"].upkeep == kinds["hybrid"].upkeep > 0


def test_a_blank_slate_learner_inherits_nothing() -> None:
    engine = Engine(config("qlearning"))
    pop = engine.population
    assert pop.weights.shape == (40, 0)  # no inherited controller values at all
    assert pop.acquired["q"].shape == (40, STATE_COUNT, ACTION_COUNT)
    assert not pop.acquired["q"].any()
    born_at = None
    for _ in range(600):
        before = engine.born_total
        engine.step()
        pop = engine.population
        born = engine.born_total - before
        if born and born_at is None:
            born_at = engine.tick
            newest = slice(len(pop) - born, None)
            assert not pop.acquired["q"][newest].any()  # empty at birth, whatever the parent knew
            assert np.all(pop.acquired["q_state"][newest] == -1)
        for array in pop.acquired.values():
            assert array.shape[0] == len(pop)  # births and deaths keep every array in step
    assert born_at is not None
    assert np.abs(pop.acquired["q"]).sum() > 0  # experience has left a trace


def test_instinct_is_inherited_and_never_changes_in_life() -> None:
    engine = Engine(config("instinct"))
    pop = engine.population
    assert pop.acquired == {}
    assert pop.weights.shape == (40, TABLE_SIZE)
    inborn = {int(i): pop.weights[row].copy() for row, i in enumerate(pop.id)}
    engine.run(300)
    pop = engine.population
    survivors = [row for row, i in enumerate(pop.id) if int(i) in inborn]
    assert survivors
    for row in survivors:
        assert np.array_equal(pop.weights[row], inborn[int(pop.id[row])])


def test_offspring_inherit_the_inborn_table_not_what_the_parent_learned() -> None:
    """No Lamarckian inheritance: with mutation off, a child's table is its parent's at birth."""
    engine = Engine(config("hybrid", learning={"innate_mutation_rate": 0.0}))
    checked = 0
    for _ in range(900):
        before = engine.born_total
        engine.step()
        pop = engine.population
        born = engine.born_total - before
        for row in range(len(pop) - born, len(pop)):
            parent = np.flatnonzero(pop.id == pop.parent[row])
            if not parent.size:
                continue  # the parent died in the same tick
            inborn = pop.weights[row].reshape(STATE_COUNT, ACTION_COUNT)
            assert np.array_equal(pop.weights[row], pop.weights[parent[0]])
            assert np.array_equal(
                pop.acquired["q"][row], inborn
            )  # starts from what it was born with
            assert not np.array_equal(
                pop.acquired["q"][parent[0]], inborn
            )  # the parent has moved on
            checked += 1
    assert checked > 5


def test_learning_changes_the_learned_table_and_leaves_the_inborn_one_alone() -> None:
    engine = Engine(config("hybrid"))
    founders = engine.population.weights.copy()
    ids = engine.population.id.copy()
    engine.run(200)
    pop = engine.population
    rows = np.flatnonzero(np.isin(pop.id, ids))
    assert rows.size
    same = np.flatnonzero(np.isin(ids, pop.id[rows]))
    assert np.array_equal(pop.weights[rows], founders[same])
    learned = pop.acquired["q"][rows].reshape(rows.size, -1)
    assert np.abs(learned - pop.weights[rows]).max() > 0.01


def test_experience_teaches_a_learner_to_eat_what_it_touches() -> None:
    engine = Engine(config("qlearning", seed=3))
    engine.run(500)
    pop = engine.population
    in_reach = 4  # food in reach, hungry, nobody around
    q = pop.acquired["q"][:, in_reach]
    experienced = (pop.age > 200) & (np.abs(q).sum(axis=1) > 0)
    assert experienced.sum() >= 20
    eats = q[experienced].argmax(axis=1) == ACTIONS.index("eat")
    assert eats.mean() > 0.7
    assert engine.latest["population"] > 0


def test_exploration_falls_with_age_to_its_floor() -> None:
    controller = make_controller(
        config("qlearning", learning={"epsilon": 0.5, "epsilon_min": 0.1, "epsilon_decay": 0.99})
    )
    epsilon = controller.epsilon(np.array([0.0, 100.0, 10_000.0]))
    assert epsilon == pytest.approx([0.5, 0.5 * 0.99**100, 0.1])


def test_reward_is_the_change_in_energy_and_health_of_the_tick() -> None:
    engine = Engine(config("qlearning", learning={"reward_energy": 2.0, "reward_health": 3.0}))
    pop, controller = engine.population, engine.controller
    capacity = pop.capacity(100.0)
    energy_before, health_before = pop.energy.copy(), pop.health.copy()
    pop.energy = pop.energy + 0.1 * capacity
    pop.health = pop.health - 0.2
    controller.observe(pop, energy_before, health_before, capacity)
    assert pop.acquired["q_reward"] == pytest.approx(np.full(len(pop), 2.0 * 0.1 - 3.0 * 0.2))


def test_learning_costs_energy_every_tick() -> None:
    free = Engine(config("qlearning", learning={"upkeep": 0.0}))
    paying = Engine(config("qlearning", learning={"upkeep": 0.05}))
    free.step()
    paying.step()
    assert np.array_equal(free.population.id, paying.population.id)
    # same seed, same decisions: the only difference after one tick is the upkeep
    assert free.population.energy - paying.population.energy == pytest.approx(
        np.full(len(free.population), 0.05)
    )


def test_learning_settings_are_validated() -> None:
    with pytest.raises(ValidationError, match="epsilon_min must not exceed epsilon"):
        config("qlearning", learning={"epsilon": 0.1, "epsilon_min": 0.2})
    with pytest.raises(ValidationError):
        config("qlearning", learning={"discount": 1.0})
    with pytest.raises(ValidationError):
        config("telepathy")


# -- determinism and snapshots ------------------------------------------------------------
@pytest.mark.parametrize("kind", ["qlearning", "instinct", "hybrid"])
def test_same_seed_same_run_and_another_seed_another_run(kind: str) -> None:
    first, again, other = Engine(config(kind)), Engine(config(kind)), Engine(config(kind, seed=6))
    for engine in (first, again, other):
        engine.run(150)
    assert first.state_hash() == again.state_hash()
    assert first.state_hash() != other.state_hash()


@pytest.mark.parametrize("kind", ["qlearning", "hybrid"])
def test_a_snapshot_carries_what_was_learned(kind: str) -> None:
    engine = Engine(config(kind))
    engine.run(120)
    restored = snapshot.load(snapshot.save(engine))
    assert restored.state_hash() == engine.state_hash()
    for name, array in engine.population.acquired.items():
        assert np.array_equal(restored.population.acquired[name], array)
    engine.run(120)
    restored.run(120)
    assert restored.state_hash() == engine.state_hash()
    assert restored.latest["mean_age_at_death"] == engine.latest["mean_age_at_death"]


def test_what_was_learned_is_part_of_the_state_hash() -> None:
    engine = Engine(config("qlearning"))
    engine.run(30)
    before = engine.state_hash()
    engine.population.acquired["q"][0, 0, 0] += 1e-9
    assert engine.state_hash() != before


def test_a_snapshot_with_the_wrong_learned_state_is_refused() -> None:
    learner = Engine(config("qlearning"))
    learner.run(10)
    data = snapshot.save(learner)
    # the same bytes claimed for a controller that keeps no learned state
    header = snapshot.read_header(data)
    assert header["config"]["organisms"]["controller"] == "qlearning"
    import io
    import json

    arrays = dict(np.load(io.BytesIO(data), allow_pickle=False))
    arrays["acquired_q"] = arrays["acquired_q"][:, :, :3]  # a table with too few actions
    buffer = io.BytesIO()
    np.savez(buffer, **arrays)
    with pytest.raises(snapshot.SnapshotError, match="bad acquired data"):
        snapshot.load(buffer.getvalue())
    del arrays["acquired_q"]
    buffer = io.BytesIO()
    np.savez(buffer, **arrays)
    with pytest.raises(snapshot.SnapshotError, match="acquired state does not match"):
        snapshot.load(buffer.getvalue())
    assert json.loads(bytes(arrays["header"]))["format"] == "genesis-snapshot"


def test_mean_age_at_death_counts_only_completed_lives() -> None:
    engine = Engine(config("rule"))
    assert engine.latest["mean_age_at_death"] == 0.0  # nobody has died yet
    engine.run(400)
    assert engine.dead_total > 0
    assert engine.latest["mean_age_at_death"] == pytest.approx(
        engine.lifetime_total / engine.dead_total
    )
    # the lifespan organisms inherit is another quantity, sampled as a trait
    assert engine.latest["trait_means"]["lifespan"] > engine.latest["mean_age_at_death"]


# -- the inspector ------------------------------------------------------------------------
def test_inspecting_a_learner_shows_what_it_compared_and_what_it_was_born_with() -> None:
    engine = Engine(config("hybrid"))
    engine.run(250)
    pop = engine.population
    row = int(np.argmax(pop.age))  # the most experienced organism
    report = inspect_organism(engine, int(pop.id[row]))["learning"]
    assert report["kind"] == "hybrid"
    assert (report["learns"], report["inherits"]) == (True, True)
    assert report["actions"] == list(ACTIONS)
    assert len(report["table"]) == STATE_COUNT
    assert len(report["table"][0]) == ACTION_COUNT
    assert report["situation"] == describe(report["state"])
    assert 0 <= report["choice"] < ACTION_COUNT
    assert 0.02 <= report["epsilon"] <= 0.3
    # exact, so that the best-valued action reads the same in the report as in the engine
    assert np.array_equal(report["inborn"], pop.weights[row].reshape(STATE_COUNT, -1))
    assert np.array_equal(report["table"], pop.acquired["q"][row])
    assert 1 <= report["changed"] <= STATE_COUNT
    if not report["explored"]:  # a choice that was not a random try is the best-valued action
        values = report["table"][report["state"]]
        assert values[report["choice"]] == max(values)


def test_inspecting_each_kind_reports_only_what_that_kind_has() -> None:
    blank = Engine(config("qlearning"))
    blank.run(60)
    learner = inspect_organism(blank, int(blank.population.id[0]))["learning"]
    assert learner["inborn"] is None  # nothing is inherited
    assert learner["reward"] is not None

    fixed = Engine(config("instinct"))
    fixed.run(60)
    reflex = inspect_organism(fixed, int(fixed.population.id[0]))["learning"]
    assert reflex["table"] == reflex["inborn"]  # what it acts on is what it was born with
    assert (reflex["epsilon"], reflex["reward"], reflex["changed"]) == (0.0, None, None)
    assert reflex["explored"] is False

    ruled = Engine(config("rule"))
    ruled.run(5)
    assert inspect_organism(ruled, int(ruled.population.id[0]))["learning"] is None


# -- mutation of what is inherited --------------------------------------------------------
def _hash_after(kind: str, ticks: int = 400, **organisms: dict) -> str:
    engine = Engine(config(kind, **organisms))
    engine.run(ticks)
    assert engine.born_total > 0  # otherwise nothing was inherited and nothing could differ
    return engine.state_hash()


def test_inborn_tables_mutate_by_their_own_parameters() -> None:
    usual = _hash_after("instinct")
    # the mutation of network weights is not theirs to feel...
    assert _hash_after("instinct", reproduction={"weight_mutation_sigma": 1.0}) == usual
    # ...and their own is
    assert _hash_after("instinct", learning={"innate_mutation_sigma": 0.01}) != usual
    assert _hash_after("hybrid", learning={"innate_mutation_rate": 0.0}) != _hash_after("hybrid")


def test_network_weights_keep_their_own_mutation() -> None:
    usual = _hash_after("neural")
    assert _hash_after("neural", learning={"innate_mutation_sigma": 1.0}) == usual
    assert _hash_after("neural", reproduction={"weight_mutation_sigma": 0.5}) != usual
