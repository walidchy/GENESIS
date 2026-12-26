"""Rewinding a run exactly, and looking inside one organism."""

from __future__ import annotations

import json

import numpy as np
import pytest

from app.analytics.history import metric_series
from app.analytics.inspect import inspect_organism
from app.neural.network import forward
from app.simulation.config import EventSpec, SimulationConfig
from app.simulation.engine import Engine
from app.simulation.timeline import Timeline


def _engine(controller: str = "rule") -> Engine:
    return Engine(
        SimulationConfig.model_validate(
            {
                "seed": 8,
                "world": {"width": 400, "height": 400, "obstacle_count": 2},
                "resources": {"initial_food": 200, "max_food": 400, "regen_rate": 5.0},
                "organisms": {
                    "initial_population": 50,
                    "max_population": 250,
                    "controller": controller,
                },
            }
        )
    )


def test_any_past_tick_is_rebuilt_exactly_including_interventions() -> None:
    engine = _engine()
    timeline = Timeline(engine, interval=25)
    hashes = {0: engine.state_hash()}
    for _ in range(130):
        if engine.tick in (40, 75):
            engine.trigger(EventSpec(kind="meteor", radius=80))
        engine.step()
        timeline.observe(engine)
        hashes[engine.tick] = engine.state_hash()
    for tick in (0, 12, 25, 40, 41, 75, 76, 99, 130):
        assert timeline.rebuild(tick, engine.event_log).state_hash() == hashes[tick], tick


def test_memory_stays_bounded_by_thinning() -> None:
    engine = _engine()
    timeline = Timeline(engine, interval=2, max_keyframes=8)
    for _ in range(120):
        engine.step()
        timeline.observe(engine)
    assert len(timeline.ticks) <= 8
    assert timeline.ticks[0] == 0
    assert timeline.interval > 2
    assert timeline.rebuild(77, engine.event_log).tick == 77


def test_a_branch_diverges_without_touching_the_original() -> None:
    engine = _engine()
    timeline = Timeline(engine, interval=20)
    for _ in range(60):
        engine.step()
        timeline.observe(engine)
    before = engine.state_hash()
    other = timeline.rebuild(50, engine.event_log)
    fork = timeline.fork(other)
    other.trigger(EventSpec(kind="meteor", x=200, y=200, radius=200, strength=1.0))
    other.run(10)
    assert engine.state_hash() == before
    assert other.state_hash() != before
    assert fork.rebuild(30, []).tick == 30  # the shared past is still reachable
    with pytest.raises(ValueError, match="before the start"):
        fork.rebuild(-1, [])


def test_inspecting_a_neural_organism_shows_what_its_brain_did() -> None:
    engine = _engine("neural")
    engine.run(30)
    organism = int(engine.population.id[0])
    report = inspect_organism(engine, organism)
    json.dumps(report)
    assert report["alive"]
    network = report["network"]
    assert [len(layer) for layer in network["activations"]] == [14, 12, 3]
    senses = np.array([list(report["senses"].values())])
    weights = engine.population.weights[:1]
    # Recomputing from the reported (rounded) senses must agree with the reported output.
    output = forward(weights, senses, engine.architecture)[0]
    np.testing.assert_allclose(network["activations"][-1], output, atol=0.01)
    assert report["action"]["turn"] == pytest.approx(network["activations"][-1][0], abs=0.002)


def test_inspecting_the_dead_and_the_unknown() -> None:
    engine = _engine()
    engine.trigger(EventSpec(kind="meteor", x=200, y=200, radius=300, strength=1.0))
    engine.step()
    dead = int(np.flatnonzero(engine.lineage.column("death") >= 0)[0])
    report = inspect_organism(engine, dead)
    assert not report["alive"]
    assert report["cause"] == "damage"
    assert report["body"] is None
    with pytest.raises(KeyError):
        inspect_organism(engine, 10_000_000)


def test_births_and_deaths_of_the_tick_are_located() -> None:
    engine = _engine()
    births = deaths = 0
    for _ in range(300):
        engine.step()
        births += engine.births_now[0].size
        deaths += engine.deaths_now[0].size
    assert births == engine.born_total > 0
    assert deaths == engine.dead_total


def test_the_report_says_where_an_organism_is_and_which_way_it_faces() -> None:
    engine = _engine()
    engine.run(25)
    pop = engine.population
    body = inspect_organism(engine, int(pop.id[3]))["body"]
    assert (body["x"], body["y"]) == (round(float(pop.x[3]), 1), round(float(pop.y[3]), 1))
    assert body["heading"] == round(float(pop.heading[3]), 3)


def test_the_series_of_a_run_are_the_samples_the_engine_recorded() -> None:
    engine = _engine()
    engine.run(40)
    series = metric_series(engine.history, points=1000)
    assert series["tick"] == [row["tick"] for row in engine.history]
    for name in ("population", "food", "memories", "marked_share"):
        assert series[name] == [round(row[name], 4) for row in engine.history]
    # Nobody remembers anything here and every founder counts as marked.
    assert set(series["memories"]) == {0.0}
    assert set(series["marked_share"]) == {1.0}
