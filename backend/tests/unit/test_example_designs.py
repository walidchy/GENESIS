"""The experiment designs shipped in ``experiments/`` are accepted by the engine as written."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.experiments.outcomes import OUTCOMES
from app.experiments.spec import ExperimentSpec

DESIGNS = sorted((Path(__file__).parents[3] / "experiments").glob("*.json"))


def test_designs_are_shipped() -> None:
    assert len(DESIGNS) >= 6
    assert len({path.stem for path in DESIGNS}) == len(DESIGNS)


@pytest.mark.parametrize("path", DESIGNS, ids=lambda path: path.stem)
def test_a_shipped_design_is_valid(path: Path) -> None:
    spec = ExperimentSpec.model_validate_json(path.read_text(encoding="utf-8"))
    # A design states what it asks and what it expects before any run exists.
    assert len(spec.question) > 20
    assert len(spec.hypothesis) > 20
    assert spec.primary_outcome in OUTCOMES
    # Runs are the experimental units: enough of them, each seed once.
    assert len(spec.seeds) >= 6
    assert len(set(spec.seeds)) == len(spec.seeds)
    labels = [condition.label for condition in spec.conditions]
    assert len(set(labels)) == len(labels) >= 2
    assert spec.control is None or spec.control in labels
    # Every (condition, seed) cell builds a world the engine accepts, each with its own seed.
    cells = spec.configs()
    assert len(cells) == len(labels) * len(spec.seeds)
    assert {seed for _, seed, _ in cells} == set(spec.seeds)
    assert all(config.seed == seed for _, seed, config in cells)
    # Conditions differ in something: no two build the same world for the same seed.
    first = spec.seeds[0]
    worlds = [config.model_dump_json() for _, seed, config in cells if seed == first]
    assert len(set(worlds)) == len(labels)
