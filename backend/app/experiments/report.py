"""A finished experiment as one self-contained page: readable on screen, clean on paper.

The page carries its own styles and draws its charts as inline SVG, so it needs no network,
no script and no other file, and it prints as it looks. Every text that came from a person
(the experiment's name, question, hypothesis and labels) is escaped before it is written.

The report states what was asked, how it was run, what was measured and how sure the
comparison is, in that order. Outcomes other than the declared one are listed separately and
marked as exploratory, and the limitations section is always printed.

Chart colours are a categorical palette checked for a white page (lightness band, chroma,
colour-vision separation and contrast); a condition keeps its colour in every chart, and no
chart relies on colour alone: rows are labelled and every chart has a legend or a table.
"""

from __future__ import annotations

import html
import math
from collections.abc import Iterable, Sequence
from typing import Any

from app.experiments.dynamics import compare_dynamics
from app.experiments.runner import (
    AT_MOST,
    compare_outcome,
    compare_survival,
    outcome_values,
)

# Categorical colours for a white page, in a fixed order (never cycled: at most 8 conditions).
PALETTE = ("#0f8f84", "#d2622b", "#6f5ce0", "#a37a00", "#2f77c4", "#c0478d", "#3f8f2c", "#5a67b8")
INK, MUTED, RULE = "#16202a", "#5a6672", "#d9dee4"
WIDTH = 760  # width of every chart, in SVG units

LIMITATIONS = (
    "The organisms are simplified computational models. Nothing here measures feeling, "
    "understanding or intent, and no such claim follows from these results.",
    "The result holds for this starting world, these parameter values and this length of "
    "run. Other values can give other answers; that is a new experiment.",
    "The unit of every test is one independent run. Organisms and ticks of one run share a "
    "history and were never counted as separate observations.",
    "A difference that is not shown is not shown to be absent. The confidence interval says "
    "which differences remain plausible.",
    "Only the declared primary outcome was tested as the experiment's question. The other "
    "outcomes were looked at afterwards and are leads, not findings.",
)

STYLE = """
:root{--ink:#16202a;--muted:#5a6672;--rule:#d9dee4;--soft:#f3f5f7;--accent:#0f8f84}
*{box-sizing:border-box}
body{margin:0;background:#fff;color:var(--ink);
  font:15px/1.55 system-ui,"Segoe UI",Roboto,sans-serif}
main{max-width:860px;margin:0 auto;padding:44px 28px 72px}
.eyebrow{font:600 11px/1 ui-monospace,Consolas,monospace;letter-spacing:.18em;
  text-transform:uppercase;color:var(--accent)}
h1{font-size:30px;line-height:1.15;font-weight:600;margin:10px 0 14px}
h2{font-size:18px;font-weight:600;margin:38px 0 10px;padding-top:16px;
  border-top:1px solid var(--rule)}
h3{font-size:14px;font-weight:600;margin:22px 0 6px}
p{margin:8px 0}
.lede{font-size:17px;color:var(--ink)}
.muted{color:var(--muted)}
.small{font-size:13px}
dl{display:grid;grid-template-columns:170px 1fr;gap:6px 18px;margin:10px 0}
dt{color:var(--muted)}dd{margin:0}
table{border-collapse:collapse;width:100%;font-size:13.5px;margin:8px 0 4px}
th,td{text-align:left;padding:6px 10px;border-bottom:1px solid var(--rule);vertical-align:top}
th{font-weight:600;color:var(--muted);font-size:12px}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.callout{background:var(--soft);border-left:3px solid var(--accent);padding:12px 16px;
  margin:14px 0}
.caution{border-left-color:#b7791f}
.key{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:7px;
  vertical-align:baseline}
.legend{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:13px;color:var(--muted);margin:6px 0}
figure{margin:14px 0}
figcaption{font-size:13px;color:var(--muted);margin-top:4px}
svg{display:block;width:100%;height:auto}
svg text{font:12px system-ui,"Segoe UI",sans-serif;fill:#5a6672}
svg text.label{fill:#16202a}
code{font:12.5px ui-monospace,Consolas,monospace}
ul{margin:8px 0;padding-left:20px}
li{margin:4px 0}
footer{margin-top:44px;padding-top:14px;border-top:1px solid var(--rule);font-size:12.5px;
  color:var(--muted)}
@page{margin:16mm}
@media print{main{max-width:none;padding:0}h2{break-after:avoid}
figure,table,.callout{break-inside:avoid}}
"""


