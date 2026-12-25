"""Predation: hunters strike grazers, and diet is a heritable trade-off.

Diet is one continuous gene, ``carnivory`` in ``[0, 1]``. There is no predator *class* in the
code, only a threshold on that gene:

* the energy an organism extracts from plants falls with carnivory (:func:`plant_yield`),
* the energy it extracts from prey rises with it (:func:`meat_yield`),
* only organisms at or above ``hunter_threshold`` strike others.

In between lies a fitness valley: a half-carnivore digests plants poorly and prey poorly. A
lineage can still cross it, through a large (reset) mutation or drift, so hunters can appear in
a world founded by grazers. Nothing forces that to happen.

A strike succeeds with probability ``strike_success · size_hunter / size_prey`` (clipped to
5-95 %), costs energy whether or not it lands, and is followed by digestion, which caps how fast
one hunter can kill (the saturating "type II" response of Holling, 1959). Hunters never strike
other hunters.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.organisms.population import Population
from app.simulation.config import PredationConfig
from app.simulation.geometry import Geometry
from app.simulation.spatial import NeighbourIndex, first_per_query

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]
BoolArray = NDArray[np.bool_]

GRAB_DISTANCE = 1.5  # gap between two bodies (u) that still counts as contact
MIN_SUCCESS, MAX_SUCCESS = 0.05, 0.95


def hunter_mask(pop: Population, cfg: PredationConfig) -> BoolArray:
    """Which organisms hunt. Nobody does while predation is disabled."""
    if not cfg.enabled:
        return np.zeros(len(pop), dtype=bool)
    return pop.phenotype["carnivory"] >= cfg.hunter_threshold


def plant_yield(carnivory: FloatArray, cfg: PredationConfig) -> FloatArray:
    """Fraction of a pellet's energy an organism can use. Diet is neutral without predation."""
    if not cfg.enabled:
        return np.ones_like(carnivory)
    return 1.0 - cfg.plant_penalty * carnivory


def meat_yield(carnivory: FloatArray, cfg: PredationConfig) -> FloatArray:
    """Fraction of a carcass's energy an organism can use."""
    return cfg.meat_efficiency * carnivory


def strike_probability(
    hunter_size: FloatArray, prey_size: FloatArray, cfg: PredationConfig
) -> FloatArray:
    return np.clip(cfg.strike_success * hunter_size / prey_size, MIN_SUCCESS, MAX_SUCCESS)


def hunt(
    pop: Population,
    hunters: BoolArray,
    striking: BoolArray,
    capacity: FloatArray,
    cfg: PredationConfig,
    geometry: Geometry,
    gen: np.random.Generator,
) -> IntArray:
    """Resolve one tick of strikes in place and return the row indices of the killed.

    ``striking`` marks organisms whose controller chose to bite. Each picks its nearest grazer
    in contact; when several hunters pick the same one, only the closest strikes.
    Complexity: one nearest-neighbour query, O(H) candidates for H hunters.
    """
    attackers = np.flatnonzero(hunters & striking & (pop.handling <= 0.0))
    grazers = np.flatnonzero(~hunters)
    none = np.empty(0, dtype=np.int64)
    if attackers.size == 0 or grazers.size == 0:
        return none
    reach = pop.radius[attackers] + pop.radius[grazers].max() + GRAB_DISTANCE
    near = NeighbourIndex(geometry, pop.x[grazers], pop.y[grazers]).nearest(
        pop.x[attackers], pop.y[attackers], reach
    )
    target = grazers[near.index]  # index −1 picks a row that the contact mask then discards
    contact = near.found & (near.dist <= pop.radius[attackers] + pop.radius[target] + GRAB_DISTANCE)
    if not contact.any():
        return none
    attackers, target, dist = attackers[contact], target[contact], near.dist[contact]

    winner = first_per_query(target, dist, len(pop))
    winner = winner[winner >= 0]
    attackers, target = attackers[winner], target[winner]

    pop.energy[attackers] -= cfg.strike_cost
    lands = gen.random(attackers.size) < strike_probability(
        pop.size[attackers], pop.size[target], cfg
    )
    attackers, killed = attackers[lands], target[lands]
    if killed.size == 0:
        return none
    carcass = np.maximum(pop.energy[killed], 0.0) + cfg.body_energy * pop.size[killed] ** 2
    gain = carcass * meat_yield(pop.phenotype["carnivory"][attackers], cfg)
    pop.energy[attackers] = np.minimum(pop.energy[attackers] + gain, capacity[attackers])
    pop.handling[attackers] = cfg.handling_time
    pop.energy[killed] = 0.0
    return killed
