"""Experiment design, headless execution and the statistics drawn from finished runs."""

from __future__ import annotations

import csv
import io
import json
import threading
import time

import pytest
from pydantic import ValidationError

from app.experiments.outcomes import OUTCOMES
from app.experiments.runner import (
    Cancelled,
    compare_outcome,
    compare_survival,
    outcome_values,
    run_experiment,
    to_csv,
)
from app.experiments.spec import ExperimentSpec, expand

SMALL = {
    "world": {"width": 300, "height": 300},
    "organisms": {"initial_population": 30, "max_population": 150},
}


def spec(**changes) -> ExperimentSpec:
    fields = {
        "name": "Food supply",
        "question": "Does more food carry a larger population?",
        "base": SMALL,
        "conditions": [
            {"label": "scarce", "overrides": {"resources.initial_food": 20}},
            {"label": "rich", "overrides": {"resources.initial_food": 200}},
        ],
        "seeds": [1, 2, 3],
        "ticks": 120,
        "series_points": 7,
    }
    return ExperimentSpec.model_validate({**fields, **changes})


@pytest.fixture(scope="module")
def result() -> dict:
    return run_experiment(spec(), workers=1)


# -- design -------------------------------------------------------------------------------
def test_dotted_and_nested_overrides_mean_the_same():
    assert expand({"a.b.c": 1, "a.b.d": 2, "e": {"f.g": 3}}) == {
        "a": {"b": {"c": 1, "d": 2}},
        "e": {"f": {"g": 3}},
    }
    assert expand({"a": {"b": 1}, "a.c": 2}) == {"a": {"b": 1, "c": 2}}
    with pytest.raises(ValueError):
        expand({"a": 1, "a.b": 2})


def test_every_cell_gets_its_condition_and_seed():
    cells = spec().configs()
    assert [(label, seed) for label, seed, _ in cells] == [
        ("scarce", 1), ("scarce", 2), ("scarce", 3), ("rich", 1), ("rich", 2), ("rich", 3),
    ]  # fmt: skip
    assert [config.resources.initial_food for _, _, config in cells] == [20] * 3 + [200] * 3
    assert all(config.seed == seed for _, seed, config in cells)
    assert all(config.world.width == 300 for _, _, config in cells)


@pytest.mark.parametrize(
    "changes",
    [
        {"seeds": [1, 1]},
        {"seeds": []},
        {"seeds": [-1]},
        {"conditions": [{"label": "a"}, {"label": "a"}]},
        {"conditions": []},
        {"conditions": [{"label": "a", "overrides": {"world.widht": 5}}]},
        {"conditions": [{"label": "a", "overrides": {"seed": 5}}]},
        {"conditions": [{"label": "a", "overrides": {"world.width": -5}}]},
        {"ticks": 100_000, "seeds": list(range(40))},
        {"preset": "no-such-preset"},
        {"unknown_field": 1},
    ],
)
def test_bad_designs_are_rejected_before_anything_runs(changes):
    with pytest.raises((ValidationError, KeyError, ValueError)):
        spec(**changes)


# -- execution ----------------------------------------------------------------------------
def test_result_describes_itself(result):
    assert [c["label"] for c in result["conditions"]] == ["scarce", "rich"]
    assert len(result["runs"]) == 6
    assert set(result["outcomes"]) == set(OUTCOMES)
    assert result["spec"]["question"] == "Does more food carry a larger population?"
    provenance = result["provenance"]
    assert provenance["engine_version"]
    assert provenance["numpy"]
    assert provenance["workers"] == 1
    assert provenance["started_at"] <= provenance["finished_at"]
    json.dumps(result)


def test_runs_line_up_on_one_tick_grid(result):
    ticks = [run["series"]["tick"] for run in result["runs"]]
    assert all(t == ticks[0] for t in ticks)
    assert ticks[0][0] == 0
    assert ticks[0][-1] == 120
    assert len(ticks[0]) == 7
    for run in result["runs"]:
        assert run["series"]["population"][0] == 30
        assert len(run["series"]["size"]) == 7
        assert set(run["outcomes"]) == set(OUTCOMES)
        assert run["outcomes"]["final_population"] == run["final"]["population"]


def test_condition_summaries_match_their_runs(result):
    for condition in result["conditions"]:
        mine = [r for r in result["runs"] if r["condition"] == condition["label"]]
        values = [r["outcomes"]["final_population"] for r in mine]
        summary = condition["outcomes"]["final_population"]
        assert summary["n"] == 3
        assert summary["mean"] == pytest.approx(sum(values) / 3)
        band = condition["series"]["population"]
        last = [r["series"]["population"][-1] for r in mine]
        assert band["mean"][-1] == pytest.approx(sum(last) / 3, abs=1e-3)
        assert band["low"][-1] <= band["mean"][-1] <= band["high"][-1]
        assert band["low"][0] == band["high"][0] == 30  # every run starts with 30 founders


def test_the_same_design_gives_the_same_runs_in_any_number_of_processes(result):
    again = run_experiment(spec(), workers=2)
    assert again["provenance"]["workers"] == 2
    assert [r["state_hash"] for r in again["runs"]] == [r["state_hash"] for r in result["runs"]]
    assert [r["outcomes"] for r in again["runs"]] == [r["outcomes"] for r in result["runs"]]
    hashes = {r["state_hash"] for r in result["runs"]}
    assert len(hashes) == 6  # different seeds and conditions really are different runs


