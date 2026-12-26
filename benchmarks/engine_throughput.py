"""Engine throughput on this machine: ticks per second by world, and where the time goes.

    cd backend
    .\\.venv\\Scripts\\python ..\\benchmarks\\engine_throughput.py
    .\\.venv\\Scripts\\python ..\\benchmarks\\engine_throughput.py --presets first-life --profile
    .\\.venv\\Scripts\\python ..\\benchmarks\\engine_throughput.py --sizes 250 500 1000 2000 4000

Each world is warmed up for ``--warmup`` ticks, so that its population has left the founding
transient, and is then timed over ``--ticks`` further ticks in ten windows. The engine runs
alone in one process, with no server and no browser: the figure is a ceiling for a live
session, not what a browser shows.

Two clocks are reported. Wall time is what a person waits. Processor time is what this process
itself used, which other programs on the machine inflate far less. The output states the
machine and how busy it was before the run, because a throughput figure without them cannot be
compared with anything.

``--sizes`` adds a second table: one world stretched or shrunk to hold a given number of
organisms at the same density, which shows how the time of a tick grows with the population.
Those worlds are timed before anyone is old enough to reproduce, so the head count stays close
to the one asked for (a few founders die on harsh ground); the table gives the count measured.
The processor clock is left out of that table: on Windows it advances in steps of 15.6 ms,
which is coarser than the short windows timed there.

Nothing here is asserted: this script measures, it does not pass or fail.
"""

from __future__ import annotations

import argparse
import cProfile
import ctypes
import os
import platform
import pstats
import statistics
import sys
import time

import numpy as np

from app.simulation.config import SimulationConfig
from app.simulation.engine import Engine
from app.simulation.presets import get_preset, list_presets
from app.version import ENGINE_VERSION

WINDOWS = 10
DEFAULT_PRESETS = ("first-life", "neural-minds", "predator-prey", "instinct-and-learning")
# Organisms per square unit in a settled `first-life` world: about 870 on its 1000 x 1000 field.
SETTLED_DENSITY = 870 / 1_000_000
SIZED_WARMUP, SIZED_TICKS = 40, 100  # together below the age of first reproduction


def _system_times() -> tuple[int, int] | None:
    """(idle, total) processor time of the whole machine, in 100 ns units. Windows only."""
    if sys.platform != "win32":
        return None
    idle, kernel, user = ctypes.c_uint64(), ctypes.c_uint64(), ctypes.c_uint64()
    ok = ctypes.windll.kernel32.GetSystemTimes(
        ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
    )
    # Kernel time includes idle time.
    return (idle.value, kernel.value + user.value) if ok else None


def machine_load(seconds: float = 1.0) -> str:
    """How busy the machine is with other programs, sampled before the benchmark starts."""
    before = _system_times()
    if before is None:
        if hasattr(os, "getloadavg"):
            return f"load average {os.getloadavg()[0]:.2f} over {os.cpu_count()} logical processors"
        return "not measured on this platform"
    time.sleep(seconds)
    after = _system_times()
    if after is None or after[1] == before[1]:
        return "not measured"
    busy = 1.0 - (after[0] - before[0]) / (after[1] - before[1])
    return f"{100 * busy:.0f}% of {os.cpu_count()} logical processors busy"


def sized(organisms: int) -> SimulationConfig:
    """`first-life` stretched or shrunk to hold ``organisms`` at its settled density.

    The field, the food on it, the regrowth and the rocks all scale with the area, so every
    organism has as many neighbours and as much food in sight as in the settled preset.
    """
    base = get_preset("first-life").config
    side = (organisms / SETTLED_DENSITY) ** 0.5
    scale = side * side / (base.world.width * base.world.height)
    data = base.model_dump()
    data["world"].update(
        width=side, height=side, obstacle_count=round(base.world.obstacle_count * scale)
    )
    data["resources"].update(
        initial_food=round(base.resources.initial_food * scale),
        max_food=round(base.resources.max_food * scale),
        regen_rate=base.resources.regen_rate * scale,
    )
    data["organisms"].update(initial_population=organisms, max_population=2 * organisms)
    return SimulationConfig.model_validate(data)


