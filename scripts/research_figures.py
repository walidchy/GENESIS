"""Figures for a research note, drawn from the result file of an experiment.

    cd backend
    .\\.venv\\Scripts\\python ..\\scripts\\research_figures.py RESULT.json --series population food

``RESULT.json`` is a result file written by ``app.cli experiment``, for instance
``..\\experiments\\output\\food-supply.json``.

Writes standalone SVG files next to the notes (``docs/research/figures`` by default):

* ``<name>-runs.svg``: the declared primary outcome, every run as a dot, with the mean of each
  condition and its 95% confidence interval;
* ``<name>-<series>.svg`` for each ``--series`` (``population`` when none is given): the mean
  of that quantity over time in each condition, with the interval of the mean as a band;
* ``<name>-survival.svg``: Kaplan-Meier curves, written only when at least one run died out.

Every mark is a number stored in the result file. The charts are the ones the printable report
draws (``app.experiments.report``), wrapped so that each file stands on its own: a white
ground, so it reads the same on a light and on a dark page, a title, a legend, and the engine
version and commit that produced the data.
"""

from __future__ import annotations

import argparse
import json
import re
from html import escape
from pathlib import Path

from app.experiments.report import (
    PALETTE,
    WIDTH,
    band_chart,
    reaches_above,
    reaches_below,
    step_chart,
    strip_chart,
)
from app.experiments.runner import AT_MOST, compare_survival, outcome_values

INK, MUTED = "#16202a", "#5a6672"
STYLE = (
    'text{font:12px system-ui,"Segoe UI",Roboto,sans-serif;fill:#5a6672}'
    "text.label{fill:#16202a}"
    "text.title{font-size:14px;font-weight:600;fill:#16202a}"
)
SERIES_LABELS = {
    "population": "Population",
    "hunters": "Hunters",
    "food": "Food pellets",
    "mean_pairwise_distance": "Genetic diversity",
    "size": "Mean body size",
    "max_speed": "Mean top speed",
    "sensor_range": "Mean sight",
    "metabolic_efficiency": "Mean metabolic efficiency",
    "lifespan": "Mean inherited lifespan",
    "thermal_tolerance": "Mean thermal tolerance",
    "carnivory": "Mean carnivory",
    "marked_share": "Share of the marked line",
}


def _legend(labels: list[str], top: float) -> tuple[str, float]:
    """Colour keys in rows that wrap. Returns the SVG and the height it used."""
    parts, x, y = [], 16.0, top
    for index, label in enumerate(labels):
        width = 22 + 6.4 * len(label) + 18  # key, text at about 6.4 units a character, gap
        if x + width > WIDTH - 16 and x > 16:
            x, y = 16.0, y + 20
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="10" height="10" rx="2" fill="{PALETTE[index]}"/>'
            f'<text class="label" x="{x + 16:.1f}" y="{y + 9.5:.1f}">{escape(label)}</text>'
        )
        x += width
    return "".join(parts), y + 20 - top


CUT = "An interval of the mean is drawn only as far as the quantity itself can go."


def standalone(chart: str, title: str, notes: list[str], legend: list[str] | None = None) -> str:
    """Wrap one of the report's charts into a file that stands on its own.

    ``notes`` are printed under the chart, one line each.
    """
    match = re.match(r'<svg viewBox="0 0 (\d+) (\d+)"', chart)
    if match is None:
        raise ValueError("not a chart of the report")
    inner_height = int(match.group(2))
    head = 34.0
    keys, used = _legend(legend, head) if legend else ("", 0.0)
    offset = head + used + 4
    height = offset + inner_height + 10 + 16 * len(notes)
    lines = "".join(
        f'<text x="16" y="{offset + inner_height + 17 + 16 * index:.0f}">{escape(note)}</text>'
        for index, note in enumerate(notes)
    )
    placed = chart.replace(
        "<svg ", f'<svg x="0" y="{offset:.0f}" width="{WIDTH}" height="{inner_height}" ', 1
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height:.0f}" '
        f'width="{WIDTH}" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title><style>{STYLE}</style>"
        f'<rect width="{WIDTH}" height="{height:.0f}" fill="#ffffff"/>'
        f'<text class="title" x="16" y="22">{escape(title)}</text>'
        f"{keys}{placed}{lines}"
        "</svg>\n"
    )


def figures(result: dict, series: list[str]) -> dict[str, str]:
    """Every figure of one result as ``{file suffix: SVG}``. Linear in runs and samples."""
    spec, provenance = result["spec"], result["provenance"]
    labels = [condition["label"] for condition in result["conditions"]]
    runs = len(spec["seeds"])
    commit = (provenance.get("git_commit") or "unknown")[:7]
    source = (
        f"GENESIS engine {provenance['engine_version']}, commit {commit}. "
        f"{runs} independent runs per condition, {spec['ticks']} ticks each."
    )
    key = spec["primary_outcome"]
    outcome = result["outcomes"][key]
    unit = f" ({outcome['unit']})" if outcome["unit"] else ""
    summaries = {c["label"]: c["outcomes"][key] for c in result["conditions"]}
    cut = reaches_below(
        (summary["ci_low"] for summary in summaries.values()), 0.0
    ) or reaches_above((summary["ci_high"] for summary in summaries.values()), AT_MOST.get(key))
    out = {
        "runs": standalone(
            strip_chart(
                outcome_values(result, key), summaries, outcome["unit"], ceiling=AT_MOST.get(key)
            ),
            f"{outcome['label']}{unit}: every run, the mean and its 95% confidence interval",
            [source, CUT] if cut else [source],
        )
    }
    for name in series:
        ceiling = AT_MOST.get(name)
        chart = band_chart(
            result["conditions"], name, SERIES_LABELS.get(name, name), ceiling=ceiling
        )
        if chart:
            cut = reaches_below(
                (low for c in result["conditions"] for low in c["series"][name]["low"]), 0.0
            ) or reaches_above(
                (high for c in result["conditions"] for high in c["series"][name]["high"]),
                ceiling,
            )
            out[name.replace("_", "-")] = standalone(
                chart,
                f"{SERIES_LABELS.get(name, name)} over time: mean of each condition, "
                "with the 95% interval of the mean",
                [source, CUT] if cut else [source],
                labels,
            )
    survival = compare_survival(result)
    if any(row[1] for row in survival["table"]):
        out["survival"] = standalone(
            step_chart(survival["curves"], float(spec["ticks"])),
            "Share of runs with anyone still alive (Kaplan-Meier)",
            [source, "Curves that coincide are drawn a little apart so that each stays visible."],
            labels,
        )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("result", help="result file written by 'app.cli experiment' (JSON)")
    parser.add_argument("--series", nargs="*", default=["population"])
    parser.add_argument("--out", default=str(Path(__file__).parents[1] / "docs/research/figures"))
    parser.add_argument("--name", help="file name stem (default: the result file's)")
    args = parser.parse_args()

    path = Path(args.result)
    result = json.loads(path.read_text(encoding="utf-8"))
    target = Path(args.out)
    target.mkdir(parents=True, exist_ok=True)
    for suffix, svg in figures(result, args.series).items():
        file = target / f"{args.name or path.stem}-{suffix}.svg"
        file.write_text(svg, encoding="utf-8", newline="\n")
        print(f"wrote {file}")


if __name__ == "__main__":
    main()
