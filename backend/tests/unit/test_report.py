"""The printable research report: what it contains and what it must never do."""

from __future__ import annotations

import copy
import re
from html.parser import HTMLParser

import pytest

from app.experiments.report import (
    PALETTE,
    band_chart,
    nice_ticks,
    reaches_above,
    reaches_below,
    render_report,
    strip_chart,
)
from app.experiments.runner import run_experiment
from app.experiments.spec import ExperimentSpec

SMALL = {
    "world": {"width": 300, "height": 300},
    "organisms": {"initial_population": 30, "max_population": 150},
}


def _spec(**changes) -> ExperimentSpec:
    fields = {
        "name": 'Food <b>supply</b> & "more"',
        "question": "Does more food carry more organisms? <script>alert(1)</script>",
        "hypothesis": "More food, more organisms.",
        "base": SMALL,
        "conditions": [
            {"label": "scarce <i>", "overrides": {"resources.initial_food": 20}},
            {"label": "usual", "overrides": {}},
            {"label": "rich", "overrides": {"resources": {"initial_food": 200}}},
        ],
        "control": "usual",
        "seeds": [1, 2, 3],
        "ticks": 120,
        "series_points": 7,
    }
    return ExperimentSpec.model_validate({**fields, **changes})


@pytest.fixture(scope="module")
def result() -> dict:
    return run_experiment(_spec(), workers=1)


@pytest.fixture(scope="module")
def page(result: dict) -> str:
    return render_report(result)


class _Outline(HTMLParser):
    """Collects tags and checks that every element that was opened is closed in order."""

    VOID = frozenset({"meta", "br"})  # HTML elements that never have a closing tag

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[str] = []
        self.seen: list[str] = []
        self.headings: list[str] = []
        self._heading: list[str] | None = None

    def _record(self, tag: str, attrs: list) -> None:
        self.seen.append(tag)
        for name, _ in attrs:
            assert not name.startswith("on"), f"event handler attribute {name!r}"

    def handle_starttag(self, tag: str, attrs: list) -> None:
        self._record(tag, attrs)
        if tag not in self.VOID:
            self.stack.append(tag)
        if tag == "h2":
            self._heading = []

    def handle_startendtag(self, tag: str, attrs: list) -> None:
        self._record(tag, attrs)  # <line .../>: opened and closed at once

    def handle_endtag(self, tag: str) -> None:
        assert self.stack, f"closing </{tag}> with nothing open"
        assert self.stack.pop() == tag
        if tag == "h2" and self._heading is not None:
            self.headings.append("".join(self._heading))
            self._heading = None

    def handle_data(self, data: str) -> None:
        if self._heading is not None:
            self._heading.append(data)


def test_report_is_a_well_formed_document_without_script(page: str) -> None:
    outline = _Outline()
    outline.feed(page)
    assert outline.stack == []
    assert page.startswith("<!doctype html>")
    forbidden = {"script", "iframe", "object", "embed", "link", "img", "form", "a"}
    assert forbidden.isdisjoint(outline.seen)
    assert "http://" not in page  # no network: not even an SVG namespace link
    assert "https://" not in page


def test_text_written_by_a_person_is_escaped(page: str) -> None:
    assert "<script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert "<h1>Food &lt;b&gt;supply&lt;/b&gt; &amp; &quot;more&quot;</h1>" in page
    assert "scarce &lt;i&gt;" in page
    assert "<i>" not in page


def test_report_sections_follow_the_order_of_a_paper(page: str) -> None:
    outline = _Outline()
    outline.feed(page)
    assert outline.headings == [
        "Method",
        "Result: mean population, second half",
        "Over time",
        "Survival of the runs",
        "Other outcomes (exploratory)",
        "Reproducibility",
        "Limitations",
    ]
    assert "Hypothesis, written before the runs." in page
    assert "Declared before the runs." in page
    assert "simplified computational models" in page


