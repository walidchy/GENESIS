"""Presets: they are valid, uniquely named, and each produces a runnable world."""

from __future__ import annotations

import pytest

from app.simulation.config import SimulationConfig
from app.simulation.engine import Engine
from app.simulation.presets import PRESETS, get_preset, list_presets


def test_there_are_ten_distinct_presets() -> None:
    presets = list_presets()
    assert len(presets) == 10
    assert len({p.slug for p in presets}) == 10


def test_first_life_is_available_and_named() -> None:
    preset = get_preset("first-life")
    assert preset.title == "First life"
    assert preset.question.endswith("?")
    assert isinstance(preset.config, SimulationConfig)


def test_unknown_preset_raises() -> None:
    with pytest.raises(KeyError):
        get_preset("no-such-preset")


@pytest.mark.parametrize("slug", sorted(PRESETS))
def test_every_preset_runs(slug: str) -> None:
    engine = Engine(get_preset(slug).config)
    engine.run(30)
    assert engine.tick == 30
    assert "population" in engine.latest
