"""Make some runs of a published experiment again and compare their state hashes.

    cd backend
    .\\.venv\\Scripts\\python ..\\scripts\\verify_research.py food-supply
    .\\.venv\\Scripts\\python ..\\scripts\\verify_research.py --all --cells 2

Every table in ``docs/research/data`` lists, for each run, the SHA-256 of the state that run
ended in. This script picks ``--cells`` runs spread evenly over a table (``0`` for all of
them), builds each world from the design file exactly as the experiment runner does, steps it
headless to its last tick, and compares the hash it gets with the published one.

A match means the published number can be made again from the code as it stands. That is
promised for the same engine version, platform and NumPy version; the script says which of
those differ from the ones the table was made with. A design file that was edited after its
runs is reported and not run: its table no longer belongs to it.

Exit code 0 when every run that was made again matches, 1 otherwise.
"""

from __future__ import annotations

import argparse
import csv
import platform
import sys
import time
from pathlib import Path

import numpy as np

from app.experiments.spec import ExperimentSpec
from app.simulation.engine import Engine
from app.version import ENGINE_VERSION

sys.path.insert(0, str(Path(__file__).resolve().parent))
from research_data import DATA, ROOT, design_digest, read_manifest


def spread(rows: int, cells: int) -> list[int]:
    """``cells`` row numbers spread evenly over ``rows``, ends included; all when 0. O(cells)."""
    if cells <= 0 or cells >= rows:
        return list(range(rows))
    if cells == 1:
        return [rows // 2]
    return sorted({round(i * (rows - 1) / (cells - 1)) for i in range(cells)})


def environment() -> dict[str, str]:
    return {
        "engine_version": ENGINE_VERSION,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.platform(),
    }


def differences(entry: dict) -> list[str]:
    """What differs between here and where the table was made, in words."""
    now = environment()
    return [
        f"{key.replace('_', ' ')}: the table was made with {entry[key]}, this is {value}"
        for key, value in now.items()
        if entry.get(key) != value
    ]


def verify(name: str, entry: dict, cells: int, data_dir: Path = DATA, root: Path = ROOT) -> dict:
    """Make ``cells`` runs of one published table again.

    Returns ``{"name", "status", "rows", "notes"}`` where status is ``"match"``,
    ``"mismatch"`` or ``"design changed"`` and each row holds the condition, the seed, the
    published and the new hash, whether they agree and the seconds the run took.
    Cost: the runs that are made again.
    """
    spec = ExperimentSpec.model_validate_json((root / entry["design"]).read_text("utf-8"))
    notes = differences(entry)
    if design_digest(spec.model_dump(mode="json")) != entry["design_digest"]:
        notes.append(f"{entry['design']} was edited after these runs were made")
        return {"name": name, "status": "design changed", "rows": [], "notes": notes}
    with (data_dir / f"{name}.csv").open(encoding="utf-8", newline="") as file:
        published = list(csv.DictReader(file))
    configs = {(label, seed): config for label, seed, config in spec.configs()}
    rows = []
    for index in spread(len(published), cells):
        row = published[index]
        key = (row["condition"], int(row["seed"]))
        started = time.perf_counter()
        engine = Engine(configs[key])
        for _ in range(spec.ticks):
            engine.step()
        new = engine.state_hash()
        rows.append(
            {
                "condition": key[0],
                "seed": key[1],
                "published": row["state_hash"],
                "new": new,
                "same": new == row["state_hash"],
                "seconds": round(time.perf_counter() - started, 1),
            }
        )
    status = "match" if all(row["same"] for row in rows) else "mismatch"
    return {"name": name, "status": status, "rows": rows, "notes": notes}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", help="tables to check (see the manifest)")
    parser.add_argument("--all", action="store_true", help="check every table in the manifest")
    parser.add_argument("--cells", type=int, default=3, help="runs per table; 0 for every run")
    args = parser.parse_args()

    manifest = read_manifest(DATA)
    names = sorted(manifest) if args.all else args.names
    if not names:
        parser.error("name a table or pass --all; the manifest has: " + ", ".join(manifest))
    unknown = [name for name in names if name not in manifest]
    if unknown:
        parser.error("not in the manifest: " + ", ".join(unknown))

    failed = False
    for name in names:
        report = verify(name, manifest[name], args.cells)
        made = len(report["rows"])
        print(f"{name}: {report['status']} ({made} of {manifest[name]['runs']} runs made again)")
        for row in report["rows"]:
            verdict = "same" if row["same"] else "DIFFERENT"
            print(
                f"  {row['condition']}, seed {row['seed']}: {verdict} "
                f"{row['new'][:16]} in {row['seconds']} s"
            )
        for note in report["notes"]:
            print(f"  note: {note}")
        failed = failed or report["status"] != "match"
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