def test_report_states_design_and_planned_comparisons(page: str, result: dict) -> None:
    assert "<code>resources.initial_food</code>" in page  # the independent variable
    assert "<code>resources.initial_food = 200</code>" in page  # nested override, flattened
    assert "3 independent runs per condition, 9 in total" in page
    assert "the same seeds: 1, 2, 3" in page
    assert "(control)</span>" in page
    assert "each condition against the control (usual)" in page
    assert "scarce &lt;i&gt; − usual" in page
    assert "rich − usual" in page
    assert "rich − scarce" not in page
    for run in result["runs"]:
        assert run["state_hash"][:16] in page


def test_every_condition_keeps_one_colour_and_every_run_is_drawn(page: str, result: dict) -> None:
    first_chart = page[page.index("<svg") : page.index("</svg>")]
    assert first_chart.count("<circle") == len(result["runs"])
    for colour in PALETTE[:3]:
        assert first_chart.count(f'fill="{colour}"') == 3
    assert PALETTE[3] not in page
    assert page.count("<svg") == 3  # runs, population, food: nobody hunts or dies out here


def test_report_without_a_comparison_says_why() -> None:
    lone = run_experiment(
        _spec(conditions=[{"label": "only", "overrides": {}}], control=None, ticks=40), workers=1
    )
    page = render_report(lone)
    assert "No test was run" in page
    assert "Hypotheses and decision" not in page


def test_report_shows_survival_curves_when_runs_die_out() -> None:
    barren = {"resources": {"initial_food": 0, "regen_rate": 0.0}}
    doomed = run_experiment(
        _spec(
            conditions=[
                {"label": "barren", "overrides": barren},
                {"label": "usual", "overrides": {}},
            ],
            control=None,
            seeds=[4, 5],
            ticks=3000,
            primary_outcome="survival_ticks",
        ),
        workers=1,
    )
    page = render_report(doomed)
    assert "Kaplan-Meier estimate" in page
    assert "Median tick of extinction" in page
    assert "2 of 2" in page
    assert re.search(r"log-rank χ²\(1\) = [0-9.]+, p = 0\.\d{3}", page)


def test_axis_ticks_are_round_and_enclose_the_data() -> None:
    assert nice_ticks(0, 97) == [0, 20, 40, 60, 80, 100]
    assert nice_ticks(1460, 1509) == [1460, 1470, 1480, 1490, 1500, 1510]
    assert nice_ticks(0.12, 0.47) == pytest.approx([0.1, 0.2, 0.3, 0.4, 0.5])
    flat = nice_ticks(5, 5)
    assert flat[0] <= 5 <= flat[-1]
    assert len(flat) >= 2
    assert nice_ticks(float("nan"), 1) == [0.0, 1.0]


def _summary(mean: float, low: float, high: float) -> dict:
    return {"mean": mean, "ci_low": low, "ci_high": high}


def _line_starts(chart: str) -> list[float]:
    """Left ends of the interval lines of a strip chart (the thin, 1.5 wide ones)."""
    return [float(x1) for x1 in re.findall(r'<line x1="([0-9.]+)"[^>]*stroke-width="1.5"', chart)]


def test_an_interval_is_drawn_only_where_the_quantity_can_be() -> None:
    values = {"few": [0.0, 0.0, 0.0, 190.0], "many": [100.0, 120.0, 140.0, 160.0]}
    summaries = {"few": _summary(47.5, -103.7, 198.7), "many": _summary(130.0, 88.9, 171.1)}
    chart = strip_chart(values, summaries, "organisms")
    labels = re.findall(r'text-anchor="middle">([^<]+)</text>', chart)
    assert labels[0] == "0", "a head count has no negative axis"
    assert not any(label.startswith(("-", "−")) for label in labels)
    left_edge = 190.0  # where the axis starts: the interval of 'few' begins exactly there
    assert _line_starts(chart)[0] == pytest.approx(left_edge)

    as_computed = strip_chart(values, summaries, "organisms", floor=None)
    assert any(
        label.startswith(("-", "−"))
        for label in re.findall(r'text-anchor="middle">([^<]+)</text>', as_computed)
    )


