"""The trait genome: registry, expression, founders and mutation operators."""

from __future__ import annotations

import numpy as np

from app.genetics.genome import (
    GENE_COUNT,
    GENE_NAMES,
    express,
    express_matrix,
    found,
    gene_index,
    mutate,
    normalize,
)
from app.simulation.config import FounderTraits, ReproductionConfig
from app.simulation.rng import RandomStreams


def test_registry_matches_founder_traits() -> None:
    assert GENE_COUNT == 11
    assert set(GENE_NAMES) == set(FounderTraits.model_fields)
    assert gene_index("max_speed") == GENE_NAMES.index("max_speed")


def test_expression_round_trips_the_template() -> None:
    traits = FounderTraits()
    row = normalize(traits)[None, :]
    expressed = express_matrix(row)[0]
    expected = np.array([getattr(traits, name) for name in GENE_NAMES])
    assert np.allclose(expressed, expected)


def test_expression_hits_the_bounds() -> None:
    low = express_matrix(np.zeros((1, GENE_COUNT)))[0]
    high = express_matrix(np.ones((1, GENE_COUNT)))[0]
    assert (high > low).all()
    # The 'size' gene ranges over [0.5, 2.0] per the schema.
    assert np.isclose(low[gene_index("size")], 0.5)
    assert np.isclose(high[gene_index("size")], 2.0)


def test_founders_cluster_near_the_template_and_stay_bounded() -> None:
    gen = RandomStreams(3)["founders"]
    genes = found(gen, 2000, FounderTraits(), spread=0.05)
    assert genes.shape == (2000, GENE_COUNT)
    assert genes.min() >= 0.0
    assert genes.max() <= 1.0
    template = normalize(FounderTraits())
    expected = template.copy()
    # Carnivory's template sits on its lower bound, so half the noise is clipped away and the
    # mean of the clipped Gaussian is σ/√(2π) rather than 0.
    expected[gene_index("carnivory")] = 0.05 / np.sqrt(2 * np.pi)
    assert np.allclose(genes.mean(axis=0), expected, atol=0.005)


def test_founding_is_deterministic() -> None:
    a = found(RandomStreams(9)["founders"], 50, FounderTraits(), 0.05)
    b = found(RandomStreams(9)["founders"], 50, FounderTraits(), 0.05)
    assert np.array_equal(a, b)


def test_mutation_changes_about_the_rate_fraction() -> None:
    gen = RandomStreams(4)["mutation"]
    genes = found(RandomStreams(4)["founders"], 4000, FounderTraits(), 0.1)
    config = ReproductionConfig(gene_mutation_rate=0.2, gene_mutation_sigma=0.1)
    child = mutate(genes, gen, config)
    changed = (~np.isclose(child, genes)).mean()
    assert 0.15 < changed < 0.25
    assert child.min() >= 0.0
    assert child.max() <= 1.0


def test_zero_rate_leaves_genes_unchanged() -> None:
    gen = RandomStreams(1)["mutation"]
    genes = found(RandomStreams(1)["founders"], 100, FounderTraits(), 0.1)
    child = mutate(genes, gen, ReproductionConfig(gene_mutation_rate=0.0))
    assert np.array_equal(child, genes)


def test_express_returns_named_arrays() -> None:
    genes = found(RandomStreams(2)["founders"], 5, FounderTraits(), 0.05)
    phenotype = express(genes)
    assert set(phenotype) == set(GENE_NAMES)
    assert phenotype["max_speed"].shape == (5,)
