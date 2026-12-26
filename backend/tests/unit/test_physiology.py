"""Metabolism, thermal stress and health regeneration formulas and trade-offs."""

from __future__ import annotations

import numpy as np

from app.organisms.physiology import (
    DAMAGE_GRACE,
    EFFICIENCY_DISCOUNT,
    degrees_outside_band,
    environmental_damage,
    maintenance_cost,
    movement_cost,
    regenerate_health,
    thermal_cost,
)
from app.simulation.config import MetabolismConfig


def _cfg(**kw) -> MetabolismConfig:
    return MetabolismConfig(**kw)


def test_movement_cost_is_quadratic_in_speed() -> None:
    cfg = _cfg(movement_rate=0.01)
    size = np.array([1.0, 1.0])
    slow = movement_cost(size, np.array([1.0, 1.0]), cfg)
    fast = movement_cost(size, np.array([2.0, 2.0]), cfg)
    assert np.allclose(fast, 4.0 * slow)


def test_a_frugal_metabolism_pays_less_maintenance() -> None:
    cfg = _cfg(basal_rate=0.1, sensor_rate=0.02, speed_capacity_rate=0.01)
    args = (np.array([1.0]), np.array([60.0]), np.array([2.0]), np.array([2500.0]), np.array([8.0]))
    spendthrift = maintenance_cost(*args, np.array([0.0]), cfg)
    frugal = maintenance_cost(*args, np.array([1.0]), cfg)
    assert np.isclose(frugal[0], spendthrift[0] * (1 - EFFICIENCY_DISCOUNT))


def test_no_thermal_cost_inside_the_comfort_band() -> None:
    over = degrees_outside_band(
        np.array([20.0, 40.0]), optimum=np.array([18.0, 18.0]), tolerance=np.array([8.0, 8.0])
    )
    assert over[0] == 0.0  # 20°, optimum 18, tolerance 8 → inside
    assert over[1] == 40.0 - 18.0 - 8.0  # 14° over
    cost = thermal_cost(over, _cfg(thermal_rate=0.02))
    assert cost[0] == 0.0
    assert cost[1] > 0.0


def test_damage_only_past_the_grace_margin_plus_hazard() -> None:
    cfg = _cfg(thermal_damage_rate=0.05, hazard_scale=1.0)
    small = environmental_damage(np.array([DAMAGE_GRACE - 1]), np.array([0.0]), cfg)
    big = environmental_damage(np.array([DAMAGE_GRACE + 4]), np.array([0.0]), cfg)
    assert small[0] == 0.0  # within grace: no thermal damage
    assert np.isclose(big[0], 0.05 * 4)
    hazardous = environmental_damage(np.array([0.0]), np.array([0.1]), cfg)
    assert np.isclose(hazardous[0], 0.1)


def test_health_regen_is_limited_by_energy() -> None:
    cfg = _cfg(health_regen=0.1, health_regen_cost=1.0)
    # Plenty of energy: heals the full 0.1.
    health, spent = regenerate_health(np.array([0.5]), np.array([100.0]), cfg)
    assert np.isclose(health[0], 0.6)
    assert np.isclose(spent[0], 0.1)
    # Almost no energy: heals only what it can afford.
    health, spent = regenerate_health(np.array([0.5]), np.array([0.02]), cfg)
    assert np.isclose(health[0], 0.52)
    assert np.isclose(spent[0], 0.02)


def test_full_health_needs_no_regen() -> None:
    cfg = _cfg(health_regen=0.1, health_regen_cost=1.0)
    health, spent = regenerate_health(np.array([1.0]), np.array([100.0]), cfg)
    assert np.isclose(health[0], 1.0)
    assert spent[0] == 0.0


def test_fatal_damage_is_not_healed_away() -> None:
    health, spent = regenerate_health(np.array([0.0, 0.5]), np.array([80.0, 80.0]), _cfg())
    assert health[0] == 0.0
    assert spent[0] == 0.0
    assert health[1] > 0.5
