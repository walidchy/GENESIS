"""The guided comparison chooses the right tests and words its conclusions carefully."""

from __future__ import annotations

import json
import re

import numpy as np
import pytest

from app.analytics import stats
from app.analytics.compare import compare_groups, magnitude


def draw(seed: int, mean: float, n: int = 10, sd: float = 1.0) -> list[float]:
    return np.random.default_rng(seed).normal(mean, sd, n).tolist()


def test_two_conditions_use_welch_with_a_rank_based_check():
    a, b = draw(1, 10.0), draw(2, 13.0)
    report = compare_groups({"control": a, "drought": b}, outcome="final population")
    assert report["primary"]["test"] == "Welch's t-test"
    assert report["check"]["test"] == "Mann–Whitney U"
    assert report["primary"]["p_value"] == stats.welch_t(a, b).p_value
    assert report["significant"]
    assert report["decision"] == "reject the null hypothesis"
    assert "higher in drought than in control" in report["interpretation"]
    assert report["groups"]["control"]["n"] == 10
    assert report["pairwise"] == []
    assert "control" in report["hypotheses"]["null"]
    json.dumps(report)  # everything must be serializable for the API


def test_the_sentence_gives_the_interval_in_the_direction_it_speaks_of():
    low, high = draw(1, 10.0), draw(2, 13.0)
    for groups in ({"control": low, "drought": high}, {"drought": high, "control": low}):
        report = compare_groups(groups, outcome="final population")
        sentence = report["interpretation"]
        found = re.search(
            r"drought minus control is ([-0-9.]+) \(95% CI ([-0-9.]+) to ([-0-9.]+)\), "
            r"Welch's t-test, p [<=] [0-9.]+, Hedges' g = ([-0-9.]+)",
            sentence,
        )
        assert found is not None, sentence
        estimate, lower, upper, effect = (float(part) for part in found.groups())
        assert 0 < lower < estimate < upper, "higher minus lower, with its interval the same way"
        assert effect > 0
        primary = report["primary"]
        ends = sorted((abs(primary["ci_low"]), abs(primary["ci_high"])))
        # the sentence prints three significant digits
        assert [lower, estimate, upper] == pytest.approx(
            [ends[0], abs(primary["estimate"]), ends[1]], rel=5e-3
        )


def test_a_missing_difference_is_not_reported_as_equality():
    report = compare_groups({"a": draw(3, 5.0), "b": draw(4, 5.0)})
    assert not report["significant"]
    assert "do not show a difference" in report["interpretation"]
    assert "not evidence that the conditions are the same" in report["interpretation"]


def test_small_samples_and_disagreeing_tests_raise_cautions():
    report = compare_groups({"a": [1.0, 2.0, 3.0], "b": [2.5, 3.5, 30.0]})
    assert any("Only 3 runs" in caution for caution in report["cautions"])
    # One extreme run drives the mean: the t-test and the rank test need not agree.
    outlier = compare_groups(
        {"a": [1.0, 1.1, 1.2, 1.3, 1.4, 1.5], "b": [1.6, 1.7, 1.8, 1.9, 2.0, 400.0]}
    )
    assert outlier["check"]["p_value"] < 0.05 <= outlier["primary"]["p_value"]
    assert any("disagrees" in caution for caution in outlier["cautions"])


def test_three_conditions_use_welch_anova_and_holm_corrected_pairs():
    groups = {"low": draw(5, 4.0), "mid": draw(6, 4.2), "high": draw(7, 8.0)}
    report = compare_groups(groups, outcome="mean speed")
    assert report["primary"]["test"] == "Welch's ANOVA"
    assert report["primary"]["p_value"] == stats.welch_anova(list(groups.values())).p_value
    assert report["check"]["test"] == "Kruskal–Wallis H"
    # the second degree of freedom is not a whole number, and is not printed as one
    assert re.search(r"Welch's ANOVA F\(2, \d+\.\d\) = ", report["interpretation"])
    assert type(report["check"]["p_value"]) is float
    assert [(p["a"], p["b"]) for p in report["pairwise"]] == [
        ("low", "mid"),
        ("low", "high"),
        ("mid", "high"),
    ]
    raw = [p["p_value"] for p in report["pairwise"]]
    assert [p["p_adjusted"] for p in report["pairwise"]] == pytest.approx(stats.holm(raw))
    assert [p["significant"] for p in report["pairwise"]] == [False, True, True]
    assert "highest in high" in report["interpretation"]
    assert "low vs high" in report["interpretation"]


def spread_assumption(report: dict) -> dict:
    return next(a for a in report["assumptions"] if a["name"].startswith("Similar spread"))


