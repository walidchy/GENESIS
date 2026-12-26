"""Headless command line: run a simulation without the web stack.

    python -m app.cli run --preset first-life --ticks 2000
    python -m app.cli run --preset neural-minds --ticks 5000 --out run.json
    python -m app.cli presets
    python -m app.cli experiment ../experiments/food-supply.json

A run builds the engine from a preset (optionally overridden by ``--seed`` or a JSON
``--config`` file), advances it, prints periodic progress and a final summary, and can write
the full metrics history to JSON. The CLI imports only the engine (plus the helper that reads
the git commit for an experiment's provenance), so it is a faithful way to reproduce and
inspect a run outside the server.

An experiment file is an :class:`~app.experiments.spec.ExperimentSpec` as JSON. Every
(condition, seed) cell runs in its own process; the result, one CSV row per run and a printable
report are written to ``--out`` and the declared primary outcome is compared across conditions.

A file that cannot be read or that the engine does not accept ends the command with status 2
and one line per problem, naming the setting at fault. A stack trace is kept for real faults.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from pydantic import ValidationError

from app.core.buildinfo import git_commit, source_modified
from app.experiments.dynamics import compare_dynamics
from app.experiments.report import render_report
from app.experiments.runner import (
    compare_outcome,
    compare_survival,
    design_cautions,
    run_experiment,
    to_csv,
)
from app.experiments.spec import ExperimentSpec
from app.simulation.config import SimulationConfig
from app.simulation.engine import Engine
from app.simulation.presets import get_preset, list_presets


class UsageError(Exception):
    """Something the caller gave is unusable; the message is all they need to see."""


def _read_json(path: str, what: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as error:
        raise UsageError(f"cannot read the {what} {path!r}: {error.strerror}") from error


def _build_config(args: argparse.Namespace) -> SimulationConfig:
    config = get_preset(args.preset).config if args.preset else SimulationConfig()
    overrides: dict = {}
    if args.config:
        try:
            overrides = json.loads(_read_json(args.config, "config file"))
        except json.JSONDecodeError as error:
            raise UsageError(f"the config file {args.config!r} is not JSON: {error}") from error
        if not isinstance(overrides, dict):
            raise UsageError(f"the config file {args.config!r} must hold a JSON object")
    if args.seed is not None:
        overrides["seed"] = args.seed
    return config.with_overrides(overrides) if overrides else config


def _run(args: argparse.Namespace) -> int:
    config = _build_config(args)
    engine = Engine(config)
    if not args.quiet:
        kind = config.organisms.controller
        print(f"GENESIS — {config.name!r}  seed={config.seed}  controller={kind}")
        print(f"{'tick':>7}  {'pop':>6}  {'food':>6}  {'births':>7}  {'deaths':>7}  {'gen':>4}")
    for _ in range(args.ticks):
        engine.step()
        if not args.quiet and engine.tick % args.interval == 0:
            m = engine.latest
            print(
                f"{engine.tick:>7}  {m['population']:>6}  {m['food']:>6}  "
                f"{m['births']:>7}  {m['deaths']:>7}  {m['max_generation']:>4}"
            )
        if len(engine.population) == 0 and engine.tick > 1:
            if not args.quiet:
                print(f"Extinction at tick {engine.tick}.")
            break
    _summary(engine, args.quiet)
    if args.out:
        Path(args.out).write_text(json.dumps(engine.history, indent=2), encoding="utf-8")
        if not args.quiet:
            print(f"Wrote {len(engine.history)} metric samples to {args.out}")
    return 0


def _summary(engine: Engine, quiet: bool) -> None:
    if quiet:
        return
    m = engine.latest
    print("\nFinal:")
    print(f"  population      {m['population']}")
    print(f"  generations     up to {m['max_generation']}  ({m['lineages']} lineages alive)")
    print(f"  births / deaths {engine.born_total} / {engine.dead_total}  {m['deaths_by_cause']}")
    print(f"  diversity       {m['mean_pairwise_distance']:.3f} (mean pairwise genetic distance)")


def _experiment(args: argparse.Namespace) -> int:
    spec = ExperimentSpec.model_validate_json(_read_json(args.spec, "experiment file"))
    say = (lambda *_: None) if args.quiet else print
    say(f"GENESIS experiment — {spec.name!r}")
    if spec.question:
        say(f"  question: {spec.question}")
    say(f"  {len(spec.conditions)} conditions × {len(spec.seeds)} seeds × {spec.ticks} ticks")

    def progress(done: int, total: int) -> None:
        if not args.quiet:
            print(f"\r  runs finished: {done}/{total}", end="", flush=True)

    result = run_experiment(
        spec,
        workers=args.workers,
        on_progress=progress,
        git_commit=git_commit(),
        source_modified=source_modified(),
    )
    say(
        f"\n  {result['provenance']['wall_seconds']} s on {result['provenance']['workers']} workers"
    )

    outcome = spec.primary_outcome
    meta = result["outcomes"][outcome]
    say(f"\n  {meta['label']} ({meta['unit'] or 'no unit'})")
    say(f"  {'condition':<22} {'n':>3} {'mean':>10} {'95% CI':>22} {'sd':>9} {'extinct':>8}")
    for condition in result["conditions"]:
        s = condition["outcomes"][outcome]
        interval = f"{s['ci_low']:.4g} to {s['ci_high']:.4g}"
        say(
            f"  {condition['label']:<22} {s['n']:>3} {s['mean']:>10.4g} {interval:>22} "
            f"{s['sd']:>9.4g} {condition['extinctions']:>8}"
        )
    paired = args.paired and len(spec.conditions) == 2
    if len(spec.conditions) == 1 or len(spec.seeds) == 1:
        for caution in design_cautions(result):
            say(f"  caution: {caution}")
    else:
        report = compare_outcome(result, outcome, args.alpha, paired)
        result["analysis"] = {
            "primary": report,
            "survival": compare_survival(result, args.alpha),
            "dynamics": compare_dynamics(result),
        }
        say(f"\n  H0: {report['hypotheses']['null']}")
        say(f"  H1: {report['hypotheses']['alternative']}")
        say(f"  {report['interpretation']}")
        for caution in report["cautions"]:
            say(f"  caution: {caution}")
        say(f"  survival: {result['analysis']['survival']['interpretation']}")
        if result["analysis"]["dynamics"] is not None:
            say(f"  hunters and grazers: {result['analysis']['dynamics']['interpretation']}")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^a-z0-9]+", "-", spec.name.lower()).strip("-") or "experiment"
    (out / f"{stem}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    (out / f"{stem}.csv").write_text(to_csv(result), encoding="utf-8")
    (out / f"{stem}.html").write_text(render_report(result, args.alpha, paired), encoding="utf-8")
    say(f"\n  wrote {out / (stem + '.json')}, {stem}.csv and the report {stem}.html")
    return 0


def _presets(_: argparse.Namespace) -> int:
    for preset in list_presets():
        print(f"{preset.slug:<20} {preset.title:<22} {preset.question}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="genesis", description="GENESIS artificial-life engine.")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run a simulation headless")
    run.add_argument(
        "--preset",
        choices=[preset.slug for preset in list_presets()],
        metavar="PRESET",
        help="start from a named preset (see 'presets')",
    )
    run.add_argument("--ticks", type=int, default=1000, help="number of ticks to simulate")
    run.add_argument("--seed", type=int, default=None, help="override the master seed")
    run.add_argument("--config", help="JSON file of config overrides")
    run.add_argument("--interval", type=int, default=100, help="ticks between progress lines")
    run.add_argument("--out", help="write the metrics history to this JSON file")
    run.add_argument("--quiet", action="store_true", help="print nothing but errors")
    run.set_defaults(func=_run)

    experiment = sub.add_parser("experiment", help="run a multi-seed experiment from a file")
    experiment.add_argument("spec", help="experiment file (JSON)")
    experiment.add_argument("--out", default="../experiments/output", help="output directory")
    experiment.add_argument("--workers", type=int, default=None, help="worker processes")
    experiment.add_argument("--alpha", type=float, default=0.05, help="significance level")
    experiment.add_argument("--paired", action="store_true", help="compare seed by seed")
    experiment.add_argument("--quiet", action="store_true", help="print nothing but errors")
    experiment.set_defaults(func=_experiment)

    presets = sub.add_parser("presets", help="list the available presets")
    presets.set_defaults(func=_presets)
    return parser


def main(argv: list[str] | None = None) -> int:
    # Reports contain characters such as η and χ; a legacy console code page must not crash.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and (stream.encoding or "").lower() != "utf-8":
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except UsageError as error:
        print(f"genesis: {error}", file=sys.stderr)
    except ValidationError as error:
        print(f"genesis: {error.error_count()} setting(s) not accepted", file=sys.stderr)
        for issue in error.errors():
            where = ".".join(str(part) for part in issue["loc"]) or "(file)"
            print(f"  {where}: {issue['msg']}", file=sys.stderr)
    return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
