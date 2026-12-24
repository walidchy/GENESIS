"""Headless command line: run a simulation without the web stack.

    python -m app.cli run --preset first-life --ticks 2000
    python -m app.cli run --preset neural-minds --ticks 5000 --out run.json
    python -m app.cli presets

A run builds the engine from a preset (optionally overridden by ``--seed`` or a JSON
``--config`` file), advances it, prints periodic progress and a final summary, and can write
the full metrics history to JSON. The CLI imports only the engine, so it is a faithful way to
reproduce and inspect a run outside the server.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.simulation.config import SimulationConfig
from app.simulation.engine import Engine
from app.simulation.presets import get_preset, list_presets


def _build_config(args: argparse.Namespace) -> SimulationConfig:
    config = get_preset(args.preset).config if args.preset else SimulationConfig()
    overrides: dict = {}
    if args.config:
        overrides = json.loads(Path(args.config).read_text(encoding="utf-8"))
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


def _presets(_: argparse.Namespace) -> int:
    for preset in list_presets():
        print(f"{preset.slug:<20} {preset.title:<22} {preset.question}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="genesis", description="GENESIS artificial-life engine.")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run a simulation headless")
    run.add_argument("--preset", help="start from a named preset (see 'presets')")
    run.add_argument("--ticks", type=int, default=1000, help="number of ticks to simulate")
    run.add_argument("--seed", type=int, default=None, help="override the master seed")
    run.add_argument("--config", help="JSON file of config overrides")
    run.add_argument("--interval", type=int, default=100, help="ticks between progress lines")
    run.add_argument("--out", help="write the metrics history to this JSON file")
    run.add_argument("--quiet", action="store_true", help="print nothing but errors")
    run.set_defaults(func=_run)

    presets = sub.add_parser("presets", help="list the available presets")
    presets.set_defaults(func=_presets)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
