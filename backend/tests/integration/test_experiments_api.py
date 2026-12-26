"""Experiments over HTTP: queue, progress, results, comparison, export and cancellation."""

from __future__ import annotations

import csv
import io
import time

import pytest
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app
from app.persistence.models import Experiment

SPEC = {
    "name": "Food supply (API)",
    "question": "Does more food carry a larger population?",
    "hypothesis": "More food, more organisms.",
    "base": {
        "world": {"width": 300, "height": 300},
        "organisms": {"initial_population": 30, "max_population": 150},
    },
    "conditions": [
        {"label": "scarce", "overrides": {"resources.initial_food": 20}},
        {"label": "rich", "overrides": {"resources.initial_food": 200}},
    ],
    "seeds": [1, 2, 3],
    "ticks": 100,
    "series_points": 6,
    "primary_outcome": "final_population",
}


@pytest.fixture
def lab(test_settings: Settings):  # type: ignore[no-untyped-def]
    """A client whose experiments run in-process: no worker start-up cost per test."""
    settings = test_settings.model_copy(update={"batch_workers": 1})
    with TestClient(create_app(settings)) as client:
        yield client


def wait_for(client: TestClient, experiment_id: int, timeout: float = 60.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        answer = client.get(f"/api/v1/experiments/{experiment_id}").json()
        if answer["status"] not in ("queued", "running"):
            return answer
        time.sleep(0.05)
    raise AssertionError("the experiment did not finish in time")


def test_outcomes_are_listed(lab: TestClient) -> None:
    outcomes = lab.get("/api/v1/outcomes").json()
    assert {"final_population", "mean_population", "mean_carnivory"} <= {o["key"] for o in outcomes}
    assert all(o["label"] and o["description"] for o in outcomes)


def test_parameters_are_catalogued_for_defaults_and_presets(lab: TestClient) -> None:
    defaults = {p["path"]: p for p in lab.get("/api/v1/parameters").json()}
    assert defaults["resources.regen_rate"]["maximum"] == 500
    preset = {p["path"]: p for p in lab.get("/api/v1/parameters?preset=living-planet").json()}
    assert preset["predation.enabled"]["value"] is True
    assert lab.get("/api/v1/parameters?preset=nope").status_code == 404


def test_an_experiment_runs_to_a_result(lab: TestClient) -> None:
    created = lab.post("/api/v1/experiments", json=SPEC)
    assert created.status_code == 202
    body = created.json()
    assert body["status"] == "queued"
    assert (body["runs_done"], body["runs_total"]) == (0, 6)

    finished = wait_for(lab, body["id"])
    assert finished["status"] == "finished"
    assert finished["runs_done"] == finished["runs_total"] == 6
    result = finished["result"]
    assert [c["label"] for c in result["conditions"]] == ["scarce", "rich"]
    assert len(result["runs"]) == 6
    assert "series" not in result["runs"][0]  # the page needs the bands, not 6 full series
    assert result["conditions"][0]["series"]["population"]["mean"][0] == 30
    assert result["provenance"]["engine_version"]
    assert [e["id"] for e in lab.get("/api/v1/experiments").json()] == [body["id"]]


def test_compare_export_and_delete(lab: TestClient) -> None:
    experiment_id = lab.post("/api/v1/experiments", json=SPEC).json()["id"]
    wait_for(lab, experiment_id)

    report = lab.get(f"/api/v1/experiments/{experiment_id}/compare").json()
    assert report["outcome"] == "final_population"
    assert report["declared_in_advance"] is True
    assert report["comparison"]["primary"]["test"] == "Welch's t-test"
    assert report["survival"]["labels"] == ["scarce", "rich"]
    other = lab.get(
        f"/api/v1/experiments/{experiment_id}/compare",
        params={"outcome": "mean_size", "paired": True, "alpha": 0.01},
    ).json()
    assert other["declared_in_advance"] is False
    assert other["comparison"]["primary"]["test"] == "Paired t-test"
    assert other["comparison"]["alpha"] == 0.01
    bad = lab.get(f"/api/v1/experiments/{experiment_id}/compare", params={"outcome": "joy"})
    assert bad.status_code == 422

    page = lab.get(f"/api/v1/experiments/{experiment_id}/report")
    assert page.headers["content-type"] == "text/html; charset=utf-8"
    assert page.headers["content-security-policy"].startswith("default-src 'none'")
    assert page.headers["x-content-type-options"] == "nosniff"
    assert "<h1>Food supply (API)</h1>" in page.text
    assert "Welch" in page.text
    assert lab.get(f"/api/v1/experiments/{experiment_id}/report?alpha=2").status_code == 422
    assert lab.get("/api/v1/experiments/999999/report").status_code == 404

    exported = lab.get(f"/api/v1/experiments/{experiment_id}/export", params={"format": "csv"})
    assert exported.headers["content-disposition"] == 'attachment; filename="food-supply-api.csv"'
    assert len(list(csv.DictReader(io.StringIO(exported.text)))) == 6
    full = lab.get(f"/api/v1/experiments/{experiment_id}/export").json()
    assert len(full["runs"][0]["series"]["tick"]) == 6
    assert lab.get(f"/api/v1/experiments/{experiment_id}/export?format=xml").status_code == 422

    assert lab.delete(f"/api/v1/experiments/{experiment_id}").status_code == 204
    assert lab.get(f"/api/v1/experiments/{experiment_id}").status_code == 404
    assert lab.delete(f"/api/v1/experiments/{experiment_id}").status_code == 404


def test_invalid_designs_are_refused(lab: TestClient) -> None:
    for change in (
        {"seeds": [1, 1]},
        {"conditions": [{"label": "x", "overrides": {"world.nope": 1}}]},
        {"primary_outcome": "joy"},
        {"ticks": 5},
        {"base": {"organisms": {"initial_population": 30, "max_population": 90_000}}},
    ):
        assert lab.post("/api/v1/experiments", json={**SPEC, **change}).status_code == 422, change
    assert lab.get("/api/v1/experiments").json() == []
    assert lab.get("/api/v1/experiments/7").status_code == 404
    assert lab.get("/api/v1/experiments/7/compare").status_code == 404
    assert lab.post("/api/v1/experiments/7/cancel").status_code == 404


def test_a_running_experiment_can_be_cancelled_and_has_no_result(lab: TestClient) -> None:
    long = {**SPEC, "ticks": 20_000, "seeds": list(range(1, 9))}
    experiment_id = lab.post("/api/v1/experiments", json=long).json()["id"]
    assert lab.get(f"/api/v1/experiments/{experiment_id}/compare").status_code == 409
    assert lab.post(f"/api/v1/experiments/{experiment_id}/cancel").json() == {"cancelling": True}
    cancelled = wait_for(lab, experiment_id)
    assert cancelled["status"] == "cancelled"
    assert "result" not in cancelled
    assert lab.post(f"/api/v1/experiments/{experiment_id}/cancel").status_code == 409


def test_a_stored_result_is_compared_only_on_what_it_measured(lab: TestClient) -> None:
    experiment_id = lab.post("/api/v1/experiments", json=SPEC).json()["id"]
    wait_for(lab, experiment_id)
    # Left as an earlier engine would have stored it: that engine did not measure body size.
    with lab.app.state.db.session() as session:
        row = session.get(Experiment, experiment_id)
        row.summary = {
            **row.summary,
            "outcomes": {k: v for k, v in row.summary["outcomes"].items() if k != "mean_size"},
        }

    url = f"/api/v1/experiments/{experiment_id}/compare"
    refused = lab.get(url, params={"outcome": "mean_size"})
    assert refused.status_code == 422
    assert "did not measure 'mean_size'" in refused.json()["error"]["message"]
    assert lab.get(url).status_code == 200  # what it did measure is still compared


def test_analysis_compare_accepts_any_per_run_values(lab: TestClient) -> None:
    body = {
        "groups": {"a": [1.0, 2.0, 3.0, 4.0, 5.0], "b": [6.0, 7.0, 8.0, 9.0, 11.0]},
        "outcome": "body size",
    }
    report = lab.post("/api/v1/analysis/compare", json=body).json()
    assert report["significant"] is True
    assert "body size was higher in b than in a" in report["interpretation"]
    assert (
        lab.post("/api/v1/analysis/compare", json={"groups": {"a": [1.0, 2.0]}}).status_code == 422
    )
    big = {"groups": {str(i): [1.0, 2.0] for i in range(13)}}
    assert lab.post("/api/v1/analysis/compare", json=big).status_code == 422
