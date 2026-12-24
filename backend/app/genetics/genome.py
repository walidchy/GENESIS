"""The trait genome: a fixed vector of genes in ``[0, 1]`` that expresses to a phenotype.

A genome is a row of normalized genes, one per heritable trait, each in ``[0, 1]``. The gene
registry and its real-world ranges are read directly from :class:`FounderTraits` in the
configuration, so the genes and their bounds never drift from the schema. Expression is the
affine map ``value = lo + gene · (hi − lo)``; mutation and founding both happen in normalized
space and stay inside ``[0, 1]``, so no trait can ever leave its valid range.

Two mutation operators act on a gene when it is inherited (roadmap: Gaussian and reset):
a Gaussian step ``gene += N(0, σ)`` for small drift, or — a fraction ``reset_prob`` of the
time — a fresh uniform draw for occasional large jumps. Every draw comes from the ``mutation``
or ``founders`` stream, so inheritance is reproducible.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from app.simulation.config import FounderTraits, ReproductionConfig

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class GeneSpec:
    name: str
    lo: float
    hi: float


def _bounds(field: object) -> tuple[float, float]:
    lo = hi = None
    for meta in getattr(field, "metadata", []):
        lo = getattr(meta, "ge", getattr(meta, "gt", None)) if lo is None else lo
        hi = getattr(meta, "le", getattr(meta, "lt", None)) if hi is None else hi
    if lo is None or hi is None:
        raise ValueError("every trait gene needs explicit bounds")
    return float(lo), float(hi)


GENES: tuple[GeneSpec, ...] = tuple(
    GeneSpec(name, *_bounds(field)) for name, field in FounderTraits.model_fields.items()
)
GENE_NAMES: tuple[str, ...] = tuple(g.name for g in GENES)
GENE_COUNT = len(GENES)
_LO = np.array([g.lo for g in GENES], dtype=np.float64)
_HI = np.array([g.hi for g in GENES], dtype=np.float64)
_SPAN = _HI - _LO


def gene_index(name: str) -> int:
    return GENE_NAMES.index(name)


def normalize(traits: FounderTraits) -> FloatArray:
    """A phenotype template → its normalized gene row in ``[0, 1]``."""
    raw = np.array([getattr(traits, g.name) for g in GENES], dtype=np.float64)
    return np.clip((raw - _LO) / _SPAN, 0.0, 1.0)


def express(genes: FloatArray) -> dict[str, FloatArray]:
    """Expand a gene matrix ``(N, G)`` into named phenotype arrays, each ``(N,)``."""
    values = _LO + np.asarray(genes, dtype=np.float64) * _SPAN
    return {name: values[:, i] for i, name in enumerate(GENE_NAMES)}


def express_matrix(genes: FloatArray) -> FloatArray:
    """The full phenotype matrix ``(N, G)`` in real units."""
    return _LO + np.asarray(genes, dtype=np.float64) * _SPAN


def found(
    gen: np.random.Generator, count: int, traits: FounderTraits, spread: float
) -> FloatArray:
    """Found ``count`` genomes scattered around a template by Gaussian noise of width ``spread``."""
    template = normalize(traits)
    if count == 0:
        return np.empty((0, GENE_COUNT), dtype=np.float64)
    noise = gen.normal(0.0, spread, size=(count, GENE_COUNT))
    return np.clip(template[None, :] + noise, 0.0, 1.0)


def mutate(genes: FloatArray, gen: np.random.Generator, config: ReproductionConfig) -> FloatArray:
    """Return a mutated copy of a gene matrix ``(N, G)`` using the two operators."""
    genes = np.array(genes, dtype=np.float64, copy=True)
    if genes.size == 0:
        return genes
    hit = gen.random(genes.shape) < config.gene_mutation_rate
    reset = hit & (gen.random(genes.shape) < config.gene_reset_prob)
    step = hit & ~reset
    genes[step] += gen.normal(0.0, config.gene_mutation_sigma, size=genes.shape)[step]
    genes[reset] = gen.random(genes.shape)[reset]
    return np.clip(genes, 0.0, 1.0)
