"""A run's past, shaped for charts: metric series and the species tree."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from app.genetics.genome import GENES, gene_index

if TYPE_CHECKING:
    from app.simulation.engine import Engine

SERIES = (
    "population",
    "hunters",
    "food",
    "births",
    "deaths",
    "species",
    "lineages",
    "mean_energy",
    "mean_generation",
    "gene_variance",
    "mean_pairwise_distance",
    "memories",
    "marked_share",
)


def metric_series(history: list[dict], points: int) -> dict[str, list]:
    """Metric samples as columns, evenly thinned to about ``points`` rows.

    Rows are picked, never averaged, so every value is one the engine really recorded. The first
    and the latest sample are always included.
    """
    if len(history) > points:
        rows = np.unique(np.linspace(0, len(history) - 1, points).round().astype(int))
        history = [history[i] for i in rows]
    columns: dict[str, list] = {"tick": [row["tick"] for row in history]}
    for name in SERIES:
        columns[name] = [round(row[name], 4) for row in history]
    for trait in history[0]["trait_means"]:
        columns[f"trait_{trait}"] = [round(row["trait_means"][trait], 4) for row in history]
    return columns


def species_tree(engine: Engine, limit: int = 80) -> list[dict]:
    """The most populous species that ever lived, plus every ancestor that links them.

    ``peak`` decides which species are kept; ancestors are added so the tree stays connected.
    """
    species = engine.species.species
    keep = {s.id for s in sorted(species, key=lambda s: (-s.peak, s.id))[:limit]}
    for wanted in list(keep):
        parent = species[wanted].parent
        while parent >= 0 and parent not in keep:
            keep.add(parent)
            parent = species[parent].parent
    return [
        {
            "id": s.id,
            "name": s.name,
            "parent": s.parent if s.parent >= 0 else None,
            "born": s.born,
            "extinct": s.extinct,
            "peak": s.peak,
            "population": s.population,
            "history": [list(point) for point in s.history],
            "traits": _traits(s.centroid),
        }
        for s in species
        if s.id in keep
    ]


def _traits(centroid: list[float]) -> dict[str, float]:
    """The mean genome in real units. Pigment is neutral and not part of the centroid."""
    compared = [gene for i, gene in enumerate(GENES) if i != gene_index("pigment")]
    return {
        gene.name: round(gene.lo + value * (gene.hi - gene.lo), 3)
        for gene, value in zip(compared, centroid, strict=True)
    }
