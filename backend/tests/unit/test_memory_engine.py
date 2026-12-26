"""Memory in a running world: what is stored, what it costs, and what it leaves untouched."""

from __future__ import annotations

import numpy as np
import pytest

from app.analytics.inspect import inspect_organism
from app.organisms import memory as mem
from app.organisms.controllers import THROTTLE, TURN, RuleController, neural_architecture
from app.organisms.memory import DANGER, EMPTY, FOOD, FORMED, KIND, MEMORY_SENSES, STRENGTH, X, Y
from app.organisms.sensors import SENSOR_COUNT, SENSOR_NAMES, sensor_names
from app.simulation import snapshot
from app.simulation.config import SimulationConfig
from app.simulation.engine import Engine
from app.simulation.rng import RandomStreams


def config(slots: int = 4, **organisms) -> SimulationConfig:
    return SimulationConfig.model_validate(
        {
            "seed": 9,
            "world": {"width": 500, "height": 500, "obstacle_count": 3},
            "resources": {"initial_food": 120, "max_food": 300, "regen_rate": 3.0},
            "organisms": {
                "initial_population": 60,
                "max_population": 400,
                "memory": {"slots": slots},
                **organisms,
            },
        }
    )


def alone(**memory) -> Engine:
    """One organism in an empty, even world, so a test can put things where it wants them."""
    engine = Engine(
        SimulationConfig.model_validate(
            {
                "seed": 3,
                "world": {
                    "width": 400,
                    "height": 400,
                    "obstacle_count": 0,
                    "biome_layout": "uniform",
                    "temperature_spread": 0,
                },
                "resources": {"initial_food": 0, "max_food": 50, "regen_rate": 0.0},
                "organisms": {"initial_population": 1, "memory": {"slots": 3, **memory}},
            }
        )
    )
    pop = engine.population
    pop.x[:], pop.y[:], pop.heading[:] = 200.0, 200.0, 0.0
    return engine


def put_food(engine: Engine, x: float, y: float) -> None:
    engine.food.x, engine.food.y = np.array([x]), np.array([y])


# -- a world without memory is the world it always was --------------------------------------
def test_a_world_without_memory_carries_none() -> None:
    engine = Engine(config(slots=0))
    engine.run(60)
    assert not engine.remembers
    assert "memory" not in engine.population.acquired
    assert engine.last_senses.shape[1] == SENSOR_COUNT
    assert engine.latest["memories"] == 0.0
    report = inspect_organism(engine, int(engine.population.id[0]))
    assert report["memory"] is None
    assert list(report["senses"]) == list(SENSOR_NAMES)


def test_memory_needs_a_controller_that_reads_it() -> None:
    for controller in ("random", "qlearning", "instinct", "hybrid"):
        with pytest.raises(ValueError, match="needs a controller that reads memory"):
            config(controller=controller)
    assert config(controller="neural").organisms.memory.slots == 4
    assert config(slots=0, controller="hybrid").organisms.memory.slots == 0  # off: anything goes


# -- what is stored -------------------------------------------------------------------------
def test_an_organism_remembers_where_it_ate() -> None:
    engine = alone()
    put_food(engine, 204.0, 200.0)  # touching, dead ahead
    engine.step()
    assert engine.food.count == 0
    place = engine.population.acquired["memory"][0, 0]
    assert place[2:].tolist() == [1.0, FOOD, 1.0]  # full strength, a meal, formed at tick 1
    # the place is where the organism was when it ate
    assert (place[X], place[Y]) == (engine.population.x[0], engine.population.y[0])
    assert engine.latest["memories"] == 0.0  # sampled every ten ticks: not yet
    engine.run(9)
    assert engine.latest["memories"] == 1.0


def test_losing_health_is_remembered_as_danger() -> None:
    engine = alone()
    engine.population.health[:] = 0.5
    engine.step()  # healing only: nothing to remember
    assert not engine.population.acquired["memory"].any()
    engine.config.organisms.metabolism.hazard_scale = 1.0
    engine.terrain = engine.terrain.with_fields(
        np.full_like(engine.terrain.biome, 5), engine.terrain.temperature
    )  # volcanic ground everywhere: it wounds faster than a body heals
    engine.step()
    place = engine.population.acquired["memory"][0, 0]
    assert place[2:4].tolist() == [1.0, DANGER]