def test_a_band_is_cut_at_zero_and_the_report_says_so() -> None:
    series = {
        "mean": [10.0, 5.0, 2.0],
        "low": [4.0, -3.0, -6.0],
        "high": [16.0, 13.0, 10.0],
    }
    conditions = [{"label": "a", "series": {"tick": [0, 500, 1000], "population": series}}]
    chart = band_chart(conditions, "population", "Population")
    axis = re.findall(r'text-anchor="end">([^<]+)</text>', chart)
    assert not any(label.startswith(("-", "−")) for label in axis)
    polygon = re.search(r'<polygon points="([^"]+)"', chart)
    assert polygon is not None
    heights = [float(point.split(",")[1]) for point in polygon.group(1).split()]
    baseline = 280 - 34  # the y of zero: nothing of the band lies below it
    assert max(heights) == pytest.approx(baseline)

    assert reaches_below(series["low"], 0.0)
    assert not reaches_below([4.0, None, 0.0], 0.0)
    assert not reaches_below(series["low"], None)


def test_a_share_is_drawn_no_higher_than_one() -> None:
    values = {"line": [0.7, 0.9, 1.0, 1.0]}
    summaries = {"line": _summary(0.9, 0.67, 1.13)}
    chart = strip_chart(values, summaries, "", ceiling=1.0)
    labels = [float(label) for label in re.findall(r'text-anchor="middle">([^<]+)</text>', chart)]
    assert max(labels) == 1.0
    ends = re.findall(r'x2="([0-9.]+)" y2="[0-9.]+" stroke="[^"]+" stroke-width="1.5"', chart)
    assert float(ends[0]) == pytest.approx(760 - 24), "the interval stops where a share does"

    series = {"mean": [0.5, 0.9], "low": [0.4, 0.8], "high": [0.6, 1.2]}
    conditions = [{"label": "a", "series": {"tick": [0, 100], "marked_share": series}}]
    band = band_chart(conditions, "marked_share", "Share", ceiling=1.0)
    axis = re.findall(r'<text x="48" y="[0-9.]+" text-anchor="end">([0-9.]+)</text>', band)
    assert max(float(label) for label in axis) == 1.0, "the value axis ends at one"
    assert reaches_above(series["high"], 1.0)
    assert not reaches_above(series["high"], None)
    assert not reaches_above([0.6, None, 1.0], 1.0)


def test_the_last_tick_label_ends_at_the_edge_of_the_chart() -> None:
    series = {"mean": [1.0, 2.0], "low": [0.5, 1.5], "high": [1.5, 2.5]}
    conditions = [{"label": "a", "series": {"tick": [0, 20000], "population": series}}]
    chart = band_chart(conditions, "population", "Population")
    last = re.search(r'<text x="([0-9.]+)" y="\d+" text-anchor="(\w+)">20,000</text>', chart)
    assert last is not None
    assert last.group(2) == "end"
    assert float(last.group(1)) == pytest.approx(760 - 16)
    first = re.search(r'<text x="([0-9.]+)" y="\d+" text-anchor="(\w+)">0</text>', chart)
    assert first is not None
    assert first.group(2) == "middle"


def test_report_notes_an_interval_that_reaches_below_zero(result: dict, page: str) -> None:
    key = result["spec"]["primary_outcome"]
    lows = [condition["outcomes"][key]["ci_low"] for condition in result["conditions"]]
    assert ("cannot pass" in page) == any(low < 0 for low in lows)

    wide = copy.deepcopy(result)
    wide["conditions"][0]["outcomes"][key]["ci_low"] = -40.0
    wide["conditions"][0]["series"]["population"]["low"][-1] = -12.0
    noted = render_report(wide)
    assert "it can reach past a value the quantity itself cannot pass" in noted
    assert "The band is cut at zero" in noted
