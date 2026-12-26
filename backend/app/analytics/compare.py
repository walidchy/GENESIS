"""A guided comparison of experimental conditions.

Given one value per independent run for each condition, choose the appropriate tests, state the
hypotheses and assumptions, and say in plain words what the data do and do not show. The aim is
teaching as much as testing: every number in the answer is traceable to a named formula in
:mod:`app.analytics.stats`.

Two conditions: Welch's t-test (or the paired t-test when the same seeds were used for both and
``paired`` is set), with the Mann–Whitney U test as a check that needs no normality.
Three or more: Welch's ANOVA, which like Welch's t-test does not assume that the conditions
vary equally, with Kruskal–Wallis as the check, then every pair by Welch's t-test with Holm's
correction. A condition whose runs all gave the same value has no variance to weigh; then the
classical one-way ANOVA is shown instead, with a caution.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import combinations

from app.analytics import stats

SMALL_SAMPLE = 5


def magnitude(effect: float | None) -> str:
    """Cohen's conventional labels for a standardized mean difference."""
    if effect is None:
        return "undefined"
    size = abs(effect)
    if size < 0.2:
        return "negligible"
    if size < 0.5:
        return "small"
    if size < 0.8:
        return "medium"
    return "large"


def _number(value: float) -> str:
    return f"{value:.3g}"


def _df(value: float) -> str:
    """Degrees of freedom as written in a sentence: whole when they are, else one decimal."""
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"


def p_text(value: float) -> str:
    """A p-value as it is written in a sentence; never "p = 0.000"."""
    return "p < 0.001" if value < 0.001 else f"p = {value:.3f}"


