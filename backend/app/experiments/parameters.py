"""A catalogue of every tunable parameter, generated from the validated config model.

The experiment form offers exactly what the engine accepts: paths, bounds, choices and
descriptions are read from the Pydantic fields, so the catalogue cannot drift from the code.
"""

from __future__ import annotations

from typing import Any, Literal, get_args, get_origin

from pydantic import BaseModel

from app.simulation.config import SimulationConfig

# Not experimental factors: identity, bookkeeping and the seed (which the design owns).
EXCLUDED = ("config_version", "name", "seed", "max_ticks", "events", "metrics.")


def _bounds(field: Any) -> tuple[float | None, float | None]:
    low = high = None
    for constraint in field.metadata:
        for name in ("ge", "gt"):
            if getattr(constraint, name, None) is not None:
                low = getattr(constraint, name)
        for name in ("le", "lt"):
            if getattr(constraint, name, None) is not None:
                high = getattr(constraint, name)
    return low, high


def describe_parameters(config: SimulationConfig | None = None) -> list[dict[str, Any]]:
    """Every scalar parameter with its dotted path, current value, bounds and description."""
    found: list[dict[str, Any]] = []

    def walk(model: BaseModel, prefix: str) -> None:
        for name, field in type(model).model_fields.items():
            path = prefix + name
            if path.startswith(EXCLUDED):
                continue
            value = getattr(model, name)
            if isinstance(value, BaseModel):
                walk(value, path + ".")
                continue
            if isinstance(value, bool):
                kind = "boolean"
            elif isinstance(value, int):
                kind = "integer"
            elif isinstance(value, float):
                kind = "number"
            elif isinstance(value, str) and get_origin(field.annotation) is Literal:
                kind = "choice"
            else:
                continue
            low, high = _bounds(field)
            found.append(
                {
                    "path": path,
                    "group": path.split(".")[0],
                    "kind": kind,
                    "value": value,
                    "minimum": low,
                    "maximum": high,
                    "choices": list(get_args(field.annotation)) if kind == "choice" else None,
                    "description": field.description or "",
                }
            )

    walk(config or SimulationConfig(), "")
    return found
