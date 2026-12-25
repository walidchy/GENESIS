"""Climate: day and night, seasons, and the pull of active environmental events.

Everything here is a pure function of the tick and the configuration, so climate needs no
stored state and no random numbers. Both cycles are off by default (length 0).

* **Day/night** — tick 0 is noon. Light follows a clipped cosine, so days and nights have a flat
  middle and a short dawn and dusk. Darkness shortens sight: at full night an organism senses
  only ``night_vision`` of its range.
* **Seasons** — a sine wave: temperature swings by ±``season_temperature`` and food regrowth by
  ±``season_growth``. A year starts in spring (rising), so the first change is gentle.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.simulation.config import ClimateConfig

SEASON_NAMES = ("spring", "summer", "autumn", "winter")


@dataclass(frozen=True)
class Climate:
    """The conditions during one tick, applied to the whole world."""

    light: float = 1.0  # 0 = full night, 1 = full day
    vision: float = 1.0  # multiplier on every sensing range
    temperature: float = 0.0  # degrees added everywhere
    growth: float = 1.0  # multiplier on food regrowth
    season: str | None = None


def daylight(tick: int, day_length: int) -> float:
    if day_length <= 0:
        return 1.0
    return float(np.clip(0.5 + 0.9 * np.cos(2.0 * np.pi * tick / day_length), 0.0, 1.0))


def climate_at(tick: int, cfg: ClimateConfig) -> Climate:
    """Conditions at a tick, before any environmental event."""
    light = daylight(tick, cfg.day_length)
    vision = cfg.night_vision + (1.0 - cfg.night_vision) * light
    if cfg.season_length <= 0:
        return Climate(light=light, vision=vision)
    phase = (tick % cfg.season_length) / cfg.season_length
    wave = float(np.sin(2.0 * np.pi * phase))
    return Climate(
        light=light,
        vision=vision,
        temperature=cfg.season_temperature * wave,
        growth=1.0 + cfg.season_growth * wave,
        season=SEASON_NAMES[int(((phase + 0.125) % 1.0) * 4)],
    )
