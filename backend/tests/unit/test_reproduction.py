"""Reproduction: eligibility, inheritance, energy cost, cooldown and the population cap."""

from __future__ import annotations

import numpy as np

from app.evolution.reproduction import eligible, maturity_ticks, reproduce
from app.genetics.genome import found
from app.organisms.population import Population
from app.simulation.config import FounderTraits, SimulationConfig
from app.simulation.geometry import Geometry
from app.simulation.rng import RandomStreams


def _pop(n: int, energy: float, age: float) -> Population:
    genes = found(RandomStreams(1)["founders"], n, FounderTraits(), 0.0)
    z = np.zeros(n)
    pop = Population.initial(genes, z + 500, z + 500, z, np.full(n, energy))
    pop.age = np.full(n, age, dtype=np.float64)
    pop.weights = np.empty((n, 0))
    return pop


def _config(**org) -> SimulationConfig:
    return SimulationConfig(organisms=org)


def test_eligibility_needs_maturity_energy_and_cooldown() -> None:
    config = _config(maturity_age=100)
    young = _pop(1, energy=90.0, age=10.0)  # not mature
    assert not eligible(young, config)[0]
    hungry = _pop(1, energy=5.0, age=500.0)  # not enough energy
    assert not eligible(hungry, config)[0]
    ready = _pop(1, energy=90.0, age=500.0)
    assert eligible(ready, config)[0]
    ready.repro_timer[0] = 50.0  # on cooldown
    assert not eligible(ready, config)[0]


def test_offspring_inherits_pays_and_waits() -> None:
    config = _config(maturity_age=100, max_population=1000)
    pop = _pop(10, energy=90.0, age=500.0)
    geometry = Geometry(1000, 1000, wrap=False)
    born, blocked = reproduce(pop, config, RandomStreams(4), geometry, tick=200)
    assert born == 10
    assert blocked == 0
    assert len(pop) == 20
    assert (pop.generation[-10:] == 1).all()
    assert (pop.birth_tick[-10:] == 200).all()
    # Parents spent energy and went on cooldown.
    assert (pop.energy[:10] < 90.0).all()
    assert (pop.repro_timer[:10] > 0).all()
    # Children carry the transferred energy and full health.
    assert (pop.energy[-10:] > 0).all()
    assert (pop.health[-10:] == 1.0).all()


def test_population_cap_blocks_but_never_culls() -> None:
    config = _config(maturity_age=100, max_population=12, initial_population=10)
    pop = _pop(10, energy=90.0, age=500.0)
    born, blocked = reproduce(pop, config, RandomStreams(4), Geometry(1000, 1000, False), tick=0)
    assert born == 2  # only room for two
    assert blocked == 8
    assert len(pop) == 12  # nobody removed


def test_maturity_scales_with_efficiency() -> None:
    config = _config(maturity_age=100)
    pop = _pop(2, energy=50.0, age=0.0)
    from app.genetics.genome import gene_index, normalize

    pop.genes[0, gene_index("metabolic_efficiency")] = normalize(
        FounderTraits(metabolic_efficiency=0.0)
    )[gene_index("metabolic_efficiency")]
    pop.genes[1, gene_index("metabolic_efficiency")] = normalize(
        FounderTraits(metabolic_efficiency=1.0)
    )[gene_index("metabolic_efficiency")]
    pop.refresh_phenotype()
    ticks = maturity_ticks(pop, config)
    assert ticks[1] > ticks[0]  # frugal organism matures later


def test_reproduction_is_deterministic() -> None:
    config = _config(maturity_age=100, max_population=1000)
    geometry = Geometry(1000, 1000, wrap=False)
    a = _pop(10, 90.0, 500.0)
    b = _pop(10, 90.0, 500.0)
    reproduce(a, config, RandomStreams(9), geometry, tick=5)
    reproduce(b, config, RandomStreams(9), geometry, tick=5)
    assert np.array_equal(a.genes, b.genes)
    assert np.array_equal(a.x, b.x)
