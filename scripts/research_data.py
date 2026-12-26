"""Put the per-run table of a finished experiment next to the research notes.

    cd backend
    .\\.venv\\Scripts\\python ..\\scripts\\research_data.py RESULT.json --design food-supply

``RESULT.json`` is a result file written by ``app.cli experiment``, for instance
``..\\experiments\\output\\food-supply.json``; ``--design`` names the file in ``experiments/``
that the result was run from.

Writes ``docs/research/data/<name>.csv``, one row per run: condition, seed, the tick at which
the population died out if it did, the SHA-256 of the state the run ended in, and every
outcome. It also records in ``docs/research/data/manifest.json`` where the table came from:
the design file and a digest of the design as it was run, the engine version and commit, and
the Python, NumPy and platform the runs were made on.

``scripts/verify_research.py`` reads that record to make some of the runs again and compare
their state hashes with the published ones.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from app.experiments.runner import to_csv
from app.experiments.spec import ExperimentSpec

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "research" / "data"
MANIFEST = "manifest.json"


def design_digest(spec: dict) -> str:
    """SHA-256 of a design in canonical form: the same design gives the same digest. O(size)."""
    canonical = json.dumps(spec, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def read_manifest(data_dir: Path) -> dict[str, dict]:
    path = data_dir / MANIFEST
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def publish(result: dict, name: str, design: Path, data_dir: Path, root: Path = ROOT) -> dict:
    """Write the table of ``result`` and its manifest entry; returns the entry.

    Refuses a result whose design is not the one in ``design``, or whose runs were made from
    source files that differed from their commit: such a table could not be made again.
    Linear in the number of runs.
    """
    spec = ExperimentSpec.model_validate_json(design.read_text(encoding="utf-8"))
    digest = design_digest(result["spec"])
    if digest != design_digest(spec.model_dump(mode="json")):
        raise ValueError(f"{design.name} is not the design this result was run from")
    provenance = result["provenance"]
    if provenance.get("source_modified"):
        raise ValueError("the runs were made from source files that differ from their commit")
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / f"{name}.csv").write_text(to_csv(result), encoding="utf-8", newline="\n")
    entry = {
        "design": design.resolve().relative_to(root.resolve()).as_posix(),
        "design_digest": digest,
        "engine_version": provenance["engine_version"],
        "git_commit": provenance.get("git_commit"),
        "result_version": result["result_version"],
        "python": provenance["python"],
        "numpy": provenance["numpy"],
        "platform": provenance["platform"],
        "conditions": len(result["conditions"]),
        "seeds": len(result["spec"]["seeds"]),
        "ticks": result["spec"]["ticks"],
        "runs": len(result["runs"]),
        "extinct": sum(run["extinct_at"] is not None for run in result["runs"]),
    }
    manifest = read_manifest(data_dir)
    manifest[name] = entry
    text = json.dumps(dict(sorted(manifest.items())), indent=2, ensure_ascii=False) + "\n"
    (data_dir / MANIFEST).write_text(text, encoding="utf-8", newline="\n")
    return entry


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("result", help="result file written by 'app.cli experiment' (JSON)")
    parser.add_argument("--design", required=True, help="stem of the design in experiments/")
    parser.add_argument("--name", help="name of the table (default: the design's)")
    parser.add_argument("--out", default=str(DATA))
    args = parser.parse_args()

    result = json.loads(Path(args.result).read_text(encoding="utf-8"))
    name = args.name or args.design
    design = ROOT / "experiments" / f"{args.design}.json"
    entry = publish(result, name, design, Path(args.out))
    print(
        f"wrote {name}.csv: {entry['runs']} runs, engine {entry['engine_version']}, "
        f"commit {(entry['git_commit'] or 'unknown')[:7]}"
    )


if __name__ == "__main__":
    main()
