"""The engine must stay independent of the web and persistence stack.

Every module under the engine packages may import only NumPy, Pydantic and the standard
library (plus other engine packages). Importing FastAPI, SQLAlchemy, websockets, or anything
under ``app.api`` / ``app.persistence`` / ``app.realtime`` would couple the simulation to the
server and is rejected here. This keeps the engine headless-testable and runnable from the CLI.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ENGINE_PACKAGES = (
    "simulation",
    "environment",
    "organisms",
    "genetics",
    "neural",
    "evolution",
    "learning",
    "analytics",
    "experiments",
)
FORBIDDEN_PREFIXES = (
    "fastapi",
    "starlette",
    "sqlalchemy",
    "alembic",
    "websockets",
    "uvicorn",
    "httpx",
    "app.api",
    "app.persistence",
    "app.realtime",
    "app.core",  # settings/logging belong to the web app, not the pure engine
)

APP = Path(__file__).resolve().parents[2] / "app"


def _engine_modules() -> list[Path]:
    files: list[Path] = []
    for package in ENGINE_PACKAGES:
        files.extend(sorted((APP / package).rglob("*.py")))
    return files


def _imported_names(tree: ast.AST) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


@pytest.mark.parametrize("path", _engine_modules(), ids=lambda p: str(p.relative_to(APP)))
def test_engine_module_has_no_web_dependency(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    where = path.relative_to(APP)
    for name in _imported_names(tree):
        for prefix in FORBIDDEN_PREFIXES:
            clashes = name == prefix or name.startswith(prefix + ".")
            assert not clashes, f"{where} imports {name!r}, coupling the engine to the web stack"


def test_every_engine_package_is_scanned() -> None:
    # Guard against a silently empty scan if a package is renamed.
    assert len(_engine_modules()) >= 6
