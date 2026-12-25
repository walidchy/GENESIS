"""The design of an experiment: conditions × seeds, each cell one independent headless run.

A condition is a set of config overrides on a common base. Seeds are shared across conditions,
so two conditions can also be compared seed by seed (a paired design).
"""

from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator, model_validator

from app.experiments.outcomes import OUTCOMES
from app.simulation.config import ConfigModel, SimulationConfig
from app.simulation.presets import get_preset

MAX_TICKS = 100_000
MAX_TOTAL_TICKS = 6_000_000  # all runs together: keeps one experiment within a coffee break


def expand(overrides: dict[str, Any]) -> dict[str, Any]:
    """Turn dotted keys into nested dicts: ``{"a.b": 1}`` becomes ``{"a": {"b": 1}}``."""
    nested: dict[str, Any] = {}
    for key, value in overrides.items():
        if isinstance(value, dict):
            value = expand(value)
        *parents, leaf = key.split(".")
        target = nested
        for part in parents:
            target = target.setdefault(part, {})
            if not isinstance(target, dict):
                raise ValueError(f"override {key!r} conflicts with another override")
        if isinstance(value, dict) and isinstance(target.get(leaf), dict):
            target[leaf].update(value)
        else:
            target[leaf] = value
    return nested


class Condition(ConfigModel):
    label: str = Field(min_length=1, max_length=60)
    overrides: dict[str, Any] = Field(
        default_factory=dict,
        description="Config overrides, nested or dotted: {'resources.regen_rate': 0.5}.",
    )


class ExperimentSpec(ConfigModel):
    name: str = Field(min_length=1, max_length=120)
    question: str = Field("", max_length=600, description="What the experiment asks.")
    hypothesis: str = Field("", max_length=600, description="What is expected, and why.")
    preset: str | None = Field(None, description="Preset the base config starts from.")
    base: dict[str, Any] = Field(
        default_factory=dict, description="Overrides applied to every condition."
    )
    conditions: list[Condition] = Field(min_length=1, max_length=8)
    control: str | None = Field(
        None,
        max_length=60,
        description="Label of the control condition. The others are then compared with it.",
    )
    seeds: list[int] = Field(min_length=1, max_length=64)
    ticks: int = Field(ge=10, le=MAX_TICKS)
    series_points: int = Field(120, ge=2, le=400, description="Samples kept of each time series.")
    primary_outcome: str = Field(
        "mean_population",
        description="The outcome the question is about, named before the runs are seen.",
    )

    @field_validator("primary_outcome")
    @classmethod
    def _outcome(cls, outcome: str) -> str:
        if outcome not in OUTCOMES:
            raise ValueError(f"unknown outcome {outcome!r}; choose one of {sorted(OUTCOMES)}")
        return outcome

    @field_validator("seeds")
    @classmethod
    def _seeds(cls, seeds: list[int]) -> list[int]:
        if len(set(seeds)) != len(seeds):
            raise ValueError("seeds must be distinct: a repeated seed is the same run twice")
        if any(seed < 0 or seed > 2**32 - 1 for seed in seeds):
            raise ValueError("seeds must lie between 0 and 2**32 - 1")
        return seeds

    @model_validator(mode="after")
    def _check(self) -> ExperimentSpec:
        labels = [condition.label for condition in self.conditions]
        if len(set(labels)) != len(labels):
            raise ValueError("condition labels must be distinct")
        if self.control is not None and self.control not in labels:
            raise ValueError(f"the control {self.control!r} is not one of the conditions")
        total = len(labels) * len(self.seeds) * self.ticks
        if total > MAX_TOTAL_TICKS:
            raise ValueError(
                f"{total:,} ticks in total exceeds the limit of {MAX_TOTAL_TICKS:,}: "
                "use fewer seeds, fewer conditions or shorter runs"
            )
        self.configs()  # every cell must be a valid world before anything runs
        return self

    def base_config(self) -> SimulationConfig:
        config = get_preset(self.preset).config if self.preset else SimulationConfig()
        return config.with_overrides(expand(self.base)) if self.base else config

    def configs(self) -> list[tuple[str, int, SimulationConfig]]:
        """One ``(condition label, seed, config)`` per run, conditions in the given order."""
        base = self.base_config()
        cells = []
        for condition in self.conditions:
            overrides = expand(condition.overrides)
            for forbidden in ("seed", "max_ticks"):
                if forbidden in overrides:
                    raise ValueError(f"a condition may not override {forbidden!r}")
            varied = base.with_overrides(overrides) if overrides else base
            for seed in self.seeds:
                cells.append((condition.label, seed, varied.with_overrides({"seed": seed})))
        return cells
