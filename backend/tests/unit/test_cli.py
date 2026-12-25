"""The headless CLI: running, presets and writing output."""

from __future__ import annotations

import json
import re

from app.cli import main


def test_run_a_preset_returns_zero(capsys) -> None:
    code = main(["run", "--preset", "first-life", "--ticks", "40", "--interval", "20"])
    assert code == 0
    out = capsys.readouterr().out
    assert "First life" in out
    assert "Final:" in out


def test_quiet_run_prints_nothing(capsys) -> None:
    main(["run", "--preset", "scarcity", "--ticks", "20", "--quiet"])
    assert capsys.readouterr().out == ""


def test_seed_override_changes_the_run(tmp_path) -> None:
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    main(
        [
            "run",
            "--preset",
            "first-life",
            "--ticks",
            "60",
            "--seed",
            "1",
            "--out",
            str(a),
            "--quiet",
        ]
    )
    main(
        [
            "run",
            "--preset",
            "first-life",
            "--ticks",
            "60",
            "--seed",
            "2",
            "--out",
            str(b),
            "--quiet",
        ]
    )
    history_a = json.loads(a.read_text())
    history_b = json.loads(b.read_text())
    assert history_a[-1] != history_b[-1]  # different seeds, different final metrics


def test_presets_command_lists_all(capsys) -> None:
    assert main(["presets"]) == 0
    out = capsys.readouterr().out
    assert "first-life" in out
    assert "neural-minds" in out


def test_config_override_file(tmp_path) -> None:
    override = tmp_path / "cfg.json"
    override.write_text(json.dumps({"organisms": {"initial_population": 7}}))
    out = tmp_path / "run.json"
    main(
        [
            "run",
            "--preset",
            "first-life",
            "--ticks",
            "1",
            "--config",
            str(override),
            "--out",
            str(out),
            "--quiet",
        ]
    )
    history = json.loads(out.read_text())
    assert history[0]["population"] == 7


def test_experiment_command_writes_the_result_and_one_row_per_run(tmp_path, capsys) -> None:
    design = {
        "name": "Tiny food test",
        "question": "Does the command run a design end to end?",
        "preset": "first-life",
        "conditions": [
            {"label": "low", "overrides": {"resources.regen_rate": 1.0}},
            {"label": "high", "overrides": {"resources.regen_rate": 4.0}},
        ],
        "seeds": [1, 2],
        "ticks": 40,
        "primary_outcome": "final_population",
    }
    spec = tmp_path / "design.json"
    spec.write_text(json.dumps(design), encoding="utf-8")
    out = tmp_path / "out"

    assert main(["experiment", str(spec), "--out", str(out), "--workers", "1"]) == 0

    printed = capsys.readouterr().out
    assert "2 conditions × 2 seeds × 40 ticks" in printed
    assert "H0:" in printed
    result = json.loads((out / "tiny-food-test.json").read_text(encoding="utf-8"))
    assert [run["condition"] for run in result["runs"]] == ["low", "low", "high", "high"]
    assert result["analysis"]["primary"]["outcome"]
    commit = result["provenance"]["git_commit"]
    assert commit is None or re.fullmatch(r"[0-9a-f]{40}", commit)
    rows = (out / "tiny-food-test.csv").read_text(encoding="utf-8").strip().splitlines()
    assert len(rows) == 1 + 4
    page = (out / "tiny-food-test.html").read_text(encoding="utf-8")
    assert page.startswith("<!doctype html>")
    assert "Tiny food test" in page
