"""Climate cycles and environmental events: their size, timing, log and reproducibility."""

from __future__ import annotations

import numpy as np
import pytest

from app.environment.climate import Climate, climate_at, daylight
from app.environment.events import ActiveEvent, apply_events, impact_injury
from app.environment.terrain import BIOME_KEYS
from app.simulation.config import ClimateConfig, EventSpec, SimulationConfig
from app.simulation.engine import Engine


def _config(**overrides) -> SimulationConfig:
    base = {
        "seed": 11,
        "world": {"width": 500, "height": 500, "obstacle_count": 3},
        "resources": {"initial_food": 200, "max_food": 500, "regen_rate": 5.0},
        "organisms": {"initial_population": 80, "max_population": 400},
    }
    return SimulationConfig.model_validate(base | overrides)


def test_cycles_are_off_by_default() -> None:
    assert climate_at(12_345, ClimateConfig()) == Climate()


def test_day_starts_at_noon_and_night_shortens_sight() -> None:
    cfg = ClimateConfig(day_length=1000, night_vision=0.4)
    assert daylight(0, 1000) == 1.0
    assert daylight(500, 1000) == 0.0
    assert climate_at(500, cfg).vision == pytest.approx(0.4)
    assert climate_at(1000, cfg) == climate_at(0, cfg)


def test_seasons_average_out_over_a_year() -> None:
    cfg = ClimateConfig(season_length=400, season_temperature=10, season_growth=0.5)
    year = [climate_at(t, cfg) for t in range(400)]
    assert np.mean([c.temperature for c in year]) == pytest.approx(0, abs=1e-9)
    assert np.mean([c.growth for c in year]) == pytest.approx(1)
    assert max(year, key=lambda c: c.temperature).season == "summer"
    assert min(year, key=lambda c: c.temperature).season == "winter"


def test_overlapping_events_combine() -> None:
    active = [
        ActiveEvent("drought", 0.5, 99),
        ActiveEvent("bloom", 0.25, 99),
        ActiveEvent("heatwave", 0.4, 99),
        ActiveEvent("cold_snap", 0.2, 99),
    ]
    climate = apply_events(Climate(), active)
    assert climate.growth == pytest.approx(0.5 * 2.0)
    assert climate.temperature == pytest.approx(25 * (0.4 - 0.2))


def test_a_scheduled_drought_starts_and_ends_on_time() -> None:
    event = {"kind": "drought", "tick": 5, "duration": 10, "strength": 1.0}
    engine = Engine(_config(events=[event]))
    growth = []
    for _ in range(20):
        engine.step()
        growth.append(engine.climate.growth)
    assert growth == [1.0] * 5 + [0.0] * 10 + [1.0] * 5
    assert [(e["tick"], e["source"]) for e in engine.event_log] == [(5, "scheduled")]


def test_injury_falls_off_with_distance() -> None:
    spec = EventSpec(kind="meteor", strength=1.0, radius=100)
    injury = impact_injury(np.array([0.0, 50.0, 100.0, 300.0]), spec)
    assert injury.tolist() == [1.6, 0.8, 0.0, 0.0]


def test_a_meteor_kills_burns_and_scorches_its_centre_only() -> None:
    engine = Engine(_config())
    before = engine.terrain.biome.copy()
    pop = engine.population
    near = np.hypot(pop.x - 250, pop.y - 250) < 60
    assert near.any()
    victims = set(pop.id[near].tolist())
    engine.trigger(EventSpec(kind="meteor", x=250, y=250, radius=200, strength=1.0))
    engine.step()
    assert not victims & set(engine.population.id.tolist())
    assert engine.deaths_by_cause["damage"] >= len(victims)
    assert engine.world_version == 1
    volcanic = BIOME_KEYS.index("volcanic")
    changed = engine.terrain.biome != before
    assert changed.any()
    assert (engine.terrain.biome[changed] == volcanic).all()
    assert engine.terrain.biome[0, 0] == before[0, 0]
    log = engine.event_log[0]
    assert log["source"] == "manual"
    assert log["effect"]["fatal"] >= len(victims)


def test_migrants_found_new_lineages_and_respect_the_cap() -> None:
    engine = Engine(_config(organisms={"initial_population": 80, "max_population": 100}))
    engine.trigger(EventSpec(kind="migration", count=50, x=250, y=250))
    engine.step()
    assert len(engine.population) <= 100
    arrived = engine.event_log[0]["effect"]["arrived"]
    assert 0 < arrived <= 20
    assert engine.immigrated_total == arrived
    assert np.unique(engine.population.id).size == len(engine.population)
    assert np.unique(engine.population.lineage).size > 80


def test_replaying_the_event_log_reproduces_the_run() -> None:
    first = Engine(_config())
    first.run(30)
    first.trigger(EventSpec(kind="meteor", radius=120))  # centre drawn at random
    first.run(20)
    first.trigger(EventSpec(kind="cold_snap", duration=25))
    first.run(40)
    log = [{k: v for k, v in e.items() if k not in ("source", "effect")} for e in first.event_log]
    replay = Engine(_config(events=log))
    replay.run(90)
    assert replay.state_hash() == first.state_hash()


def test_neural_migrants_bring_their_own_brains() -> None:
    engine = Engine(_config(organisms={"initial_population": 40, "controller": "neural"}))
    engine.trigger(EventSpec(kind="migration", count=10, x=250, y=250))
    engine.run(3)
    assert engine.population.weights.shape[0] == len(engine.population)
