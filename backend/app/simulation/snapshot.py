"""Exact, versioned snapshots of a running engine.

A snapshot is one ``.npz`` archive: every numeric array of the live state plus one JSON header
(stored as UTF-8 bytes) with the configuration, the counters, the state of every random stream
and the logs. Restoring it and continuing gives the same state hash as never having stopped,
which is what makes rewinding and branching trustworthy.

Safety: archives are read with ``allow_pickle=False``, so loading one can never run code. The
format, the engine version, the presence and the shape of every array are checked before
anything is used, and a declared uncompressed size above :data:`MAX_BYTES` is refused (a small
zip can otherwise expand to exhaust memory).
"""

from __future__ import annotations

import io
import json
import zipfile
from dataclasses import asdict
from typing import TYPE_CHECKING

import numpy as np

from app.environment.climate import climate_at
from app.environment.events import ActiveEvent, apply_events
from app.environment.terrain import BIOME_KEYS
from app.organisms.population import POPULATION_FIELDS
from app.simulation.config import EventSpec, SimulationConfig
from app.version import ENGINE_VERSION

if TYPE_CHECKING:
    from app.simulation.engine import Engine

FORMAT = "genesis-snapshot"
FORMAT_VERSION = 1
MAX_BYTES = 512 * 1024 * 1024

_COUNTERS = (
    "tick",
    "born_total",
    "dead_total",
    "lifetime_total",
    "blocked_total",
    "immigrated_total",
)


class SnapshotError(ValueError):
    """The bytes are not a snapshot this engine can restore."""


def save(engine: Engine, compress: bool = False) -> bytes:
    """Serialize the complete state of an engine."""
    pop = engine.population
    header = {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "engine_version": ENGINE_VERSION,
        "config": engine.config.model_dump(mode="json"),
        "counters": {name: getattr(engine, name) for name in _COUNTERS},
        "next_id": pop.next_id,
        "deaths_by_cause": engine.deaths_by_cause,
        "random_streams": engine.streams.state(),
        "world_version": engine.world_version,
        "active_events": [asdict(event) for event in engine.active_events],
        "queued_events": [[spec.model_dump(), source] for spec, source in engine.queued_events],
        "event_log": engine.event_log,
        "history": engine.history,
        "species": engine.species.state(),
    }
    arrays = {f"pop_{name}": getattr(pop, name) for name in POPULATION_FIELDS}
    arrays |= {"pop_genes": pop.genes, "pop_weights": pop.weights}
    arrays |= {f"acquired_{name}": array for name, array in pop.acquired.items()}
    arrays |= {"food_x": engine.food.x, "food_y": engine.food.y}
    arrays |= {
        "terrain_biome": engine.terrain.biome,
        "terrain_temperature": engine.terrain.temperature,
    }
    arrays |= {f"lineage_{name}": column for name, column in engine.lineage.state().items()}
    arrays["header"] = np.frombuffer(json.dumps(header).encode(), dtype=np.uint8)
    buffer = io.BytesIO()
    (np.savez_compressed if compress else np.savez)(buffer, **arrays)
    return buffer.getvalue()


def read_header(data: bytes) -> dict:
    """The validated JSON header, without restoring the engine."""
    return _open(data)[0]


def load(data: bytes) -> Engine:
    """Rebuild an engine that continues exactly where the snapshot was taken."""
    from app.simulation.engine import Engine

    header, arrays = _open(data)
    try:
        engine = Engine(SimulationConfig.model_validate(header["config"]))
        _restore_population(engine, header, arrays)
        _restore_world(engine, header, arrays)
        engine.lineage.restore(_group(arrays, "lineage_"))
        engine.species.restore(header["species"])
        for name in _COUNTERS:
            setattr(engine, name, int(header["counters"][name]))
        engine.deaths_by_cause = {k: int(v) for k, v in header["deaths_by_cause"].items()}
        engine.event_log = header["event_log"]
        engine.history = header["history"]
        engine.streams.restore(header["random_streams"])
    except (KeyError, TypeError, IndexError, ValueError) as exc:
        raise SnapshotError(f"inconsistent snapshot: {exc}") from exc
    return engine