def measure(slug: str, warmup: int, ticks: int, config: SimulationConfig | None = None) -> dict:
    """Warm one world up, then time it. Complexity: linear in ``warmup + ticks``."""
    engine = Engine(config or get_preset(slug).config)
    engine.run(warmup)
    per_window = max(1, ticks // WINDOWS)
    wall, cpu, organisms, food = [], [], [], []
    for _ in range(WINDOWS):
        if len(engine.population) == 0:
            break
        wall_start, cpu_start = time.perf_counter(), time.process_time()
        engine.run(per_window)
        wall.append((time.perf_counter() - wall_start) / per_window)
        cpu.append((time.process_time() - cpu_start) / per_window)
        organisms.append(len(engine.population))
        food.append(engine.food.count)
    return {
        "slug": slug,
        "controller": engine.config.organisms.controller,
        "windows": len(wall),
        "organisms": statistics.fmean(organisms) if organisms else 0.0,
        "food": statistics.fmean(food) if food else 0.0,
        "wall_ms": 1000 * statistics.median(wall) if wall else float("nan"),
        "wall_ms_low": 1000 * min(wall) if wall else float("nan"),
        "wall_ms_high": 1000 * max(wall) if wall else float("nan"),
        "cpu_ms": 1000 * statistics.median(cpu) if cpu else float("nan"),
    }


def profile(slug: str, warmup: int, ticks: int, rows: int = 14) -> None:
    """Print the functions one world spends its time in (profiling slows every call down)."""
    engine = Engine(get_preset(slug).config)
    engine.run(warmup)
    profiler = cProfile.Profile()
    profiler.enable()
    engine.run(ticks)
    profiler.disable()
    stats = pstats.Stats(profiler)
    total = stats.total_tt  # type: ignore[attr-defined]
    print(
        f"\n### Where the time goes: `{slug}`, {ticks} ticks, {len(engine.population)} organisms\n"
    )
    print("| Share of time | Calls | Function |")
    print("|---:|---:|---|")
    entries = sorted(stats.stats.items(), key=lambda item: -item[1][2])  # type: ignore[attr-defined]
    for (path, _line, name), (_cc, calls, own, _cum, _callers) in entries[:rows]:
        module = os.path.basename(path) if path != "~" else "built-in"
        print(f"| {100 * own / total:.1f}% | {calls} | `{name}` ({module}) |")


def main() -> None:
    known = [preset.slug for preset in list_presets()]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--presets", nargs="+", default=list(DEFAULT_PRESETS), choices=known)
    parser.add_argument("--warmup", type=int, default=600)
    parser.add_argument("--ticks", type=int, default=400)
    parser.add_argument("--profile", action="store_true", help="also profile the first world")
    parser.add_argument(
        "--sizes", nargs="*", type=int, default=[], help="head counts for the scaling table"
    )
    args = parser.parse_args()

    print(f"- Machine: {platform.processor() or platform.machine()}, {platform.platform()}")
    print(f"- Load from other programs before the run: {machine_load()}")
    print(f"- Python {platform.python_version()}, NumPy {np.__version__}, engine {ENGINE_VERSION}")
    print(f"- Each world: {args.warmup} ticks of warm-up, then {args.ticks} ticks timed\n")
    print(
        "| World | Controller | Organisms | Food | ms per tick (wall) | lowest to highest "
        "| ms per tick (processor) | Ticks per second |"
    )
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    for slug in args.presets:
        row = measure(slug, args.warmup, args.ticks)
        if not row["windows"]:
            print(f"| `{slug}` | {row['controller']} | died out during warm-up | | | | | |")
            continue
        print(
            f"| `{slug}` | {row['controller']} | {row['organisms']:.0f} | {row['food']:.0f} "
            f"| {row['wall_ms']:.2f} | {row['wall_ms_low']:.2f} to {row['wall_ms_high']:.2f} "
            f"| {row['cpu_ms']:.2f} | {1000 / row['wall_ms']:.0f} |"
        )
    if args.sizes:
        print(
            f"\n### Time of a tick against the population\n\n`first-life` resized to hold each "
            f"head count at {SETTLED_DENSITY * 1e6:.0f} organisms per million square units; "
            f"{SIZED_WARMUP} ticks of warm-up, {SIZED_TICKS} timed.\n"
        )
        print(
            "| Organisms | Field side (u) | ms per tick (wall) | lowest to highest "
            "| Ticks per second | Microseconds per organism |"
        )
        print("|---:|---:|---:|---:|---:|---:|")
        for organisms in args.sizes:
            config = sized(organisms)
            row = measure("first-life", SIZED_WARMUP, SIZED_TICKS, config)
            print(
                f"| {row['organisms']:.0f} | {config.world.width:.0f} | {row['wall_ms']:.2f} "
                f"| {row['wall_ms_low']:.2f} to {row['wall_ms_high']:.2f} "
                f"| {1000 / row['wall_ms']:.0f} | {1000 * row['wall_ms'] / row['organisms']:.1f} |"
            )
    if args.profile:
        profile(args.presets[0], args.warmup, args.ticks)


if __name__ == "__main__":
    main()
