"""Snapshots: exact continuation, and refusal of anything damaged or foreign."""

from __future__ import annotations

import io
import json

import numpy as np
import pytest

from app.simulation import snapshot
from app.simulation.config import EventSpec, SimulationConfig
from app.simulation.engine import Engine


def _engine(controller: str = "rule") -> Engine:
    return Engine(
        SimulationConfig.model_validate(
            {
                "seed": 21,
                "world": {"width": 450, "height": 450, "obstacle_count": 3},
                "resources": {"initial_food": 220, "max_food": 450, "regen_rate": 5.0},
                "organisms": {
                    "initial_population": 60,
                    "max_population": 300,
                    "controller": controller,
                },
                "predation": {"enabled": True, "initial_hunters": 6},
                "climate": {"day_length": 90, "season_length": 300},
                "events": [{"kind": "drought", "tick": 60, "duration": 80}],
            }
        )
    )


@pytest.mark.parametrize("controller", ["rule", "neural"])
def test_continuing_from_a_snapshot_equals_never_stopping(controller: str) -> None:
    original = _engine(controller)
    original.run(100)  # inside the drought
    original.trigger(EventSpec(kind="meteor", radius=90))  # still queued when saved
    restored = snapshot.load(snapshot.save(original, compress=True))
    assert restored.state_hash() == original.state_hash()
    original.run(100)
    restored.run(100)
    assert restored.state_hash() == original.state_hash()
    assert restored.history == original.history
    assert restored.event_log == original.event_log
    assert restored.species.state() == original.species.state()
    assert restored.world_version == original.world_version == 1
    np.testing.assert_array_equal(restored.terrain.biome, original.terrain.biome)
    np.testing.assert_array_equal(
        restored.lineage.column("children"), original.lineage.column("children")
    )


def test_saving_does_not_disturb_the_run() -> None:
    watched, untouched = _engine(), _engine()
    for _ in range(4):
        watched.run(20)
        snapshot.save(watched)
    untouched.run(80)
    assert watched.state_hash() == untouched.state_hash()


def test_an_extinct_world_can_be_saved() -> None:
    engine = _engine()
    engine.population.keep(np.zeros(len(engine.population), dtype=bool))
    engine.step()
    restored = snapshot.load(snapshot.save(engine))
    assert len(restored.population) == 0


def _repack(data: bytes, change) -> bytes:
    with np.load(io.BytesIO(data)) as archive:
        arrays = {name: archive[name] for name in archive.files}
    header = json.loads(arrays["header"].tobytes())
    change(header, arrays)
    arrays["header"] = np.frombuffer(json.dumps(header).encode(), dtype=np.uint8)
    buffer = io.BytesIO()
    np.savez(buffer, **arrays)
    return buffer.getvalue()


def _bad_shape(header, arrays):
    arrays["pop_energy"] = arrays["pop_energy"][:-1]


def _not_finite(header, arrays):
    arrays["pop_x"] = np.full_like(arrays["pop_x"], np.nan)


def _bad_biome(header, arrays):
    arrays["terrain_biome"] = np.full_like(arrays["terrain_biome"], 99)


def _missing(header, arrays):
    del arrays["food_x"]


@pytest.mark.parametrize(
    "change",
    [
        lambda h, a: h.update(format="zip-of-cats"),
        lambda h, a: h.update(format_version=99),
        lambda h, a: h.update(engine_version="0.0.1"),
        lambda h, a: h["config"].update(surprise=1),
        lambda h, a: h.pop("species"),
        _bad_shape,
        _not_finite,
        _bad_biome,
        _missing,
    ],
)
def test_damaged_snapshots_are_refused(change) -> None:
    data = _repack(snapshot.save(_engine()), change)
    with pytest.raises(snapshot.SnapshotError):
        snapshot.load(data)


def test_random_bytes_and_pickles_are_refused() -> None:
    with pytest.raises(snapshot.SnapshotError):
        snapshot.load(b"definitely not a zip")
    buffer = io.BytesIO()
    np.savez(buffer, header=np.array([{"format": "genesis-snapshot"}], dtype=object))
    with pytest.raises(snapshot.SnapshotError):
        snapshot.load(buffer.getvalue())


def test_oversized_archives_are_refused_before_unpacking(monkeypatch) -> None:
    monkeypatch.setattr(snapshot, "MAX_BYTES", 1000)
    with pytest.raises(snapshot.SnapshotError, match="too large"):
        snapshot.load(snapshot.save(_engine()))