def test_a_fruitless_stay_wears_a_food_memory_out_and_seeing_food_does_not() -> None:
    def with_a_food_memory_here() -> tuple[Engine, np.ndarray]:
        engine = alone(disappointment=0.5, decay=0.0)
        store = engine.population.acquired["memory"]
        here = np.array([200.0])
        mem.record(store, np.array([0]), here, here, FOOD, 0, 30.0, engine.geometry)
        return engine, store

    engine, store = with_a_food_memory_here()
    engine.run(3)  # it wanders a few units: still at the place, and nothing to see
    assert store[0, 0, STRENGTH] == pytest.approx(0.125)
    engine.run(2)
    assert store[0, 0, KIND] == EMPTY  # 0.03 is under the threshold of 0.05: forgotten

    watching, store = with_a_food_memory_here()
    put_food(watching, 200.0, 240.0)  # in sight, out of reach, off to the side
    watching.step()
    assert store[0, 0, STRENGTH] == 1.0


def test_nothing_remembered_predates_its_owner() -> None:
    engine = Engine(config())
    engine.run(500)
    pop = engine.population
    assert engine.born_total > 50
    store = pop.acquired["memory"]
    assert store.shape == (len(pop), 4, 5)
    held = store[:, :, KIND] != EMPTY
    assert held.any()
    # A memory formed before its owner was born could only have been inherited.
    assert (store[:, :, FORMED][held] >= np.repeat(pop.birth_tick[:, None], 4, axis=1)[held]).all()
    assert (store[:, :, STRENGTH][held] >= engine.config.organisms.memory.forget_below).all()
    assert (store[:, :, STRENGTH][~held] == 0.0).all()
    assert engine.geometry.contains(store[:, :, X][held], store[:, :, Y][held]).all()
    assert 0.0 < engine.latest["memories"] <= 4.0


# -- what it costs, and what it does not touch ----------------------------------------------
def test_every_slot_is_paid_for_each_tick_used_or_not() -> None:
    def after_one_tick(slots: int) -> np.ndarray:
        engine = Engine(config(slots=slots, memory={"slots": slots, "upkeep": 0.01}))
        engine.food.remove(np.ones(engine.food.count, dtype=bool))  # nothing to eat or recall
        engine.step()
        return engine.population.energy

    none, four = after_one_tick(0), after_one_tick(4)
    # Empty memories are silent, so both populations acted alike: only the upkeep differs.
    assert none - four == pytest.approx(np.full(none.size, 4 * 0.01))


def test_the_same_seed_gives_the_same_memories() -> None:
    a, b = Engine(config()), Engine(config())
    a.run(200)
    b.run(200)
    assert a.state_hash() == b.state_hash()
    np.testing.assert_array_equal(a.population.acquired["memory"], b.population.acquired["memory"])
    plain = Engine(config(slots=0))
    plain.run(200)
    assert plain.state_hash() != a.state_hash()  # memory is part of the state


def test_memories_survive_a_snapshot_exactly() -> None:
    original = Engine(config())
    original.run(150)
    restored = snapshot.load(snapshot.save(original))
    np.testing.assert_array_equal(
        restored.population.acquired["memory"], original.population.acquired["memory"]
    )
    original.run(100)
    restored.run(100)
    assert restored.state_hash() == original.state_hash()
    # a world without memory cannot be opened as one with it, or the other way round
    header = snapshot.read_header(snapshot.save(original))
    assert header["config"]["organisms"]["memory"]["slots"] == 4


# -- what a controller is given, and what the forager makes of it ---------------------------
def test_the_memory_senses_follow_the_fixed_ones() -> None:
    assert sensor_names(False) == SENSOR_NAMES
    assert sensor_names(True) == SENSOR_NAMES + MEMORY_SENSES
    engine = Engine(config(controller="neural"))
    engine.run(30)
    assert engine.last_senses.shape[1] == SENSOR_COUNT + 6
    assert neural_architecture(engine.config).inputs == SENSOR_COUNT + 6
    assert neural_architecture(config(slots=0, controller="neural")).inputs == SENSOR_COUNT
    report = inspect_organism(engine, int(engine.population.id[0]))
    assert report["network"]["inputs"] == list(SENSOR_NAMES + MEMORY_SENSES)
    assert len(report["network"]["activations"][0]) == SENSOR_COUNT + 6


def sensed(**values: float) -> np.ndarray:
    names = sensor_names(True)
    row = np.zeros((1, len(names)))
    for name, value in values.items():
        row[0, names.index(name)] = value
    return row


def decide(sensors: np.ndarray) -> np.ndarray:
    return RuleController().decide(sensors, sensors, RandomStreams(5)["controllers"])[0]


def test_the_forager_heads_for_a_remembered_place_only_when_no_food_is_in_sight() -> None:
    left = decide(sensed(memory_food_sin=0.6, memory_food_cos=0.8, memory_food_strength=0.7))
    assert left[[TURN, THROTTLE]].tolist() == [1.0, 0.85]
    behind = decide(sensed(memory_food_sin=-0.1, memory_food_cos=-0.99, memory_food_strength=1.0))
    assert behind[TURN] == -1.0  # a full turn, not a gentle one that walks away from it
    # food in sight wins over any memory
    seen = decide(
        sensed(food_sin=-0.3, food_cos=0.95, food_proximity=0.4, memory_food_sin=1.0,
               memory_food_strength=1.0)
    )  # fmt: skip
    assert seen[TURN] == pytest.approx(-0.6)
    # at the place there is no bearing: the forager wanders, as it does with no memory at all
    here = decide(sensed(memory_food_strength=1.0))
    nothing = decide(sensed())
    assert here[TURN] == nothing[TURN]
    assert abs(here[TURN]) <= 0.3