# -- internals ---------------------------------------------------------------
def _open(data: bytes) -> tuple[dict, dict[str, np.ndarray]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(info.file_size for info in archive.infolist()) > MAX_BYTES:
                raise SnapshotError("snapshot is too large")
        with np.load(io.BytesIO(data), allow_pickle=False) as archive:
            arrays = {name: archive[name] for name in archive.files}
        header = json.loads(arrays.pop("header").tobytes())
    except SnapshotError:
        raise
    except (zipfile.BadZipFile, KeyError, ValueError, OSError, EOFError) as exc:
        raise SnapshotError("not a GENESIS snapshot") from exc
    if not isinstance(header, dict) or header.get("format") != FORMAT:
        raise SnapshotError("not a GENESIS snapshot")
    if header.get("format_version") != FORMAT_VERSION:
        raise SnapshotError(f"unsupported snapshot format {header.get('format_version')!r}")
    if header.get("engine_version") != ENGINE_VERSION:
        raise SnapshotError(
            f"made by engine {header.get('engine_version')!r}; this is {ENGINE_VERSION}, whose "
            "rules differ, so the run could not continue faithfully"
        )
    return header, arrays


def _group(arrays: dict[str, np.ndarray], prefix: str) -> dict[str, np.ndarray]:
    return {k.removeprefix(prefix): v for k, v in arrays.items() if k.startswith(prefix)}


def _restore_population(engine: Engine, header: dict, arrays: dict[str, np.ndarray]) -> None:
    pop, saved = engine.population, _group(arrays, "pop_")
    n = saved["id"].shape[0]
    if n > engine.config.organisms.max_population:
        raise SnapshotError("more organisms than the population cap allows")
    expected = dict.fromkeys(POPULATION_FIELDS, (n,))
    expected |= {"genes": (n, pop.genes.shape[1]), "weights": (n, pop.weights.shape[1])}
    for name, shape in expected.items():
        if saved[name].shape != shape or not np.isfinite(saved[name]).all():
            raise SnapshotError(f"bad organism data in {name!r}")
        setattr(pop, name, saved[name].astype(getattr(pop, name).dtype))
    # What organisms acquired in life: the fresh engine knows which arrays its controller
    # keeps and how wide they are; the snapshot must hold exactly those.
    acquired = _group(arrays, "acquired_")
    if set(acquired) != set(pop.acquired):
        raise SnapshotError("acquired state does not match the controller")
    for name, blank in pop.acquired.items():
        array = acquired[name]
        if array.shape != (n, *blank.shape[1:]) or array.dtype.kind != blank.dtype.kind:
            raise SnapshotError(f"bad acquired data in {name!r}")
        if array.dtype.kind == "f" and not np.isfinite(array).all():
            raise SnapshotError(f"bad acquired data in {name!r}")
        pop.acquired[name] = array.astype(blank.dtype)
    pop.next_id = int(header["next_id"])
    pop.refresh_phenotype()


def _restore_world(engine: Engine, header: dict, arrays: dict[str, np.ndarray]) -> None:
    biome, temperature = arrays["terrain_biome"], arrays["terrain_temperature"]
    if biome.shape != engine.terrain.biome.shape or temperature.shape != biome.shape:
        raise SnapshotError("terrain does not match the configuration")
    if biome.min() < 0 or biome.max() >= len(BIOME_KEYS):
        raise SnapshotError("unknown biome in the terrain")
    engine.terrain = engine.terrain.with_fields(biome, temperature)
    engine.food.set_terrain(engine.terrain)
    if arrays["food_x"].shape != arrays["food_y"].shape:
        raise SnapshotError("bad food data")
    engine.food.x, engine.food.y = arrays["food_x"], arrays["food_y"]
    engine.world_version = int(header["world_version"])
    engine.active_events = [ActiveEvent(**event) for event in header["active_events"]]
    engine.queued_events = [
        (EventSpec.model_validate(spec), str(source)) for spec, source in header["queued_events"]
    ]
    base = climate_at(max(0, int(header["counters"]["tick"]) - 1), engine.config.climate)
    engine.climate = apply_events(base, engine.active_events)
