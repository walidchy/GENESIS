"""No inherited trait may be an unconditional advantage: each one is paid for somewhere.

This file is the checkable form of that rule. Every gene is listed under the kind of price it
carries, and a gene added to the genome without being listed here fails the first test.
"""

from __future__ import annotations

import itertools

import numpy as np
import pytest

from app.evolution.predation import meat_yield, plant_yield
from app.evolution.reproduction import maturity_ticks
from app.genetics.genome import GENE_NAMES
from app.organisms.physiology import EFFICIENCY_DISCOUNT, maintenance_cost
from app.simulation.config import FounderTraits, MetabolismConfig, SimulationConfig
from app.simulation.engine import Engine

# Capacities: having more costs energy every tick, whether or not it is used.
UPKEEP = ("size", "sensor_range", "max_speed", "lifespan", "thermal_tolerance")
# Strategies: the gene moves a balance, so its gain and its loss are two sides of one rule.
BALANCE = ("metabolic_efficiency", "reproduction_threshold", "offspring_investment", "carnivory")
# Neither better nor worse in itself: a marker with no effect, and a place on a scale.
NEUTRAL = ("pigment", "thermal_optimum")


def test_every_gene_is_accounted_for() -> None:
    assert sorted(GENE_NAMES) == sorted(UPKEEP + BALANCE + NEUTRAL)


def _upkeep(cfg: MetabolismConfig | None = None, **traits: float) -> float:
    founder = FounderTraits(**traits)
    cost = maintenance_cost(
        np.array([founder.size]),
        np.array([founder.sensor_range]),
        np.array([founder.max_speed]),
        np.array([founder.lifespan]),
        np.array([founder.thermal_tolerance]),
        np.array([founder.metabolic_efficiency]),
        cfg or MetabolismConfig(),
    )
    return float(cost[0])


@pytest.mark.parametrize("trait", UPKEEP)
def test_a_larger_capacity_costs_more_to_keep(trait: str) -> None:
    field = FounderTraits.model_fields[trait]
    low = next(m.ge for m in field.metadata if getattr(m, "ge", None) is not None)
    high = next(m.le for m in field.metadata if getattr(m, "le", None) is not None)
    costs = [_upkeep(**{trait: value}) for value in np.linspace(low, high, 5)]
    assert all(more > less for less, more in itertools.pairwise(costs))


def test_upkeep_is_the_sum_of_its_parts() -> None:
    cfg = MetabolismConfig()
    expected = (
        cfg.basal_rate * 1.0**2
        + cfg.sensor_rate * 60.0 / 100.0
        + cfg.speed_capacity_rate * 2.0
        + cfg.longevity_rate * 2500.0 / 1000.0
        + cfg.tolerance_rate * 8.0 / 10.0
    ) * (1.0 - EFFICIENCY_DISCOUNT * 0.5)
    assert _upkeep() == pytest.approx(expected)


def test_durability_and_breadth_can_be_made_free_only_on_purpose() -> None:
    free = MetabolismConfig(longevity_rate=0.0, tolerance_rate=0.0)
    assert _upkeep(free, lifespan=8000) == pytest.approx(_upkeep(free, lifespan=500))
    assert _upkeep(free, thermal_tolerance=25) == pytest.approx(_upkeep(free, thermal_tolerance=2))
    # by default neither is
    assert _upkeep(lifespan=8000) > _upkeep(lifespan=500)
    assert _upkeep(thermal_tolerance=25) > _upkeep(thermal_tolerance=2)


def test_a_frugal_metabolism_is_slow_to_mature() -> None:
    """The gene that discounts upkeep also delays the first offspring."""
    assert _upkeep(metabolic_efficiency=1.0) < _upkeep(metabolic_efficiency=0.0)
    config = SimulationConfig().with_overrides({"organisms": {"initial_population": 40}})
    engine = Engine(config)
    pop = engine.population
    efficiency = pop.phenotype["metabolic_efficiency"]
    assert np.ptp(efficiency) > 0  # founders differ
    order = np.argsort(efficiency)
    assert np.all(np.diff(maturity_ticks(pop, config)[order]) >= 0)


def test_diet_is_a_balance_between_plants_and_prey() -> None:
    cfg = SimulationConfig().with_overrides({"predation": {"enabled": True}}).predation
    carnivory = np.linspace(0.0, 1.0, 6)
    assert np.all(np.diff(plant_yield(carnivory, cfg)) < 0)  # worse at plants...
    assert np.all(np.diff(meat_yield(carnivory, cfg)) > 0)  # ...as it gets better at prey


def test_a_longer_potential_life_drains_energy_faster_in_a_running_world() -> None:
    """The upkeep is really charged by the engine, not only defined."""

    def energy_after(lifespan: float) -> float:
        config = SimulationConfig().with_overrides(
            {
                "seed": 3,
                "resources": {"initial_food": 0, "regen_rate": 0.0},
                "organisms": {
                    "initial_population": 30,
                    "controller": "random",
                    "founder_spread": 0.0,
                    "founders": {"lifespan": lifespan},
                },
            }
        )
        engine = Engine(config)
        engine.run(50)
        return float(engine.population.energy.mean())

    assert energy_after(6000) < energy_after(1000)
