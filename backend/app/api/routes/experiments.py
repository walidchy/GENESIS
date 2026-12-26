"""Multi-seed experiments and statistical comparisons.

``POST /experiments`` validates a design and queues it; the runs execute in worker processes
and the client polls ``GET /experiments/{id}`` for progress. A finished experiment can be
compared outcome by outcome, exported as JSON or CSV, or deleted.
"""

from __future__ import annotations

import json
import re
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from app.analytics.compare import compare_groups
from app.api.jobs import ExperimentJobs
from app.experiments.dynamics import compare_dynamics
from app.experiments.outcomes import OUTCOMES
from app.experiments.parameters import describe_parameters
from app.experiments.report import render_report
from app.experiments.runner import compare_outcome, compare_survival, to_csv
from app.experiments.spec import ExperimentSpec
from app.simulation.presets import get_preset

router = APIRouter(tags=["experiments"])

MAX_GROUPS = 12
MAX_VALUES = 2000


class CompareRequest(BaseModel):
    groups: dict[str, list[float]] = Field(
        description="One list per condition; each value is one independent run."
    )
    outcome: str = Field("the outcome", max_length=80)
    alpha: float = Field(0.05, gt=0, lt=1)
    paired: bool = False


def _jobs(request: Request) -> ExperimentJobs:
    return request.app.state.experiments


def _finished(request: Request, experiment_id: int) -> dict[str, Any]:
    jobs = _jobs(request)
    brief = jobs.store.get(experiment_id)
    if brief is None:
        raise HTTPException(status_code=404, detail="no such experiment")
    result = jobs.store.result(experiment_id)
    if result is None:
        raise HTTPException(
            status_code=409, detail=f"the experiment is {brief['status']}, not finished"
        )
    return result


@router.get("/outcomes")
def list_outcomes() -> list[dict[str, str]]:
    """What can be measured on a run, one number per run."""
    return [
        {"key": o.key, "label": o.label, "unit": o.unit, "description": o.description}
        for o in OUTCOMES.values()
    ]


@router.get("/parameters")
def list_parameters(preset: str | None = None) -> list[dict[str, Any]]:
    """Every tunable parameter with its bounds, at the values of a preset or the defaults."""
    try:
        config = get_preset(preset).config if preset else None
    except KeyError as error:
        raise HTTPException(status_code=404, detail=f"no preset named {preset!r}") from error
    return describe_parameters(config)


@router.post("/experiments", status_code=202)
def create_experiment(spec: ExperimentSpec, request: Request) -> dict[str, Any]:
    limit = request.app.state.settings.max_population_hard_limit
    for label, _, config in spec.configs():
        if config.organisms.max_population > limit:
            raise HTTPException(
                status_code=422,
                detail=f"condition {label!r}: max_population is limited to {limit} here",
            )
    return _jobs(request).start(spec)


@router.get("/experiments")
def list_experiments(request: Request) -> list[dict[str, Any]]:
    jobs = _jobs(request)
    return [jobs.describe(brief) for brief in jobs.store.list()]


@router.get("/experiments/{experiment_id}")
def get_experiment(experiment_id: int, request: Request) -> dict[str, Any]:
    """Status and progress; once finished, also the result without each run's time series."""
    jobs = _jobs(request)
    brief = jobs.store.get(experiment_id)
    if brief is None:
        raise HTTPException(status_code=404, detail="no such experiment")
    answer = jobs.describe(brief)
    result = jobs.store.result(experiment_id)
    if result is not None:
        answer["result"] = {
            **{k: v for k, v in result.items() if k not in ("runs", "spec")},
            "runs": [
                {k: v for k, v in run.items() if k not in ("series", "final")}
                for run in result["runs"]
            ],
        }
    return answer


@router.get("/experiments/{experiment_id}/compare")
def compare_experiment(
    experiment_id: int,
    request: Request,
    outcome: str | None = Query(None, description="Defaults to the declared primary outcome."),
    alpha: float = Query(0.05, gt=0, lt=1),
    paired: bool = Query(False, description="Compare two conditions seed by seed."),
) -> dict[str, Any]:
    result = _finished(request, experiment_id)
    outcome = outcome or result["spec"]["primary_outcome"]
    if outcome not in result["outcomes"]:
        # A result is read with the outcomes its own engine measured, never with today's list.
        if outcome not in OUTCOMES:
            raise HTTPException(status_code=422, detail=f"unknown outcome {outcome!r}")
        engine = result["provenance"]["engine_version"]
        raise HTTPException(
            status_code=422,
            detail=f"engine {engine}, which produced this result, did not measure {outcome!r}",
        )
    try:
        comparison = compare_outcome(result, outcome, alpha, paired)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {
        "outcome": outcome,
        "declared_in_advance": outcome == result["spec"]["primary_outcome"],
        "comparison": comparison,
        "survival": compare_survival(result, alpha),
        "dynamics": compare_dynamics(result),
    }


@router.get("/experiments/{experiment_id}/export")
def export_experiment(
    experiment_id: int,
    request: Request,
    format: str = Query("json", pattern="^(json|csv)$"),
) -> Response:
    result = _finished(request, experiment_id)
    stem = re.sub(r"[^a-z0-9]+", "-", result["spec"]["name"].lower()).strip("-") or "experiment"
    if format == "csv":
        return Response(
            to_csv(result),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{stem}.csv"'},
        )
    return Response(
        json.dumps(result),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{stem}.json"'},
    )


# The report is a document, not an application: it may style itself and nothing else.
REPORT_POLICY = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"


@router.get("/experiments/{experiment_id}/report", summary="The experiment as a printable page")
def report_experiment(
    experiment_id: int,
    request: Request,
    alpha: float = Query(0.05, gt=0, lt=1),
    paired: bool = Query(False, description="Compare two conditions seed by seed."),
) -> Response:
    result = _finished(request, experiment_id)
    try:
        page = render_report(result, alpha, paired)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return Response(
        page,
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Security-Policy": REPORT_POLICY,
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        },
    )


@router.post("/experiments/{experiment_id}/cancel")
def cancel_experiment(experiment_id: int, request: Request) -> dict[str, Any]:
    jobs = _jobs(request)
    if jobs.store.get(experiment_id) is None:
        raise HTTPException(status_code=404, detail="no such experiment")
    if not jobs.cancel(experiment_id):
        raise HTTPException(status_code=409, detail="the experiment is not running")
    return {"cancelling": True}


@router.delete("/experiments/{experiment_id}", status_code=204)
def delete_experiment(experiment_id: int, request: Request) -> Response:
    jobs = _jobs(request)
    jobs.cancel(experiment_id)
    if not jobs.store.delete(experiment_id):
        raise HTTPException(status_code=404, detail="no such experiment")
    return Response(status_code=204)


@router.post("/analysis/compare")
def compare(body: CompareRequest) -> dict[str, Any]:
    """The guided comparison on values supplied by the client, one per independent run."""
    if len(body.groups) > MAX_GROUPS or any(len(v) > MAX_VALUES for v in body.groups.values()):
        raise HTTPException(status_code=422, detail="too many conditions or values")
    try:
        return compare_groups(body.groups, body.outcome, body.alpha, body.paired)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
