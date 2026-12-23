"""Named, independent random number streams.

Why several streams? If every subsystem drew from one generator, adding a single random draw
in (say) mutation would shift every later random number used by food regeneration, and two
otherwise identical experiments would diverge for an unrelated reason. Instead, one
``numpy.random.SeedSequence(seed)`` spawns one child sequence per subsystem, and each child
seeds its own PCG64 generator.

``SeedSequence.spawn`` derives child *i* from ``(entropy, spawn_key=(i,))``: the seed of a
stream depends only on its position in :data:`STREAM_NAMES`. New streams must therefore be
**appended**, never inserted, to keep old experiments reproducible.
"""

from __future__ import annotations

from typing import Any

import numpy as np

STREAM_NAMES: tuple[str, ...] = (
    "world",  # terrain noise, obstacle placement
    "resources",  # food spawning
    "founders",  # initial organisms
    "mutation",  # genome and weight mutation
    "conflicts",  # tie-breaking priorities in contested interactions
    "controllers",  # stochastic controllers (random, rule-based wandering)
    "reproduction",  # offspring placement, selection under population cap
    "events",  # stochastic environmental events
    "learning",  # exploration in lifetime learning
    "analytics",  # sampling for diversity metrics (never affects the simulation)
    "predation",  # attack outcomes
)


class RandomStreams:
    """A fixed set of named ``numpy.random.Generator`` objects derived from one seed."""

    def __init__(self, seed: int, names: tuple[str, ...] = STREAM_NAMES) -> None:
        if seed < 0:
            raise ValueError("seed must be non-negative")
        self.seed = int(seed)
        self.names = names
        children = np.random.SeedSequence(self.seed).spawn(len(names))
        self._generators: dict[str, np.random.Generator] = {
            name: np.random.Generator(np.random.PCG64(child))
            for name, child in zip(names, children, strict=True)
        }

    def __getitem__(self, name: str) -> np.random.Generator:
        try:
            return self._generators[name]
        except KeyError as exc:  # pragma: no cover - programming error
            raise KeyError(f"unknown random stream {name!r}") from exc

    def state(self) -> dict[str, Any]:
        """Bit-generator states (JSON-serialisable; integers may exceed 64 bits)."""
        return {name: gen.bit_generator.state for name, gen in self._generators.items()}

    def restore(self, state: dict[str, Any]) -> None:
        """Restore states captured by :meth:`state` (snapshot loading)."""
        missing = set(self._generators) - set(state)
        if missing:
            raise ValueError(f"snapshot lacks random streams: {sorted(missing)}")
        for name, gen in self._generators.items():
            gen.bit_generator.state = state[name]
