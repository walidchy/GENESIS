"""Asexual reproduction with mutation — the engine's one source of new organisms.

An organism reproduces when it is **mature**, **off cooldown**, and holds energy above its
``reproduction_threshold`` fraction of capacity. Reproduction is costly: the parent hands a
fraction (``offspring_investment``) of its energy to the child and loses a further
``reproduction_overhead`` of that amount in the act, then waits ``cooldown`` ticks. The child
inherits the parent's genome and neural weights, each mutated, starts at generation + 1 near
the parent, and begins life with the transferred energy.

Selection is **indirect**: nothing scores fitness. Organisms that happen to forage well have
more energy, so they reproduce more, and their (mutated) genes spread. The population cap only
blocks new births — it never culls — and blocked attempts are counted, not silently dropped.

Maturity and digestion both scale with ``1 + metabolic_efficiency``: a frugal metabolism saves
energy but matures and digests more slowly, so no single gene is a free win.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.genetics.genome import mutate
from app.neural.network import mutate_weights
from app.organisms.population import Population
from app.simulation.config import SimulationConfig
from app.simulation.geometry import Geometry
from app.simulation.rng import RandomStreams

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]


def maturity_ticks(pop: Population, config: SimulationConfig) -> FloatArray:
    """Age each organism must reach before reproducing, scaled by its metabolic efficiency."""
    return config.organisms.maturity_age * (1.0 + pop.phenotype["metabolic_efficiency"])


def eligible(pop: Population, config: SimulationConfig) -> BoolArray:
    """Mask of organisms ready to reproduce this tick."""
    capacity = pop.capacity(config.organisms.metabolism.energy_capacity)
    threshold = pop.phenotype["reproduction_threshold"] * capacity
    return (
        (pop.age >= maturity_ticks(pop, config))
        & (pop.repro_timer <= 0.0)
        & (pop.energy >= threshold)
    )


def reproduce(
    pop: Population, config: SimulationConfig, streams: RandomStreams, geometry: Geometry, tick: int
) -> tuple[int, int]:
    """Run one reproduction phase in place. Returns ``(born, blocked_by_cap)``."""
    ready = np.flatnonzero(eligible(pop, config))
    if ready.size == 0:
        return 0, 0

    room = config.organisms.max_population - len(pop)
    blocked = 0
    if ready.size > room:
        blocked = ready.size - max(room, 0)
        if room <= 0:
            return 0, blocked
        # Fair choice of which eligible parents breed under the cap.
        chosen = streams["reproduction"].permutation(ready.size)[:room]
        ready = ready[np.sort(chosen)]

    repro = config.organisms.reproduction
    parent_energy = pop.energy[ready]
    gift = pop.phenotype["offspring_investment"][ready] * parent_energy
    pop.energy[ready] = parent_energy - gift * (1.0 + repro.reproduction_overhead)
    pop.repro_timer[ready] = repro.cooldown

    child_genes = mutate(pop.genes[ready], streams["mutation"], repro)
    child_weights = mutate_weights(
        pop.weights[ready],
        streams["mutation"],
        repro.weight_mutation_rate,
        repro.weight_mutation_sigma,
    )

    offset = streams["reproduction"].normal(0.0, 6.0, size=(ready.size, 2))
    raw_x = pop.x[ready] + offset[:, 0]
    raw_y = pop.y[ready] + offset[:, 1]
    if geometry.wrap:
        cx, cy = raw_x % geometry.width, raw_y % geometry.height
    else:
        cx = np.clip(raw_x, 0, geometry.width)
        cy = np.clip(raw_y, 0, geometry.height)
    heading = streams["reproduction"].uniform(-np.pi, np.pi, ready.size)

    columns = {
        "id": pop.allocate_ids(ready.size),
        "lineage": pop.lineage[ready],
        "generation": pop.generation[ready] + 1,
        "parent": pop.id[ready],
        "species": pop.species[ready],
        "birth_tick": np.full(ready.size, tick, dtype=np.int64),
        "x": cx,
        "y": cy,
        "heading": heading,
        "speed": np.zeros(ready.size),
        "energy": gift,
        "health": np.ones(ready.size),
        "age": np.zeros(ready.size),
        "handling": np.zeros(ready.size),
        "repro_timer": np.full(ready.size, repro.cooldown, dtype=np.float64),
    }
    pop.append(columns, child_genes, child_weights)
    return ready.size, blocked