def test_unequal_spread_is_reported_and_not_assumed_away():
    # two tight conditions that differ, and one so noisy that it drowns them in a pooled test
    wide = {"a": draw(1, 0.0, 12, 0.2), "b": draw(2, 0.5, 12, 0.2), "c": draw(3, 0.0, 12, 9.0)}
    report = compare_groups(wide)
    assert report["variance_check"]["p_value"] < 0.05  # the spreads do differ
    assert spread_assumption(report)["status"] == "not required"
    assert "Welch's ANOVA does not assume equal variances" in spread_assumption(report)["detail"]
    # pooling the variances hides the difference between a and b; weighting by precision does not
    assert stats.one_way_anova(list(wide.values())).p_value > 0.05
    assert report["primary"]["p_value"] < 0.05
    two = compare_groups({"a": wide["a"], "c": wide["c"]})
    assert spread_assumption(two)["status"] == "not required"


def test_a_condition_without_variance_is_tested_by_the_classical_anova():
    groups = {"a": draw(1, 4.0, 8), "dead": [0.0] * 8, "c": draw(3, 5.0, 8)}
    report = compare_groups(groups, outcome="population")
    assert report["primary"]["test"] == "One-way ANOVA"
    assert report["primary"]["df"] == (2.0, 21.0)
    assert "F(2, 21) = " in report["interpretation"]
    assert any("Every run of dead gave the same value" in c for c in report["cautions"])
    assert spread_assumption(report)["status"] in ("violated", "plausible")
    assert "classical ANOVA assumes equal variances" in spread_assumption(report)["detail"]
    # the pairs are still Welch tests, which a constant condition does not break
    assert [p["significant"] for p in report["pairwise"]] == [True, False, True]

    flat = compare_groups({"a": [1.0] * 4, "b": [1.0] * 4, "c": [1.0] * 4})
    assert not flat["significant"]
    assert any("no run-to-run variation" in caution for caution in flat["cautions"])


def test_paired_comparison_uses_the_seed_by_seed_differences():
    base = draw(8, 50.0, 8, 10.0)
    treated = [value + 1.5 + 0.1 * i for i, value in enumerate(base)]
    paired = compare_groups({"before": base, "after": treated}, paired=True)
    unpaired = compare_groups({"before": base, "after": treated})
    assert paired["primary"]["test"] == "Paired t-test"
    assert paired["check"] is None
    assert paired["significant"]
    assert not unpaired["significant"]
    with pytest.raises(ValueError):
        compare_groups({"a": base, "b": treated[:-1]}, paired=True)


@pytest.mark.parametrize(
    "groups",
    [{"only": [1.0, 2.0]}, {"a": [1.0], "b": [2.0, 3.0]}, {}],
)
def test_invalid_designs_are_rejected(groups):
    with pytest.raises(ValueError):
        compare_groups(groups)


def test_alpha_is_validated_and_magnitudes_are_labelled():
    with pytest.raises(ValueError):
        compare_groups({"a": [1.0, 2.0], "b": [2.0, 3.0]}, alpha=1.5)
    assert [magnitude(v) for v in (0.1, -0.3, 0.6, -2.0, None)] == [
        "negligible",
        "small",
        "medium",
        "large",
        "undefined",
    ]


def test_a_control_limits_the_pairs_to_planned_comparisons() -> None:
    groups = {
        "control": [10.0, 11.0, 9.5, 10.5, 10.2],
        "low dose": [10.4, 11.2, 9.9, 10.8, 10.1],
        "high dose": [14.0, 15.5, 13.2, 14.8, 15.1],
        "other": [10.1, 10.9, 9.7, 10.6, 10.3],
    }
    every = compare_groups(groups, "growth")
    planned = compare_groups(groups, "growth", control="control")
    assert len(every["pairwise"]) == 6
    assert [(p["a"], p["b"]) for p in planned["pairwise"]] == [
        ("low dose", "control"),
        ("high dose", "control"),
        ("other", "control"),
    ]
    assert planned["control"] == "control"
    high = planned["pairwise"][1]
    assert high["difference"] == pytest.approx(14.52 - 10.24)  # condition minus control
    assert high["significant"]
    # three comparisons are corrected less harshly than six
    same_pair = next(p for p in every["pairwise"] if {p["a"], p["b"]} == {"control", "high dose"})
    assert high["p_adjusted"] < same_pair["p_adjusted"]
    assert high["p_adjusted"] == pytest.approx(3 * high["p_value"])
    with pytest.raises(ValueError, match="not one of the conditions"):
        compare_groups(groups, "growth", control="placebo")