def compare_groups(
    groups: Mapping[str, Sequence[float]],
    outcome: str = "the outcome",
    alpha: float = 0.05,
    paired: bool = False,
    control: str | None = None,
) -> dict:
    """Compare conditions on one outcome. ``groups`` maps a label to one value per run.

    Returns a JSON-ready dict: per-condition summaries, hypotheses, assumptions, the primary
    test, a rank-based check, pairwise comparisons (three or more conditions), the decision at
    ``alpha`` and an interpretation with its cautions.

    With a ``control`` condition, every other condition is compared with it and with nothing
    else: ``k - 1`` planned comparisons instead of all ``k (k - 1) / 2``, so Holm's correction
    costs less power. Differences are then reported as condition minus control.
    """
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must lie strictly between 0 and 1")
    labels = list(groups)
    if len(labels) < 2:
        raise ValueError("a comparison needs at least two conditions")
    values = [list(groups[label]) for label in labels]
    if min(len(v) for v in values) < 2:
        raise ValueError("every condition needs at least two independent runs")
    if paired and (len(labels) != 2 or len(values[0]) != len(values[1])):
        raise ValueError("a paired comparison needs two conditions with the same seeds")
    if control is not None and control not in labels:
        raise ValueError(f"the control {control!r} is not one of the conditions")

    summaries = {label: stats.describe(v) for label, v in zip(labels, values, strict=True)}
    smallest = min(s.n for s in summaries.values())
    cautions: list[str] = []
    pairwise: list[dict] = []
    two = len(labels) == 2
    constant = [label for label in labels if summaries[label].variance == 0.0]
    classical = not two and bool(constant)  # Welch's ANOVA cannot weigh a constant condition

    if two:
        primary = stats.paired_t(*values) if paired else stats.welch_t(*values)
        check = None if paired else stats.mann_whitney_u(*values)
        null = f"The mean of {outcome} is the same in {labels[0]} and {labels[1]}."
        alternative = f"The mean of {outcome} differs between {labels[0]} and {labels[1]}."
    else:
        primary = stats.one_way_anova(values) if classical else stats.welch_anova(values)
        check = stats.kruskal_wallis(values)
        if len(constant) == len(labels):
            cautions.append(
                "Every condition gave one value in all of its runs, so there is no "
                "run-to-run variation to test a difference against."
            )
        elif constant:
            cautions.append(
                f"Every run of {', '.join(constant)} gave the same value, so that condition "
                "has no variance and Welch's ANOVA is undefined. The classical one-way ANOVA "
                "is shown instead; it assumes equal spreads, which these data do not have. "
                "Rely on the Kruskal–Wallis result and the pairwise comparisons."
            )
        null = f"The mean of {outcome} is the same in all {len(labels)} conditions."
        alternative = f"At least one condition has a different mean of {outcome}."
        if control is None:
            pairs = list(combinations(range(len(labels)), 2))
        else:
            base = labels.index(control)
            pairs = [(i, base) for i in range(len(labels)) if i != base]
        tests = [stats.welch_t(values[i], values[j]) for i, j in pairs]
        adjusted = stats.holm([t.p_value for t in tests])
        for (i, j), test, p in zip(pairs, tests, adjusted, strict=True):
            pairwise.append(
                {
                    "a": labels[i],
                    "b": labels[j],
                    "difference": test.estimate,
                    "ci_low": test.ci_low,
                    "ci_high": test.ci_high,
                    "effect_size": test.effect_size,
                    "p_value": test.p_value,
                    "p_adjusted": p,
                    "significant": p < alpha,
                }
            )

    spread = stats.brown_forsythe(values) if smallest >= 3 and not paired else None
    unequal = spread is not None and spread.p_value < alpha
    assumptions = [
        {
            "name": "Independent observations",
            "status": "required",
            "detail": "Each value must come from a separate run with its own seed. Ticks of "
            "one run are correlated and must not be counted as separate observations.",
        },
        {
            "name": "Roughly normal values within each condition",
            "status": "unverified",
            "detail": f"With {smallest} runs in the smallest condition, normality cannot be "
            "checked reliably. The rank-based test does not rely on it.",
        },
    ]
    if spread is not None:
        equal_needed = classical
        assumptions.append(
            {
                "name": "Similar spread in every condition",
                "status": ("violated" if unequal else "plausible")
                if equal_needed
                else "not required",
                "detail": f"Brown–Forsythe {p_text(spread.p_value)}. "
                + (
                    "The classical ANOVA assumes equal variances."
                    if equal_needed
                    else f"{primary.test} does not assume equal variances."
                ),
            }
        )

    reject = primary.p_value < alpha
    if check is not None and (check.p_value < alpha) != reject:
        cautions.append(
            f"The rank-based check disagrees ({check.test}, {p_text(check.p_value)}). "
            "Treat the conclusion as fragile and run more seeds."
        )
    if smallest < SMALL_SAMPLE:
        cautions.append(
            f"Only {smallest} runs in the smallest condition: the test can detect only very "
            "large effects, and a non-significant result says little."
        )

    if two:
        a, b = (summaries[label] for label in labels)
        higher, lower = (labels[0], labels[1]) if a.mean >= b.mean else (labels[1], labels[0])
        # The test measures the first condition minus the second. The sentence speaks of the
        # higher one minus the lower one, so the estimate, its interval and the effect size
        # are all turned to that direction together.
        turn = 1.0 if a.mean >= b.mean else -1.0
        ends = sorted((turn * (primary.ci_low or 0.0), turn * (primary.ci_high or 0.0)))
        detail = (
            f"{higher} minus {lower} is {_number(turn * (primary.estimate or 0.0))} "
            f"(95% CI {_number(ends[0])} to {_number(ends[1])}), "
            f"{primary.test}, {p_text(primary.p_value)}, {primary.effect} = "
            f"{_number(turn * (primary.effect_size or 0.0))} ({magnitude(primary.effect_size)})"
        )
        if reject:
            interpretation = (
                f"Across {a.n} and {b.n} independent runs, {outcome} was higher in {higher} "
                f"than in {lower}: {detail}. The null hypothesis is rejected at α = {alpha}."
            )
        else:
            interpretation = (
                f"Across {a.n} and {b.n} independent runs, the data do not show a difference "
                f"in {outcome} between {labels[0]} and {labels[1]}: {detail}. This is not "
                "evidence that the conditions are the same; the interval shows which "
                "differences remain plausible."
            )
    else:
        ordered = sorted(labels, key=lambda label: summaries[label].mean)
        differing = [f"{p['a']} vs {p['b']}" for p in pairwise if p["significant"]]
        detail = (
            f"{primary.test} F({_df(primary.df[0])}, {_df(primary.df[1])}) = "
            f"{_number(primary.statistic)}, {p_text(primary.p_value)}, "
            f"η² = {_number(primary.effect_size or 0.0)}"
        )
        if reject:
            interpretation = (
                f"{outcome.capitalize()} differs between conditions ({detail}); it was lowest "
                f"in {ordered[0]} and highest in {ordered[-1]}. "
                + (
                    f"After Holm's correction these pairs differ: {', '.join(differing)}."
                    if differing
                    else "No single pair stands out after Holm's correction."
                )
            )
        else:
            interpretation = (
                f"The data do not show a difference in {outcome} between the "
                f"{len(labels)} conditions ({detail}). This is not evidence that they are the "
                "same."
            )

    return {
        "outcome": outcome,
        "alpha": alpha,
        "paired": paired,
        "control": control,
        "groups": {label: summary.to_dict() for label, summary in summaries.items()},
        "hypotheses": {"null": null, "alternative": alternative},
        "assumptions": assumptions,
        "primary": primary.to_dict(),
        "check": check.to_dict() if check else None,
        "variance_check": spread.to_dict() if spread else None,
        "pairwise": pairwise,
        "decision": "reject the null hypothesis" if reject else "fail to reject the null",
        "significant": reject,
        "interpretation": interpretation,
        "cautions": cautions,
    }