# -- text ---------------------------------------------------------------------------------
def _e(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _num(value: float | None) -> str:
    """Four significant digits; an em dash where there is no value."""
    if value is None or not math.isfinite(value):
        return "–"
    if value == 0:
        return "0"
    if abs(value) >= 10_000:
        return f"{value:,.0f}"
    return f"{value:.4g}"


def _p(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "–"
    return "&lt; 0.001" if value < 0.001 else f"{value:.3f}"


def _flatten(overrides: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """Nested overrides as dotted paths: ``{"a": {"b": 1}}`` becomes ``{"a.b": 1}``."""
    flat: dict[str, Any] = {}
    for key, value in overrides.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict):
            flat.update(_flatten(value, f"{path}."))
        else:
            flat[path] = value
    return flat


def _settings(overrides: dict[str, Any]) -> str:
    flat = _flatten(overrides)
    if not flat:
        return '<span class="muted">unchanged</span>'
    return "<br>".join(f"<code>{_e(key)} = {_e(value)}</code>" for key, value in flat.items())


def _table(head: Sequence[str], rows: Sequence[Sequence[str]], numeric: Sequence[int] = ()) -> str:
    """An HTML table. Cells are trusted markup: escape values before passing them in."""

    def cells(tag: str, row: Sequence[str]) -> str:
        return "".join(
            f'<{tag} class="n">{cell}</{tag}>' if i in numeric else f"<{tag}>{cell}</{tag}>"
            for i, cell in enumerate(row)
        )

    body = "".join(f"<tr>{cells('td', row)}</tr>" for row in rows)
    return f"<table><thead><tr>{cells('th', head)}</tr></thead><tbody>{body}</tbody></table>"


def _legend(labels: Sequence[str]) -> str:
    items = "".join(
        f'<span><span class="key" style="background:{PALETTE[i]}"></span>{_e(label)}</span>'
        for i, label in enumerate(labels)
    )
    return f'<div class="legend">{items}</div>'


# -- charts -------------------------------------------------------------------------------
def nice_ticks(low: float, high: float, target: int = 5) -> list[float]:
    """Round tick values that enclose ``[low, high]``: steps of 1, 2 or 5 times a power of ten."""
    if not (math.isfinite(low) and math.isfinite(high)):
        return [0.0, 1.0]
    if high <= low:
        pad = abs(low) * 0.1 or 1.0
        low, high = low - pad, high + pad
    raw = (high - low) / max(target, 1)
    power = 10.0 ** math.floor(math.log10(raw))
    step = next(m * power for m in (1, 2, 5, 10) if m * power >= raw)
    first = math.floor(low / step) * step
    count = math.ceil((high - first) / step - 1e-9)
    return [round(first + i * step, 12) for i in range(count + 1)]


def _short(label: str, limit: int = 26) -> str:
    return label if len(label) <= limit else label[: limit - 1] + "…"


def _anchor(position: float, right_edge: float) -> str:
    """How a tick label sits on its tick: one at the right edge ends there, to stay in view."""
    return "end" if position > right_edge - 18 else "middle"


def reaches_below(lows: Iterable[float | None], floor: float | None) -> bool:
    """Whether an interval reaches under the lowest value its quantity can take."""
    return floor is not None and any(low is not None and low < floor for low in lows)


def reaches_above(highs: Iterable[float | None], ceiling: float | None) -> bool:
    """Whether an interval reaches over the highest value its quantity can take."""
    return ceiling is not None and any(high is not None and high > ceiling for high in highs)


def _within(value: float | None, floor: float | None, ceiling: float | None) -> float | None:
    """A bound of an interval, brought back into the range its quantity can take."""
    if value is None:
        return None
    if floor is not None:
        value = max(value, floor)
    return value if ceiling is None else min(value, ceiling)


OUT_OF_RANGE = (
    "A confidence interval is symmetric around its mean, so with few runs it can reach past a "
    "value the quantity itself cannot pass: below zero, or above one for a share. The chart "
    "draws it only as far as the quantity can go; the table keeps the computed bounds."
)


def strip_chart(
    values: dict[str, list[float]],
    summaries: dict[str, dict],
    unit: str,
    floor: float | None = 0.0,
    ceiling: float | None = None,
) -> str:
    """One row per condition: every run as a dot, the mean as a bar, its interval as a line.

    ``floor`` and ``ceiling`` are the lowest and highest values the quantity can take. Every
    outcome the runner records is a count, a share, a duration or a positive trait, so the
    floor defaults to zero; a share also has a ceiling of one. An interval is drawn only over
    values that can occur. ``None`` leaves that side as computed. O(runs).
    """
    labels = list(values)
    left, right, top, row = 190, 24, 12, 44
    height = top + row * len(labels) + 34

    def bound(label: str, side: str) -> float:
        return _within(summaries[label][side], floor, ceiling)

    lows = [min([*values[label], bound(label, "ci_low")]) for label in labels]
    highs = [max([*values[label], bound(label, "ci_high")]) for label in labels]
    ticks = nice_ticks(min(lows), max(highs))
    lo, hi = ticks[0], ticks[-1]

    def x(value: float) -> float:
        return left + (value - lo) / (hi - lo) * (WIDTH - left - right)

    parts = [f'<svg viewBox="0 0 {WIDTH} {height}" role="img" aria-label="Every run">']
    base = top + row * len(labels)
    for tick in ticks:
        parts.append(
            f'<line x1="{x(tick):.1f}" y1="{top}" x2="{x(tick):.1f}" y2="{base}" '
            f'stroke="{RULE}"/><text x="{x(tick):.1f}" y="{base + 16}" '
            f'text-anchor="middle">{_num(tick)}</text>'
        )
    if unit:
        parts.append(
            f'<text x="{WIDTH - right}" y="{base + 31}" text-anchor="end">{_e(unit)}</text>'
        )
    for index, label in enumerate(labels):
        middle = top + row * index + row / 2
        summary = summaries[label]
        parts.append(
            f'<text class="label" x="{left - 12}" y="{middle + 4:.1f}" text-anchor="end">'
            f"<title>{_e(label)}</title>{_e(_short(label))}</text>"
        )
        for i, value in enumerate(values[label]):
            # a fixed spread by run index keeps equal values apart without random jitter
            offset = ((i * 5) % 9 - 4) * 2.2
            parts.append(
                f'<circle cx="{x(value):.1f}" cy="{middle + offset:.1f}" r="4" '
                f'fill="{PALETTE[index]}" stroke="#fff" stroke-width="1.5">'
                f"<title>{_e(label)}: {_num(value)}</title></circle>"
            )
        parts.append(
            f'<line x1="{x(bound(label, "ci_low")):.1f}" y1="{middle - 15}" '
            f'x2="{x(bound(label, "ci_high")):.1f}" y2="{middle - 15}" stroke="{INK}" '
            f'stroke-width="1.5"/><line x1="{x(summary["mean"]):.1f}" y1="{middle - 20}" '
            f'x2="{x(summary["mean"]):.1f}" y2="{middle - 10}" stroke="{INK}" stroke-width="2.5"/>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _segments(xs: Sequence[float], ys: Sequence[float | None]) -> list[list[tuple[float, float]]]:
    """Runs of consecutive points that have a value; a gap starts a new run."""
    runs: list[list[tuple[float, float]]] = [[]]
    for px, py in zip(xs, ys, strict=True):
        if py is None:
            if runs[-1]:
                runs.append([])
        else:
            runs[-1].append((px, py))
    return [run for run in runs if run]


def band_chart(
    conditions: list[dict],
    name: str,
    label: str,
    floor: float | None = 0.0,
    ceiling: float | None = None,
) -> str:
    """Mean of one quantity over time per condition, with the interval of the mean as a band.

    ``floor`` and ``ceiling`` are the lowest and highest values the quantity can take (see
    :func:`strip_chart`): the band is cut there. O(conditions x samples).
    """
    left, right, top, bottom, height = 56, 16, 12, 34, 280
    ticks_x = conditions[0]["series"]["tick"]

    def edge(series: dict, side: str) -> list[float | None]:
        return [_within(value, floor, ceiling) for value in series[side]]

    present = [
        value
        for condition in conditions
        for values in (
            edge(condition["series"][name], "low"),
            edge(condition["series"][name], "high"),
            condition["series"][name]["mean"],
        )
        for value in values
        if value is not None
    ]
    if not present:
        return ""
    ticks = nice_ticks(min(0.0, min(present)), max(present))
    lo, hi = ticks[0], ticks[-1]
    t0, t1 = ticks_x[0], max(ticks_x[-1], ticks_x[0] + 1)

    def x(tick: float) -> float:
        return left + (tick - t0) / (t1 - t0) * (WIDTH - left - right)

    def y(value: float) -> float:
        return top + (hi - value) / (hi - lo) * (height - top - bottom)

    aria = _e(f"{label} over time")
    parts = [f'<svg viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{aria}">']
    for tick in ticks:
        parts.append(
            f'<line x1="{left}" y1="{y(tick):.1f}" x2="{WIDTH - right}" y2="{y(tick):.1f}" '
            f'stroke="{RULE}"/><text x="{left - 8}" y="{y(tick) + 4:.1f}" '
            f'text-anchor="end">{_num(tick)}</text>'
        )
    for tick in nice_ticks(t0, t1, 6):
        if t0 <= tick <= t1:
            parts.append(
                f'<text x="{x(tick):.1f}" y="{height - 14}" '
                f'text-anchor="{_anchor(x(tick), WIDTH - right)}">{_num(tick)}</text>'
            )
    parts.append(f'<text x="{WIDTH - right}" y="{height - 1}" text-anchor="end">tick</text>')
    for index, condition in enumerate(conditions):
        series = condition["series"][name]
        colour = PALETTE[index]
        low_runs = _segments(ticks_x, edge(series, "low"))
        high_runs = _segments(ticks_x, edge(series, "high"))
        for lower, upper in zip(low_runs, high_runs, strict=True):
            outline = [f"{x(px):.1f},{y(py):.1f}" for px, py in upper]
            outline += [f"{x(px):.1f},{y(py):.1f}" for px, py in reversed(lower)]
            parts.append(f'<polygon points="{" ".join(outline)}" fill="{colour}" opacity="0.16"/>')
        for run in _segments(ticks_x, series["mean"]):
            points = " ".join(f"{x(px):.1f},{y(py):.1f}" for px, py in run)
            parts.append(
                f'<polyline points="{points}" fill="none" stroke="{colour}" stroke-width="2" '
                'stroke-linejoin="round"/>'
            )
    parts.append("</svg>")
    return "".join(parts)


def step_chart(curves: dict[str, dict], horizon: float) -> str:
    """Kaplan-Meier curves: the share of runs still alive after each tick."""
    left, right, top, bottom, height = 56, 16, 12, 34, 240

    def x(tick: float) -> float:
        return left + tick / horizon * (WIDTH - left - right)

    def y(share: float) -> float:
        return top + (1.0 - share) * (height - top - bottom)

    parts = [f'<svg viewBox="0 0 {WIDTH} {height}" role="img" aria-label="Survival over time">']
    for share in (0.0, 0.25, 0.5, 0.75, 1.0):
        parts.append(
            f'<line x1="{left}" y1="{y(share):.1f}" x2="{WIDTH - right}" y2="{y(share):.1f}" '
            f'stroke="{RULE}"/><text x="{left - 8}" y="{y(share) + 4:.1f}" '
            f'text-anchor="end">{share:.0%}</text>'
        )
    for tick in nice_ticks(0.0, horizon, 6):
        if 0 <= tick <= horizon:
            parts.append(
                f'<text x="{x(tick):.1f}" y="{height - 14}" '
                f'text-anchor="{_anchor(x(tick), WIDTH - right)}">{_num(tick)}</text>'
            )
    parts.append(f'<text x="{WIDTH - right}" y="{height - 1}" text-anchor="end">tick</text>')
    for index, curve in enumerate(curves.values()):
        points = [(0.0, 1.0)]
        for time, share in zip(curve["time"], curve["survival"], strict=True):
            points += [(time, points[-1][1]), (time, share)]
        points.append((horizon, points[-1][1]))
        # a small vertical shift per condition keeps curves that coincide visible
        shift = (index - (len(curves) - 1) / 2) * 1.5
        path = " ".join(f"{x(px):.1f},{y(py) + shift:.1f}" for px, py in points)
        parts.append(
            f'<polyline points="{path}" fill="none" stroke="{PALETTE[index]}" stroke-width="2"/>'
        )
    parts.append("</svg>")
    return "".join(parts)


# -- sections -----------------------------------------------------------------------------
def _design(result: dict) -> str:
    spec = result["spec"]
    outcome = result["outcomes"][spec["primary_outcome"]]
    varied = sorted({key for c in spec["conditions"] for key in _flatten(c["overrides"])})
    control = spec.get("control")
    rows = [
        [
            f'<span class="key" style="background:{PALETTE[i]}"></span>{_e(c["label"])}'
            + (' <span class="muted">(control)</span>' if c["label"] == control else ""),
            _settings(c["overrides"]),
        ]
        for i, c in enumerate(spec["conditions"])
    ]
    seeds = ", ".join(str(seed) for seed in spec["seeds"])
    runs = len(spec["conditions"]) * len(spec["seeds"])
    facts = [
        ("Starting world", _e(spec.get("preset") or "default configuration")),
        ("Changed for every run", _settings(spec.get("base") or {})),
        (
            "Independent variable",
            ", ".join(f"<code>{_e(key)}</code>" for key in varied) or "none",
        ),
        (
            "Dependent variable",
            f"{_e(outcome['label'])}"
            + (f" ({_e(outcome['unit'])})" if outcome["unit"] else "")
            + f'<br><span class="muted small">{_e(outcome["description"])} '
            "Declared before the runs.</span>",
        ),
        (
            "Replicates",
            f"{len(spec['seeds'])} independent runs per condition, {runs} in total. Every "
            f"condition uses the same seeds: {_e(seeds)}.",
        ),
        (
            "Length",
            f"{spec['ticks']:,} ticks per run. A world whose population dies out is still "
            "simulated to the end.",
        ),
    ]
    listing = "".join(f"<dt>{name}</dt><dd>{value}</dd>" for name, value in facts)
    return f"<h2>Method</h2><dl>{listing}</dl><h3>Conditions</h3>" + _table(
        ["Condition", "What differs from the starting world"], rows
    )


def _primary(result: dict, analysis: dict | None) -> str:
    spec = result["spec"]
    key = spec["primary_outcome"]
    outcome = result["outcomes"][key]
    values = outcome_values(result, key)
    summaries = {c["label"]: c["outcomes"][key] for c in result["conditions"]}
    rows = [
        [
            f'<span class="key" style="background:{PALETTE[i]}"></span>{_e(c["label"])}',
            str(c["runs"]),
            _num(summaries[c["label"]]["mean"]),
            f"{_num(summaries[c['label']]['ci_low'])} to {_num(summaries[c['label']]['ci_high'])}",
            _num(summaries[c["label"]]["sd"]),
            _num(summaries[c["label"]]["median"]),
            f"{_num(summaries[c['label']]['minimum'])} to {_num(summaries[c['label']]['maximum'])}",
            str(c["extinctions"]),
        ]
        for i, c in enumerate(result["conditions"])
    ]
    head = ["Condition", "Runs", "Mean", "95% interval of the mean", "SD", "Median", "Range"]
    ceiling = AT_MOST.get(key)
    cut = reaches_below(
        (summary["ci_low"] for summary in summaries.values()), 0.0
    ) or reaches_above((summary["ci_high"] for summary in summaries.values()), ceiling)
    chart = strip_chart(values, summaries, outcome["unit"], ceiling=ceiling)
    out = [
        f"<h2>Result: {_e(outcome['label'].lower())}</h2>",
        f"<figure>{chart}<figcaption>Each dot is one "
        "run. The bar marks the mean and the line its 95% confidence interval."
        f"{' ' + OUT_OF_RANGE if cut else ''}</figcaption></figure>",
        _table([*head, "Extinct runs"], rows, numeric=range(1, 8)),
    ]
    if analysis is None:
        out.append(
            '<p class="callout caution">No test was run: a comparison needs at least two '
            "conditions with at least two runs each.</p>"
        )
        return "".join(out)

    out.append(f'<p class="callout">{_e(analysis["interpretation"])}</p>')
    if analysis["cautions"]:
        items = "".join(f"<li>{_e(caution)}</li>" for caution in analysis["cautions"])
        out.append(
            f'<div class="callout caution"><strong>Read with care</strong><ul>{items}</ul></div>'
        )

    out.append("<h3>Hypotheses and decision</h3>")
    out.append(
        f"<dl><dt>H₀</dt><dd>{_e(analysis['hypotheses']['null'])}</dd>"
        f"<dt>H₁</dt><dd>{_e(analysis['hypotheses']['alternative'])}</dd>"
        f"<dt>Significance level</dt><dd>α = {analysis['alpha']:g}, two-sided</dd>"
        f"<dt>Decision</dt><dd>{_e(analysis['decision'].capitalize())}.</dd></dl>"
    )
    tests = [
        (role, analysis[field])
        for role, field in (
            ("Main test", "primary"),
            ("Rank-based check", "check"),
            ("Equal spread", "variance_check"),
        )
        if analysis.get(field)
    ]
    out.append("<h3>Tests</h3>")
    out.append(
        _table(
            ["Role", "Test", "Statistic", "Degrees of freedom", "p", "Effect size"],
            [
                [
                    role,
                    _e(test["test"]),
                    _num(test["statistic"]),
                    ", ".join(_num(df) for df in test["df"]) or "–",
                    _p(test["p_value"]),
                    f"{_e(test['effect'])} = {_num(test['effect_size'])}"
                    if test.get("effect_size") is not None
                    else "–",
                ]
                for role, test in tests
            ],
            numeric=(2, 3, 4),
        )
    )
    if analysis["pairwise"]:
        scope = (
            f"each condition against the control ({_e(analysis['control'])})"
            if analysis.get("control")
            else "every pair of conditions"
        )
        out.append(f"<h3>Pairs</h3><p class='small muted'>Welch's t-test for {scope}; p-values "
                   "corrected with Holm's method.</p>")  # fmt: skip
        out.append(
            _table(
                ["Pair", "Difference of means", "95% interval", "Hedges' g", "Adjusted p", ""],
                [
                    [
                        f"{_e(pair['a'])} − {_e(pair['b'])}",
                        _num(pair["difference"]),
                        f"{_num(pair['ci_low'])} to {_num(pair['ci_high'])}",
                        _num(pair["effect_size"]),
                        _p(pair["p_adjusted"]),
                        "differs" if pair["significant"] else "not shown to differ",
                    ]
                    for pair in analysis["pairwise"]
                ],
                numeric=(1, 2, 3, 4),
            )
        )
    out.append("<h3>Assumptions</h3>")
    out.append(
        _table(
            ["Assumption", "Status", "Why"],
            [[_e(a["name"]), _e(a["status"]), _e(a["detail"])] for a in analysis["assumptions"]],
        )
    )
    return "".join(out)


def _over_time(result: dict) -> str:
    conditions = result["conditions"]
    labels = [c["label"] for c in conditions]
    charts = [("population", "Population")]
    if any(v for c in conditions for v in c["series"]["hunters"]["mean"] if v):
        charts.append(("hunters", "Hunters"))
    charts.append(("food", "Food pellets"))
    out = ["<h2>Over time</h2>", _legend(labels)]
    for name, label in charts:
        chart = band_chart(conditions, name, label)
        if chart:
            cut = reaches_below((low for c in conditions for low in c["series"][name]["low"]), 0.0)
            note = " The band is cut at zero, below which the quantity cannot fall." if cut else ""
            out.append(
                f"<figure>{chart}<figcaption>{_e(label)}: mean across the runs of a condition, "
                f"with the 95% confidence band of that mean.{note}</figcaption></figure>"
            )
    return "".join(out)


def _survival(result: dict, survival: dict) -> str:
    extinct = sum(row[1] for row in survival["table"])
    out = ["<h2>Survival of the runs</h2>", f"<p>{_e(survival['interpretation'])}</p>"]
    if extinct == 0:
        return "".join(out)
    rows = []
    for index, label in enumerate(survival["labels"]):
        curve = survival["curves"][label]
        rows.append(
            [
                f'<span class="key" style="background:{PALETTE[index]}"></span>{_e(label)}',
                f"{curve['observed']} of {curve['n']}",
                _num(curve["median"]) if curve["median"] is not None else "more than half survived",
                _num(curve["restricted_mean"]),
            ]
        )
    out.append(
        f"<figure>{step_chart(survival['curves'], survival['horizon'])}<figcaption>"
        "Kaplan-Meier estimate: the share of runs whose population was still alive after "
        "each tick.</figcaption></figure>"
    )
    out.append(
        _table(
            ["Condition", "Runs that went extinct", "Median tick of extinction",
             f"Mean ticks alive, up to {_num(survival['horizon'])}"],
            rows,
            numeric=(1, 2, 3),
        )
    )  # fmt: skip
    return "".join(out)


def _dynamics(dynamics: dict) -> str:
    rows = [
        [
            _e(c["label"]),
            f"{c['coexisted']} of {c['runs']}",
            str(c["grazers_lost"]),
            str(c["hunters_lost"]),
            f"{c['consistent']} of {c['fitted']}",
            _num(c["median_r2_grazers"]),
            _num(c["median_r2_hunters"]),
            str(c["cycles"]),
        ]
        for c in dynamics["conditions"]
    ]
    cautions = "".join(f"<li>{_e(caution)}</li>" for caution in dynamics["cautions"])
    return (
        "<h2>Hunters and grazers against the Lotka-Volterra model</h2>"
        f"<p>{_e(dynamics['interpretation'])}</p>"
        + _table(
            [
                "Condition",
                "Both alive at the end",
                "Grazers lost",
                "Hunters lost",
                "Model's signs",
                "R² grazers",
                "R² hunters",
                "Cycles",
            ],
            rows,
            numeric=range(1, 8),
        )
        + f'<p class="small muted">Per run, after leaving out the first {dynamics["skip"]:.0%} '
        "of the ticks. R² is the median share of the variance of a per-capita growth rate that "
        f"the model's line explains.</p><ul class='small muted'>{cautions}</ul>"
    )


def _exploratory(result: dict) -> str:
    primary = result["spec"]["primary_outcome"]
    labels = [c["label"] for c in result["conditions"]]
    rows = []
    for key, outcome in result["outcomes"].items():
        if key == primary:
            continue
        cells = [_e(outcome["label"]) + (f" ({_e(outcome['unit'])})" if outcome["unit"] else "")]
        for condition in result["conditions"]:
            s = condition["outcomes"][key]
            cells.append(f"{_num(s['mean'])}<br><span class='muted'>± {_num(s['sd'])}</span>")
        rows.append(cells)
    return (
        "<h2>Other outcomes (exploratory)</h2>"
        "<p class='small muted'>Mean ± standard deviation across runs. These were not the "
        "declared question and were not tested: with this many outcomes, some would look "
        "different by chance alone.</p>"
        + _table(
            ["Outcome", *(_e(label) for label in labels)], rows, numeric=range(1, len(labels) + 1)
        )
    )


def _reproducibility(result: dict) -> str:
    provenance = result["provenance"]
    key = result["spec"]["primary_outcome"]
    facts = [
        ("Engine", f"GENESIS {_e(provenance.get('engine_version', '–'))}"),
        (
            "Source commit",
            f"<code>{_e(provenance.get('git_commit') or 'not recorded')}</code>"
            + (
                ", with changes to the engine's code that were not committed"
                if provenance.get("source_modified")
                else ""
            ),
        ),
        (
            "Python / NumPy",
            f"{_e(provenance.get('python', '–'))} / {_e(provenance.get('numpy', '–'))}",
        ),
        ("Platform", _e(provenance.get("platform", "–"))),
        ("Started", _e(provenance.get("started_at", "–"))),
        ("Finished", _e(provenance.get("finished_at", "–"))),
        (
            "Time",
            f"{_num(provenance.get('wall_seconds'))} s on {_e(provenance.get('workers', '–'))} "
            f"worker processes ({_num(provenance.get('run_seconds'))} s of simulation)",
        ),
    ]
    listing = "".join(f"<dt>{name}</dt><dd>{value}</dd>" for name, value in facts)
    rows = [
        [
            _e(run["condition"]),
            str(run["seed"]),
            f"{run['ticks_run']:,}",
            "–" if run["extinct_at"] is None else f"{run['extinct_at']:,}",
            _num(run["outcomes"][key]),
            f"<code>{_e(str(run['state_hash'])[:16])}</code>",
        ]
        for run in result["runs"]
    ]
    return (
        "<h2>Reproducibility</h2>"
        "<p>The same design run with the same engine version, on the same platform and NumPy "
        "version, gives the same state hash for every run below.</p>"
        f"<dl>{listing}</dl><h3>Runs</h3>"
        + _table(
            ["Condition", "Seed", "Ticks run", "Extinct at", "Primary outcome", "State hash"],
            rows,
            numeric=(1, 2, 3, 4),
        )
    )


def render_report(result: dict, alpha: float = 0.05, paired: bool = False) -> str:
    """The whole report as an HTML document. Complexity: linear in runs and series points."""
    spec = result["spec"]
    comparable = len(spec["conditions"]) >= 2 and len(spec["seeds"]) >= 2
    analysis = None
    if comparable:
        paired = paired and len(spec["conditions"]) == 2
        analysis = compare_outcome(result, spec["primary_outcome"], alpha, paired)
    survival = compare_survival(result, alpha)
    dynamics = compare_dynamics(result)

    question = spec.get("question") or "No question was written down for this experiment."
    hypothesis = spec.get("hypothesis")
    head = [
        '<p class="eyebrow">GENESIS · research report</p>',
        f"<h1>{_e(spec['name'])}</h1>",
        f'<p class="lede">{_e(question)}</p>',
    ]
    if hypothesis:
        head.append(
            f"<p><strong>Hypothesis, written before the runs.</strong> {_e(hypothesis)}</p>"
        )
    body = [
        *head,
        _design(result),
        _primary(result, analysis),
        _over_time(result),
        _survival(result, survival),
        _dynamics(dynamics) if dynamics else "",
        _exploratory(result),
        _reproducibility(result),
        "<h2>Limitations</h2><ul>"
        + "".join(f"<li>{_e(item)}</li>" for item in LIMITATIONS)
        + "</ul>",
        "<footer>Generated by GENESIS from the stored runs of this experiment. Every number "
        "on this page was computed from those runs.</footer>",
    ]
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{_e(spec['name'])} · GENESIS research report</title>"
        f"<style>{STYLE}</style></head><body><main>{''.join(body)}</main></body></html>"
    )