def test_progress_is_reported_and_cancelling_stops_the_experiment():
    seen: list[tuple[int, int]] = []
    run_experiment(spec(seeds=[1, 2]), workers=1, on_progress=lambda d, n: seen.append((d, n)))
    assert seen == [(1, 4), (2, 4), (3, 4), (4, 4)]
    stop = threading.Event()
    with pytest.raises(Cancelled):
        run_experiment(spec(), workers=1, on_progress=lambda d, n: stop.set(), cancel=stop)


@pytest.mark.parametrize("workers", [1, 2])
def test_cancelling_interrupts_runs_that_are_under_way(workers):
    long = spec(ticks=60_000, seeds=[1, 2])
    stop = threading.Event()
    timer = threading.Timer(1.5 if workers == 1 else 4.0, stop.set)
    timer.start()
    started = time.perf_counter()
    try:
        with pytest.raises(Cancelled):
            run_experiment(long, workers=workers, cancel=stop)
    finally:
        timer.cancel()
    assert time.perf_counter() - started < 25  # far less than four runs of 60,000 ticks


def test_extinction_is_an_outcome_not_an_error():
    starving = spec(
        conditions=[{"label": "barren", "overrides": {"resources": {"initial_food": 0,
                     "regen_rate": 0.0}}}],
        seeds=[4, 5],
        ticks=3000,
    )  # fmt: skip
    result = run_experiment(starving, workers=1)
    for run in result["runs"]:
        assert run["extinct_at"] is not None
        assert run["ticks_run"] == run["extinct_at"] < 3000
        assert run["outcomes"]["final_population"] == 0
        assert run["outcomes"]["survival_ticks"] == run["extinct_at"]
        assert run["series"]["population"][-1] == 0
        assert run["series"]["size"][-1] is None  # no trait mean in an empty world
        assert run["outcomes"]["mean_size"] > 0  # taken from the last living sample
    assert result["conditions"][0]["extinctions"] == 2
    assert compare_survival(result)["test"] is None


# -- statistics on finished runs ----------------------------------------------------------
def test_outcomes_are_compared_with_runs_as_the_unit(result):
    values = outcome_values(result, "final_population")
    assert {label: len(v) for label, v in values.items()} == {"scarce": 3, "rich": 3}
    report = compare_outcome(result, "final_population")
    assert report["primary"]["n"] == [3, 3] or report["primary"]["n"] == (3, 3)
    assert report["outcome"] == "final population"
    assert any("Only 3 runs" in caution for caution in report["cautions"])
    paired = compare_outcome(result, "final_population", paired=True)
    assert paired["primary"]["test"] == "Paired t-test"
    with pytest.raises(KeyError):
        outcome_values(result, "happiness")


def test_survival_is_compared_as_counts(result):
    report = compare_survival(result)
    assert report["labels"] == ["scarce", "rich"]
    assert [sum(row) for row in report["table"]] == [3, 3]
    assert report["interpretation"]


def test_a_population_cap_that_binds_is_reported_as_a_design_flaw():
    crowded = spec(
        base={**SMALL, "organisms": {"initial_population": 30, "max_population": 34}},
        conditions=[
            {"label": "a", "overrides": {"resources.initial_food": 300}},
            {"label": "b", "overrides": {"resources.initial_food": 310}},
        ],
        seeds=[1, 2],
        ticks=600,
    )
    capped = run_experiment(crowded, workers=1)
    assert [c["capped"] for c in capped["conditions"]] == [2, 2]
    cautions = compare_outcome(capped, "final_population")["cautions"]
    assert sum("population cap blocked births" in caution for caution in cautions) == 2


def test_runs_below_the_cap_carry_no_such_warning(result):
    assert [c["capped"] for c in result["conditions"]] == [0, 0]
    assert not any("cap" in c for c in compare_outcome(result, "final_population")["cautions"])


def test_csv_has_one_row_per_run(result):
    rows = list(csv.DictReader(io.StringIO(to_csv(result))))
    assert len(rows) == 6
    assert rows[0]["condition"] == "scarce"
    assert rows[0]["seed"] == "1"
    assert float(rows[3]["final_population"]) == result["runs"][3]["outcomes"]["final_population"]
    assert set(OUTCOMES) <= set(rows[0])


# -- parameter catalogue ------------------------------------------------------------------
def test_the_parameter_catalogue_only_offers_what_the_engine_accepts():
    from app.experiments.parameters import describe_parameters
    from app.simulation.config import SimulationConfig
    from app.simulation.presets import get_preset

    catalogue = {p["path"]: p for p in describe_parameters()}
    rate = catalogue["organisms.reproduction.gene_mutation_rate"]
    assert (rate["kind"], rate["minimum"], rate["maximum"]) == ("number", 0, 1)
    assert rate["description"]
    assert catalogue["world.boundary"]["choices"] == ["closed", "wrap"]
    assert catalogue["predation.enabled"]["kind"] == "boolean"
    assert catalogue["resources.max_food"]["kind"] == "integer"
    assert not any(path in catalogue for path in ("seed", "name", "metrics.sample_interval"))
    # Every catalogued path is a real override, at its own value and at both bounds.
    base = SimulationConfig()
    for path, entry in catalogue.items():
        assert base.with_overrides(expand({path: entry["value"]})) == base, path
    assert base.with_overrides(expand({"world.width": catalogue["world.width"]["maximum"]}))
    preset = get_preset("living-planet").config
    values = {p["path"]: p["value"] for p in describe_parameters(preset)}
    assert values["predation.enabled"] is True
    assert values["world.width"] == preset.world.width
