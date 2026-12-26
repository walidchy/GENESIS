"""The headless CLI: running, presets and writing output."""

from __future__ import annotations

import json
import re

import pytest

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
    assert result["provenance"]["source_modified"] in (None, False, True)
    rows = (out / "tiny-food-test.csv").read_text(encoding="utf-8").strip().splitlines()
    assert len(rows) == 1 + 4
    page = (out / "tiny-food-test.html").read_text(encoding="utf-8")
    assert page.startswith("<!doctype html>")
    assert "Tiny food test" in page


# -- unusable input ends with status 2 and a readable line, not a stack trace ---------------
def test_an_experiment_file_the_engine_rejects_is_explained(tmp_path, capsys) -> None:
    spec = {
        "name": "Too many",
        "preset": "first-life",
        "conditions": [
            {"label": f"c{i}", "overrides": {"resources.regen_rate": 1 + i}} for i in range(9)
        ],
        "seeds": [1, 2],
        "ticks": 50,
    }
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    assert main(["experiment", str(path), "--out", str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert "setting(s) not accepted" in err
    assert "conditions: List should have at most 8 items" in err
    assert "Traceback" not in err
    assert list(tmp_path.glob("*.csv")) == []  # nothing ran


def test_an_unknown_setting_in_an_experiment_file_is_named(tmp_path, capsys) -> None:
    spec = {
        "name": "Typo",
        "preset": "first-life",
        "conditions": [
            {"label": "a", "overrides": {"resources.regen_rat": 1}},
            {"label": "b", "overrides": {"resources.regen_rate": 2}},
        ],
        "seeds": [1, 2],
        "ticks": 50,
    }
    path = tmp_path / "typo.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    assert main(["experiment", str(path), "--out", str(tmp_path)]) == 2
    assert "regen_rat" in capsys.readouterr().err


def test_a_missing_or_malformed_file_is_reported(tmp_path, capsys) -> None:
    assert main(["experiment", str(tmp_path / "nowhere.json")]) == 2
    assert "cannot read the experiment file" in capsys.readouterr().err

    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    assert main(["experiment", str(broken)]) == 2
    assert "setting(s) not accepted" in capsys.readouterr().err

    assert main(["run", "--config", str(broken), "--ticks", "5", "--quiet"]) == 2
    assert "is not JSON" in capsys.readouterr().err

    listed = tmp_path / "list.json"
    listed.write_text("[1, 2]", encoding="utf-8")
    assert main(["run", "--config", str(listed), "--ticks", "5", "--quiet"]) == 2
    assert "must hold a JSON object" in capsys.readouterr().err


def test_a_config_value_out_of_range_is_named(tmp_path, capsys) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"organisms": {"learning": {"discount": 1.5}}}), encoding="utf-8")
    assert main(["run", "--config", str(path), "--ticks", "5", "--quiet"]) == 2
    err = capsys.readouterr().err
    assert "organisms.learning.discount" in err
    assert "Traceback" not in err


def test_an_unknown_preset_is_refused_by_the_parser(capsys) -> None:
    with pytest.raises(SystemExit) as stopped:
        main(["run", "--preset", "no-such-world"])
    assert stopped.value.code == 2
    assert "invalid choice" in capsys.readouterr().err