def test_the_forager_turns_away_from_a_remembered_danger_close_ahead() -> None:
    ahead = decide(
        sensed(memory_danger_sin=0.3, memory_danger_cos=0.95, memory_danger_proximity=0.8)
    )
    assert ahead[TURN] == -1.0  # danger ahead to the left: turn right
    far = decide(sensed(memory_danger_sin=0.3, memory_danger_cos=0.95, memory_danger_proximity=0.3))
    behind = decide(
        sensed(memory_danger_sin=0.3, memory_danger_cos=-0.95, memory_danger_proximity=0.8)
    )
    assert max(abs(far[TURN]), abs(behind[TURN])) <= 0.3  # neither is minded: a plain wander


# -- the inspector --------------------------------------------------------------------------
def test_the_inspector_lists_the_places_as_they_are_stored() -> None:
    engine = Engine(config())
    engine.run(300)
    pop = engine.population
    store = pop.acquired["memory"]
    row = int((store[:, :, KIND] != EMPTY).sum(axis=1).argmax())  # whoever remembers most
    report = inspect_organism(engine, int(pop.id[row]))
    places = report["memory"]["places"]
    assert (report["memory"]["slots"], report["memory"]["radius"]) == (4, 30.0)
    assert len(places) == int((store[row, :, KIND] != EMPTY).sum()) >= 1
    assert [p["strength"] for p in places] == sorted((p["strength"] for p in places), reverse=True)
    for place in places:
        stored = store[row, place["slot"]]
        assert place["kind"] == mem.KINDS[int(stored[KIND])]
        assert place["x"] == round(float(stored[X]), 1)
        assert place["strength"] == round(float(stored[STRENGTH]), 4)
        assert place["age"] == engine.tick - int(stored[FORMED]) >= 0
    assert set(MEMORY_SENSES) <= set(report["senses"])
    dead = next(i for i in range(60) if i not in set(pop.id.tolist()))
    assert inspect_organism(engine, dead)["memory"] is None  # the dead remember nothing


# -- two lines in one world -------------------------------------------------------------------
def shared(slots: int, **memory) -> SimulationConfig:
    return config(slots=slots, memory={"slots": slots, "share": 0.5, **memory})


def test_only_the_marked_line_remembers_and_pays() -> None:
    engine = Engine(shared(4, upkeep=0.01))
    pop = engine.population
    has = mem.marked(pop.lineage, 0.5)
    assert 25 <= int(has.sum()) <= 35  # about half of sixty founders
    assert engine.history[0]["marked_share"] == pytest.approx(has.mean())

    plain = Engine(config(slots=0))
    for world in (engine, plain):
        world.food.remove(np.ones(world.food.count, dtype=bool))
        world.step()
    # with nothing to eat or recall both worlds acted alike: the marked paid, the others did not
    assert plain.population.energy - pop.energy == pytest.approx(np.where(has, 0.04, 0.0))

    engine = Engine(shared(4))
    engine.run(400)
    pop = engine.population
    has = mem.marked(pop.lineage, 0.5)
    store = pop.acquired["memory"]
    assert (store[has][:, :, KIND] != EMPTY).any()
    assert not store[~has].any()  # the other line never stored a thing
    unmarked = int(pop.id[~has][0])
    report = inspect_organism(engine, unmarked)
    assert report["memory"]["remembers"] is False
    assert report["memory"]["places"] == []
    assert all(report["senses"][name] == 0.0 for name in MEMORY_SENSES)
    assert inspect_organism(engine, int(pop.id[has][0]))["memory"]["remembers"] is True


def test_a_mark_with_no_memory_changes_nothing() -> None:
    marked_only, plain = Engine(shared(0)), Engine(config(slots=0))
    marked_only.run(300)
    plain.run(300)
    assert marked_only.state_hash() == plain.state_hash()
    assert plain.latest["marked_share"] == 1.0  # every founder is marked when the share is 1
    assert 0.0 < marked_only.latest["marked_share"] < 1.0


def test_the_mark_is_inherited_through_the_founder() -> None:
    engine = Engine(shared(0))
    engine.run(600)
    pop = engine.population
    assert pop.generation.max() >= 2
    assert np.array_equal(
        mem.marked(pop.lineage, 0.5), mem.marked(engine.lineage.column("founder")[pop.id], 0.5)
    )
