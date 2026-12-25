"""The population structure of arrays: construction, birth, death and derived quantities."""

from __future__ import annotations

import numpy as np

from app.genetics.genome import GENE_COUNT, found, gene_index
from app.organisms.population import BASE_RADIUS, Population
from app.simulation.config import FounderTraits
from app.simulation.rng import RandomStreams


def _initial(n: int = 20) -> Population:
    gen = RandomStreams(11)["founders"]
    genes = found(gen, n, FounderTraits(), 0.05)
    x = np.linspace(10, 990, n)
    y = np.full(n, 500.0)
    heading = np.zeros(n)
    energy = np.full(n, 50.0)
    return Population.initial(genes, x, y, heading, energy)


def test_initial_population_state() -> None:
    pop = _initial(20)
    assert len(pop) == 20
    assert pop.genes.shape == (20, GENE_COUNT)
    assert (pop.generation == 0).all()
    assert (pop.parent == -1).all()
    assert (pop.health == 1.0).all()
    assert len(set(pop.id.tolist())) == 20  # unique ids


def test_capacity_scales_with_size_squared() -> None:
    pop = _initial(5)
    capacity = pop.capacity(100.0)
    assert np.allclose(capacity, 100.0 * pop.size**2)
    assert np.allclose(pop.radius, BASE_RADIUS * pop.size)


def test_death_keeps_the_masked_subset() -> None:
    pop = _initial(10)
    original_ids = pop.id.copy()
    alive = np.ones(10, dtype=bool)
    alive[[2, 5, 7]] = False
    pop.keep(alive)
    assert len(pop) == 7
    assert set(pop.id.tolist()) == set(original_ids[alive].tolist())
    assert pop.genes.shape == (7, GENE_COUNT)


def test_birth_appends_columns_and_allocates_ids() -> None:
    pop = _initial(10)
    gen = RandomStreams(3)["founders"]
    child_genes = found(gen, 4, FounderTraits(), 0.05)
    ids = pop.allocate_ids(4)
    columns = {
        "id": ids,
        "lineage": pop.lineage[:4],
        "generation": np.ones(4, dtype=np.int64),
        "parent": pop.id[:4],
        "species": np.zeros(4, dtype=np.int64),
        "birth_tick": np.full(4, 50, dtype=np.int64),
        "x": np.full(4, 100.0),
        "y": np.full(4, 100.0),
        "heading": np.zeros(4),
        "speed": np.zeros(4),
        "energy": np.full(4, 20.0),
        "health": np.ones(4),
        "age": np.zeros(4),
        "handling": np.zeros(4),
        "repro_timer": np.zeros(4),
    }
    pop.append(columns, child_genes, np.empty((4, 0)))
    assert len(pop) == 14
    assert (pop.generation[-4:] == 1).all()
    assert len(set(pop.id.tolist())) == 14  # ids stay unique after birth


def test_phenotype_reflects_the_genome() -> None:
    pop = _initial(8)
    # Force a known 'size' gene value and confirm expression follows.
    pop.genes[:, gene_index("size")] = 1.0
    pop.refresh_phenotype()
    assert np.allclose(pop.size, 2.0)  # size gene maxes at 2.0
