"""Metabolism, thermal stress and health — pure functions over phenotype arrays.

Energy leaves an organism every tick through four channels:

* **maintenance** — staying alive and alert: a basal cost that grows with body mass (size²),
  and the upkeep of every capacity the organism inherited, used or not: the reach of its
  senses, the speed it *could* reach, the age it *could* reach and the temperatures it *could*
  bear. A frugal metabolism (``metabolic_efficiency`` → 1) discounts maintenance by up to
  :data:`EFFICIENCY_DISCOUNT`, but the same gene slows digestion and maturity elsewhere, so
  there is no free lunch.
* **movement** — ``movement_rate · size² · speed²``: moving fast is quadratically expensive.
* **thermal** — energy burned regulating temperature when outside the comfort band.
* **actions** — a small cost per eat attempt (paid in the engine).

Health (``[0, 1]``) is separate from energy: it falls under environmental **damage** — extreme
cold or heat beyond a grace margin, and biome hazards — and recovers slowly by spending energy.
An organism dies when health reaches 0, when energy reaches 0, or of old age.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.simulation.config import MetabolismConfig

FloatArray = NDArray[np.float64]

EFFICIENCY_DISCOUNT = 0.5  # maximum maintenance discount at metabolic_efficiency = 1
DAMAGE_GRACE = 10.0  # degrees past tolerance before thermal stress damages health


def maintenance_cost(
    size: FloatArray,
    sensor_range: FloatArray,
    max_speed: FloatArray,
    lifespan: FloatArray,
    thermal_tolerance: FloatArray,
    efficiency: FloatArray,
    cfg: MetabolismConfig,
) -> FloatArray:
    """Energy per tick just to exist, discounted by metabolic efficiency.

    ``basal · size² + sensing + speed capacity + durability + thermal breadth``. The last two
    are what keeps a long potential life and a wide comfort band from being free: without
    them selection could only ever push both genes upwards. Complexity: O(N).
    """
    basal = cfg.basal_rate * size**2
    sensing = cfg.sensor_rate * (sensor_range / 100.0)
    capacity = cfg.speed_capacity_rate * max_speed
    durability = cfg.longevity_rate * (lifespan / 1000.0)
    breadth = cfg.tolerance_rate * (thermal_tolerance / 10.0)
    discount = 1.0 - EFFICIENCY_DISCOUNT * efficiency
    return (basal + sensing + capacity + durability + breadth) * discount


def movement_cost(size: FloatArray, speed: FloatArray, cfg: MetabolismConfig) -> FloatArray:
    """Energy spent moving this tick: ``movement_rate · size² · speed²``."""
    return cfg.movement_rate * size**2 * speed**2


def degrees_outside_band(
    temperature: FloatArray, optimum: FloatArray, tolerance: FloatArray
) -> FloatArray:
    """How far the local temperature lies beyond an organism's comfort band (≥ 0)."""
    return np.maximum(0.0, np.abs(temperature - optimum) - tolerance)


def thermal_cost(degrees_over: FloatArray, cfg: MetabolismConfig) -> FloatArray:
    """Energy spent per tick regulating temperature: ``thermal_rate`` per 5° outside the band."""
    return cfg.thermal_rate * degrees_over / 5.0


def environmental_damage(
    degrees_over: FloatArray, hazard: FloatArray, cfg: MetabolismConfig
) -> FloatArray:
    """Health lost per tick: thermal damage past the grace margin, plus biome hazard."""
    thermal = cfg.thermal_damage_rate * np.maximum(0.0, degrees_over - DAMAGE_GRACE)
    return thermal + hazard * cfg.hazard_scale


def regenerate_health(
    health: FloatArray, energy: FloatArray, cfg: MetabolismConfig
) -> tuple[FloatArray, FloatArray]:
    """Spend energy to heal. Returns ``(new_health, energy_spent)`` element-wise.

    An organism heals up to ``health_regen`` per tick while health is below 1, limited by the
    energy it can spare (``health_regen_cost`` EU per point). Nothing heals without energy, and
    nothing heals at zero health: that organism is already dead and is removed this tick.
    """
    deficit = np.where(health > 0.0, np.maximum(0.0, 1.0 - health), 0.0)
    wanted = np.minimum(deficit, cfg.health_regen)
    per_point = max(cfg.health_regen_cost, 1e-9)
    affordable = np.where(cfg.health_regen_cost > 0, energy / per_point, wanted)
    healed = np.minimum(wanted, np.maximum(0.0, affordable))
    return health + healed, healed * cfg.health_regen_cost
