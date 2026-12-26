"""The scripts that publish an experiment's table and make its runs again."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

from app.experiments.runner import run_experiment
from app.experiments.spec import ExperimentSpec

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"

DESIGN = {
    "name": "Tiny",
    "question": "Does a tiny world give the same state twice?",
    "hypothesis": "Yes.",
    "preset": "first-life",
    "base": {"organisms": {"initial_population": 20}},
    "conditions": [
        {"label": "less food", "overrides": {"resources.regen_rate": 0.5}},
        {"label": "more food", "overrides": {"resources.regen_rate": 2.0}},
    ],
    "seeds": [5, 6],
    "ticks": 150,
    "primary_outcome": "final_population",
}


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


data = _load("research_data")
check = _load("verify_research")


@pytest.fixture(scope="module")
def result() -> dict:
    finished = run_experiment(ExperimentSpec.model_validate(DESIGN), workers=1)
    finished["provenance"]["source_modified"] = False  # as if run from a clean checkout
    return finished


@pytest.fixture
def published(result: dict, tmp_path: Path) -> tuple[dict, Path, Path]:
    """The tiny experiment published under a root of its own: (entry, data folder, root)."""
    design = tmp_path / "experiments" / "tiny.json"
    design.parent.mkdir()
    design.write_text(json.dumps(DESIGN), encoding="utf-8")
    folder = tmp_path / "data"
    entry = data.publish(result, "tiny", design, folder, root=tmp_path)
    return entry, folder, tmp_path


def test_a_published_table_names_where_it_came_from(published, result: dict) -> None:
    entry, folder, _ = published
    assert entry["design"] == "experiments/tiny.json"
    assert entry["runs"] == 4
    assert entry["engine_version"] == result["provenance"]["engine_version"]
    assert json.loads((folder / "manifest.json").read_text(encoding="utf-8")) == {"tiny": entry}
    table = (folder / "tiny.csv").read_text(encoding="utf-8").splitlines()
    assert table[0].startswith("condition,seed,ticks_run,extinct_at,state_hash,")
    assert len(table) == 5


def test_every_published_run_can_be_made_again(published) -> None:
    entry, folder, root = published
    report = check.verify("tiny", entry, 0, folder, root)
    assert report["status"] == "match"
    assert [(row["condition"], row["seed"]) for row in report["rows"]] == [
        ("less food", 5),
        ("less food", 6),
        ("more food", 5),
        ("more food", 6),
    ]
    assert all(row["same"] and len(row["new"]) == 64 for row in report["rows"])
    assert report["notes"] == [], "made here, checked here: nothing differs"


def test_a_table_that_was_altered_is_caught(published) -> None:
    entry, folder, root = published
    table = folder / "tiny.csv"
    lines = table.read_text(encoding="utf-8").splitlines()
    cells = lines[2].split(",")
    cells[4] = "0" * 64
    lines[2] = ",".join(cells)
    table.write_text("\n".join(lines) + "\n", encoding="utf-8")
    report = check.verify("tiny", entry, 0, folder, root)
    assert report["status"] == "mismatch"
    assert [row["same"] for row in report["rows"]] == [True, False, True, True]


def test_a_design_edited_after_its_runs_is_reported_and_not_run(published) -> None:
    entry, folder, root = published
    (root / "experiments" / "tiny.json").write_text(
        json.dumps({**DESIGN, "ticks": 151}), encoding="utf-8"
    )
    report = check.verify("tiny", entry, 0, folder, root)
    assert report["status"] == "design changed"
    assert report["rows"] == []
    assert any("edited after these runs" in note for note in report["notes"])


def test_a_table_made_elsewhere_says_what_differs() -> None:
    here = check.environment()
    assert check.differences(here) == []
    notes = check.differences({**here, "numpy": "1.0.0", "platform": "Elsewhere"})
    assert len(notes) == 2
    assert "numpy: the table was made with 1.0.0" in notes[0] + notes[1]


def test_publishing_refuses_what_could_not_be_made_again(result: dict, tmp_path: Path) -> None:
    design = tmp_path / "experiments" / "tiny.json"
    design.parent.mkdir()
    design.write_text(json.dumps({**DESIGN, "seeds": [7, 8]}), encoding="utf-8")
    with pytest.raises(ValueError, match="not the design"):
        data.publish(result, "tiny", design, tmp_path / "data", root=tmp_path)

    design.write_text(json.dumps(DESIGN), encoding="utf-8")
    dirty = {**result, "provenance": {**result["provenance"], "source_modified": True}}
    with pytest.raises(ValueError, match="differ from their commit"):
        data.publish(dirty, "tiny", design, tmp_path / "data", root=tmp_path)
    assert not (tmp_path / "data" / "tiny.csv").exists()


def test_runs_to_check_are_spread_over_the_table() -> None:
    assert check.spread(24, 3) == [0, 12, 23]
    assert check.spread(5, 0) == [0, 1, 2, 3, 4]
    assert check.spread(5, 1) == [2]
    assert check.spread(3, 7) == [0, 1, 2]
    assert check.spread(60, 4) == [0, 20, 39, 59]
