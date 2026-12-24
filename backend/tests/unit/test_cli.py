"""The headless CLI: running, presets and writing output."""

from __future__ import annotations

import json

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
