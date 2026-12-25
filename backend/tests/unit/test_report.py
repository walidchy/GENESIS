"""The printable research report: what it contains and what it must never do."""

from __future__ import annotations

import re
from html.parser import HTMLParser

import pytest

from app.experiments.report import PALETTE, nice_ticks, render_report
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
