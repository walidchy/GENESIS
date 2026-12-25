"""Ancestry records and simulated species."""

from __future__ import annotations

import numpy as np

from app.evolution.lineage import ALIVE, LineageRegistry
from app.evolution.species import HISTORY_LIMIT, SpeciesTracker, species_name
from app.genetics.genome import GENE_COUNT, gene_index
from app.organisms.population import Population
from app.simulation.config import SimulationConfig, SpeciesConfig
from app.simulation.engine import DEATH_CAUSES, Engine


def _pop(genes: np.ndarray) -> Population:
    n = genes.shape[0]
    zeros = np.zeros(n)
    return Population.initial(genes, zeros + 5, zeros + 5, zeros, zeros + 50)


def _engine(**overrides) -> Engine:
    base = {
        "seed": 3,
        "world": {"width": 450, "height": 450, "obstacle_count": 2},
        "resources": {"initial_food": 250, "max_food": 500, "regen_rate": 6.0},
        "organisms": {"initial_population": 60, "max_population": 400},
    }
    return Engine(SimulationConfig.model_validate(base | overrides))


def test_registry_agrees_with_the_run_it_recorded() -> None:
    engine = _engine()
    engine.run(320)
    registry, pop = engine.lineage, engine.population
    assert engine.born_total > 0
    assert registry.count == 60 + engine.born_total
    alive = np.flatnonzero(registry.column("death") == ALIVE)
    assert alive.tolist() == sorted(pop.id.tolist())
    causes = np.bincount(registry.column("cause")[registry.column("death") != ALIVE], minlength=4)
    assert dict(zip(DEATH_CAUSES, causes.tolist(), strict=True)) == engine.deaths_by_cause
    assert registry.column("children").sum() == engine.born_total


def test_ancestors_lead_back_to_the_founder() -> None:
    engine = _engine()
    engine.run(320)
    registry = engine.lineage
    deepest = int(registry.column("generation").argmax())
    row = registry.describe(deepest)
    chain = registry.ancestors(deepest)
    assert len(chain) == row["generation"] >= 1
    assert chain[-1] == row["founder"]
    assert deepest in registry.children_of(chain[0]).tolist()


def test_registry_survives_a_state_round_trip() -> None:
    engine = _engine()
    engine.run(200)
    copy = LineageRegistry()
    copy.restore(engine.lineage.state())
    for name, column in engine.lineage.state().items():
        np.testing.assert_array_equal(copy.column(name), column)


def test_one_cluster_is_one_species_and_a_split_makes_a_child() -> None:
    genes = np.full((40, GENE_COUNT), 0.4)
    pop, tracker = _pop(genes), SpeciesTracker(SpeciesConfig(threshold=0.4, min_members=5))
    tracker.update(pop, 0)
    assert [s.id for s in tracker.living] == [0]
    assert tracker.species[0].parent == -1

    pop.genes[:10, 0] = 1.0  # ten organisms drift far away together
    tracker.update(pop, 50)
    assert len(tracker.living) == 2
    assert tracker.species[1].parent == 0
    assert tracker.species[1].born == 50
    assert (pop.species[:10] == 1).all()
    assert (pop.species[10:] == 0).all()

    pop.keep(pop.species == 1)
    tracker.update(pop, 100)
    assert tracker.species[0].extinct == 100
    assert tracker.species[1].extinct is None


def test_a_few_odd_mutants_are_not_a_species() -> None:
    pop = _pop(np.full((40, GENE_COUNT), 0.4))
    tracker = SpeciesTracker(SpeciesConfig(threshold=0.4, min_members=5))
    tracker.update(pop, 0)
    pop.genes[:4, 0] = 1.0
    tracker.update(pop, 50)
    assert len(tracker.species) == 1


def test_the_neutral_pigment_never_splits_a_species() -> None:
    pop = _pop(np.full((40, GENE_COUNT), 0.4))
    tracker = SpeciesTracker(SpeciesConfig(threshold=0.3, min_members=5))
    tracker.update(pop, 0)
    pop.genes[:20, gene_index("pigment")] = 1.0
    tracker.update(pop, 50)
    assert len(tracker.species) == 1


def test_grazers_and_hunters_start_as_separate_species() -> None:
    engine = _engine(predation={"enabled": True, "initial_hunters": 10})
    assert len(engine.species.living) == 2
    assert engine.latest["species"] == 2


def test_history_is_thinned_and_names_are_distinct() -> None:
    pop, tracker = _pop(np.full((10, GENE_COUNT), 0.4)), SpeciesTracker(SpeciesConfig())
    for tick in range(HISTORY_LIMIT + 5):
        tracker.update(pop, tick)
    assert len(tracker.species[0].history) <= HISTORY_LIMIT
    assert len({species_name(i) for i in range(300)}) > 295


def test_species_never_influence_the_simulation() -> None:
    coarse, fine = _engine(species={"threshold": 3.0}), _engine(species={"threshold": 0.1})
    coarse.run(150)
    fine.run(150)
    assert coarse.state_hash() == fine.state_hash()
