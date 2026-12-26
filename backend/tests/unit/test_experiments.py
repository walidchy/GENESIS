"""Experiment design, headless execution and the statistics drawn from finished runs."""

from __future__ import annotations

import csv
import io
import json
import threading
import time

import pytest
from pydantic import ValidationError

from app.analytics.dynamics import lotka_volterra
from app.experiments.dynamics import compare_dynamics, run_dynamics
from app.experiments.outcomes import OUTCOMES
from app.experiments.report import render_report
from app.experiments.runner import (
    Cancelled,
    compare_outcome,
    compare_survival,
    design_cautions,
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
        assert run["extinct_at"] < run["ticks_run"] == 3000  # the empty world ran on
        assert run["outcomes"]["final_population"] == 0
        assert run["outcomes"]["survival_ticks"] == run["extinct_at"]
        assert run["series"]["population"][-1] == 0
        assert run["series"]["size"][-1] is None  # no trait mean in an empty world
        assert run["outcomes"]["mean_size"] > 0  # taken from the last living sample
        # every organism that ever lived has died, and each death has one cause
        lived = 30 + run["outcomes"]["births"]
        assert run["final"]["deaths"] == lived
        assert sum(run["final"]["deaths_by_cause"].values()) == lived
        assert 0 < run["outcomes"]["mean_age_at_death"] <= run["extinct_at"]
    assert result["conditions"][0]["extinctions"] == 2
    assert compare_survival(result)["test"] is None


def test_a_world_is_simulated_on_after_its_population_died_out():
    # Bodies too costly to keep alive, in a world whose food keeps growing.
    doomed = spec(
        base={
            **SMALL,
            "resources": {"initial_food": 5, "max_food": 60, "regen_rate": 2.0},
            "organisms": {**SMALL["organisms"], "metabolism": {"basal_rate": 2.0}},
        },
        conditions=[{"label": "doomed", "overrides": {}}],
        seeds=[7],
        ticks=600,
        series_points=13,
    )
    run = run_experiment(doomed, workers=1)["runs"][0]
    series = run["series"]
    assert run["extinct_at"] < 500
    assert run["ticks_run"] == 600
    assert series["population"][-1] == 0
    # nobody eats any more, so the food that regrew is still there: a recorded value, not a 0
    assert series["food"][-1] > 50
    assert run["outcomes"]["mean_food"] > 40
    assert run["final"]["food"] == series["food"][-1]
    # what describes organisms has no value once there are none
    assert series["mean_pairwise_distance"][-1] is None
    assert series["size"][-1] is None
    assert series["mean_pairwise_distance"][0] is not None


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


def test_a_declared_control_is_what_the_others_are_compared_with():
    three = spec(
        conditions=[
            {"label": "usual", "overrides": {}},
            {"label": "less", "overrides": {"resources.initial_food": 20}},
            {"label": "more", "overrides": {"resources.initial_food": 300}},
        ],
        control="usual",
        ticks=60,
    )
    report = compare_outcome(run_experiment(three, workers=1), "final_population")
    assert [(p["a"], p["b"]) for p in report["pairwise"]] == [("less", "usual"), ("more", "usual")]
    with pytest.raises(ValidationError, match="not one of the conditions"):
        spec(control="placebo")


def test_survival_is_compared_as_counts(result):
    report = compare_survival(result)
    assert report["labels"] == ["scarce", "rich"]
    assert [sum(row) for row in report["table"]] == [3, 3]
    assert report["interpretation"]


def _finished(extinctions: dict[str, list[int | None]], ticks: int = 1000) -> dict:
    """A result with only what the survival report reads: when each run ended."""
    return {
        "spec": {"ticks": ticks},
        "conditions": [
            {"label": label, "runs": len(ends), "extinctions": sum(e is not None for e in ends)}
            for label, ends in extinctions.items()
        ],
        "runs": [
            {"condition": label, "extinct_at": end, "ticks_run": end or ticks}
            for label, ends in extinctions.items()
            for end in ends
        ],
    }


def test_survival_over_time_uses_the_runs_that_lasted_as_censored():
    report = compare_survival(
        _finished({"harsh": [100, 200, 200, 400, None, None], "mild": [600, None, None, None]})
    )
    harsh, mild = report["curves"]["harsh"], report["curves"]["mild"]
    assert harsh["time"] == [100, 200, 400]
    assert harsh["survival"] == pytest.approx([5 / 6, 3 / 6, 2 / 6])
    assert harsh["median"] == 200
    assert harsh["observed"] == 4
    # 100 ticks at 1, 100 at 5/6, 200 at 1/2 and 600 at 1/3
    assert harsh["restricted_mean"] == pytest.approx(100 + 100 * 5 / 6 + 200 / 2 + 600 / 3)
    assert mild["median"] is None
    assert mild["restricted_mean"] == pytest.approx(600 + 400 * 0.75)
    assert report["horizon"] == 1000
    assert report["test"]["test"].startswith("Chi-square")
    assert report["time_test"]["test"] == "Log-rank test"
    assert report["time_test"]["n"] == [6, 4] or report["time_test"]["n"] == (6, 4)
    assert "log-rank" in report["interpretation"]
    assert "at least that long" in report["interpretation"]


def test_survival_when_every_run_dies_still_compares_when():
    report = compare_survival(_finished({"fast": [50, 60, 70, 80], "slow": [400, 500, 600, 700]}))
    assert report["test"] is None  # nothing to compare in the counts: all extinct
    assert report["interpretation"].startswith("Every run went extinct.")
    assert report["time_test"]["p_value"] < 0.05
    assert "Time to extinction differed" in report["interpretation"]
    assert "p = 0.000" not in report["interpretation"]


def test_a_tiny_p_value_is_never_written_as_zero():
    fast = list(range(50, 62))
    slow = list(range(700, 712))
    report = compare_survival(_finished({"fast": fast, "slow": slow}))
    assert report["time_test"]["p_value"] < 0.001
    assert "p < 0.001" in report["interpretation"]


def test_survival_without_extinctions_has_flat_curves_and_no_test(result):
    report = compare_survival(result)
    assert report["interpretation"] == "Every run survived."
    assert report["test"] is None
    assert report["time_test"] is None
    assert report["curves"]["rich"]["survival"] == []
    assert report["curves"]["rich"]["restricted_mean"] == 120


def _hunting_run(condition: str, seed: int, population: list[float], hunters: list[float]):
    return {
        "condition": condition,
        "seed": seed,
        "series": {
            "tick": [30 * i for i in range(len(population))],
            "population": population,
            "hunters": hunters,
        },
    }


def test_runs_without_hunters_have_no_dynamics_report(result):
    assert compare_dynamics(result) is None
    assert run_dynamics(result["runs"][0]) is None


def test_dynamics_report_recognises_a_lotka_volterra_run_and_a_takeover():
    _, prey, predators = lotka_volterra(
        200.0, 25.0, alpha=0.008, beta=0.0002, delta=0.00004, gamma=0.005, dt=30.0, steps=160
    )
    cycling = _hunting_run("model", 1, (prey + predators).tolist(), predators.tolist())
    # grazers fall to nothing while the hunters stay: what the model's predators cannot do
    grazers = [max(0.0, 300.0 - 4.0 * i) for i in range(161)]
    takeover = _hunting_run("takeover", 1, [g + 150.0 for g in grazers], [150.0] * 161)
    report = compare_dynamics(
        {
            "conditions": [{"label": "model"}, {"label": "takeover"}],
            "runs": [cycling, takeover],
        }
    )
    model, taken = report["conditions"]
    assert model == {
        "label": "model",
        "runs": 1,
        "coexisted": 1,
        "grazers_lost": 0,
        "hunters_lost": 0,
        "fitted": 1,
        "consistent": 1,
        "median_r2_grazers": pytest.approx(1.0, abs=0.05),
        "median_r2_hunters": pytest.approx(1.0, abs=0.05),
        "cycles": 1,
    }
    fit = report["runs"][0]["fit"]
    assert fit["alpha"] == pytest.approx(0.008, rel=0.1)
    assert fit["gamma"] == pytest.approx(0.005, rel=0.1)
    assert report["runs"][0]["lag"] > 0  # hunters peak after grazers
    assert report["runs"][0]["grazer_period"] == pytest.approx(fit["period"], rel=0.15)

    assert taken["coexisted"] == 0
    assert taken["grazers_lost"] == 1
    assert taken["consistent"] == 0
    assert report["runs"][1]["grazers_lost_at"] == 30 * 75
    assert report["runs"][1]["hunters_lost_at"] is None
    assert "both alive at the end in 1 of 2 runs" in report["interpretation"]
    assert "takeover: grazers died out in 1 of 1" in report["interpretation"]
    assert len(report["cautions"]) == 2


def test_grazers_are_an_outcome(result):
    for run in result["runs"]:
        assert run["outcomes"]["mean_grazers"] == run["outcomes"]["mean_population"]


def test_a_result_says_when_its_code_was_not_the_commit_it_names() -> None:
    design = spec(conditions=[{"label": "only", "overrides": {}}], seeds=[1], ticks=20)
    said = "the recorded commit alone does not reproduce them"
    modified = run_experiment(design, workers=1, git_commit="a" * 40, source_modified=True)
    assert modified["provenance"]["source_modified"] is True
    assert any(said in caution for caution in design_cautions(modified))
    assert "were not committed" in render_report(modified)
    for state in (False, None):
        clean = run_experiment(design, workers=1, git_commit="a" * 40, source_modified=state)
        assert clean["provenance"]["source_modified"] is state
        assert not any(said in caution for caution in design_cautions(clean))
        assert "were not committed" not in render_report(clean)


def test_inherited_lifespan_and_age_at_death_are_different_outcomes() -> None:
    assert OUTCOMES["mean_lifespan"].label == "Mean inherited lifespan"
    assert OUTCOMES["mean_age_at_death"].label == "Mean age at death"
    assert {"mean_lifespan", "mean_thermal_tolerance"} <= set(OUTCOMES)


def test_standing_food_is_an_outcome(result):
    """The pellets a population leaves uneaten, averaged over the second half of the run."""
    for run in result["runs"]:
        food = run["series"]["food"]
        late = food[len(food) // 2 :]
        assert run["outcomes"]["mean_food"] == pytest.approx(sum(late) / len(late))
        assert 0 <= run["outcomes"]["mean_food"] <= max(food)
        assert run["outcomes"]["mean_hunters"] == 0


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


def test_the_share_of_the_marked_line_is_measured_in_every_run():
    two_lines = {**SMALL["organisms"], "memory": {"share": 0.5}}
    design = spec(
        base={**SMALL, "organisms": two_lines},
        conditions=[
            {"label": "marker only", "overrides": {}},
            {"label": "memory", "overrides": {"organisms.memory.slots": 3}},
        ],
        control="marker only",
        seeds=[1, 2],
        ticks=300,
        primary_outcome="marked_share",
    )
    result = run_experiment(design, workers=1)
    assert result["outcomes"]["marked_share"]["label"] == "Share of the marked line"
    for run in result["runs"]:
        assert run["series"]["marked_share"][0] == pytest.approx(0.5, abs=0.07)  # 30 founders
        assert 0.0 < run["outcomes"]["marked_share"] < 1.0
        assert run["outcomes"]["marked_share"] == run["series"]["marked_share"][-1]
    comparison = compare_outcome(result, "marked_share")
    assert comparison["control"] == "marker only"
    # a world where nobody is singled out: everyone belongs to the marked line
    assert all(run["outcomes"]["marked_share"] == 1.0 for run in run_experiment(spec(), 1)["runs"])
