# Performance of the engine

How fast the simulation runs on the machine it was built for, measured, with the conditions
of the measurement. These are numbers for one laptop on one day. They are here so that a
change which makes the engine slower can be noticed, and so that a feature is costed before
it is called cheap.

**In short.** The preset worlds run at 200 to 730 ticks per second with the engine alone. The
time of a tick grows in proportion to the population, about 2.7 microseconds per organism
plus a fixed 0.7 ms, and one process keeps 60 ticks per second up to about 4,000 organisms.
Two fifths of that time is spent finding neighbours.

## What was measured, and on what

| | |
|---|---|
| Machine | Intel Core i5, 12th generation (family 6, model 154), 12 logical processors, 16 GB RAM, no dedicated GPU |
| System | Windows 11 (10.0.26300), Python 3.13.2, NumPy 2.5.5 |
| Engine | 0.3.0, headless, one process, no server and no browser |
| Script | [`benchmarks/engine_throughput.py`](../../benchmarks/engine_throughput.py) |
| Date | 26 December 2026 |
| Other load | 22% of the logical processors were busy with other programs when the run started |

The figure is a ceiling for a live session, not what a browser shows: publishing frames over
the WebSocket and drawing them are not in it. The machine was not idle, so the wall-clock
times are slightly pessimistic. Two earlier runs the same day, at 7% and 12% of other load,
gave figures within 6% of the ones below.

## The preset worlds

Each world is warmed up for 600 ticks, so that its population has left the founding
transient, then timed over 400 ticks in ten windows. The time given is the median window.

| World | Controller | Organisms | Food | ms per tick (wall) | lowest to highest | ms per tick (processor) | Ticks per second |
|---|---|---:|---:|---:|---:|---:|---:|
| `first-life` | rule | 867 | 130 | 3.65 | 3.16 to 5.09 | 3.71 | 274 |
| `neural-minds` | neural | 925 | 764 | 4.39 | 3.20 to 6.27 | 4.10 | 228 |
| `predator-prey` | rule | 361 | 322 | 3.01 | 2.67 to 3.32 | 3.12 | 332 |
| `instinct-and-learning` | hybrid | 183 | 59 | 1.39 | 1.25 to 1.50 | 1.37 | 721 |
| `living-planet` | rule | 800 | 428 | 4.92 | 3.82 to 5.86 | 4.49 | 203 |
| `lifetime-learning` | qlearning | 174 | 59 | 1.37 | 1.29 to 1.87 | 1.17 | 731 |

Wall time is what a person waits; processor time is what the process itself used, which other
programs inflate far less. The two agree here, which says the measurement was not starved.

## Time of a tick against the population

One world, `first-life`, resized to hold a given number of organisms at the density of its
settled population (870 per million square units): the field, the food, the regrowth and the
rocks all scale with the area. Each size is timed over 100 ticks after 40 of warm-up, before
anyone is old enough to reproduce, so the head count stays close to the one asked for.

| Organisms | Field side (u) | ms per tick (wall) | lowest to highest | Ticks per second | Microseconds per organism |
|---:|---:|---:|---:|---:|---:|
| 112 | 379 | 1.18 | 1.05 to 1.43 | 846 | 10.6 |
| 249 | 536 | 1.37 | 1.27 to 1.58 | 732 | 5.5 |
| 494 | 758 | 2.02 | 1.94 to 2.31 | 496 | 4.1 |
| 963 | 1,072 | 3.20 | 2.81 to 3.37 | 312 | 3.3 |
| 1,938 | 1,516 | 6.00 | 5.02 to 7.39 | 167 | 3.1 |
| 3,956 | 2,144 | 14.97 | 13.93 to 15.45 | 67 | 3.8 |

From 250 to 2,000 organisms the time is close to a straight line: about 0.7 ms that does not
depend on the population, and about 2.7 microseconds for each organism on top. At 4,000 a
tick costs about a third more than the line predicts. A tick of 16.7 ms is 60 ticks per second,
which this machine reaches with about 4,000 organisms at this density.

The scaling is linear because neighbours are found with a spatial hash
([decision 0004](../decisions/0004-spatial-hashing.md)): each organism looks only into the
cells around it. Comparing every organism with every other would cost sixteen times as much
at four times the population.

An empty world (nobody alive, the food field full) costs about 4 microseconds per tick. A run
whose population has died out is therefore simulated to its last tick at almost no cost,
which is what the experiment runner does.

## Where the time goes

`first-life` profiled over 400 ticks with 1,109 organisms. Profiling slows every call down, so
the shares are a guide to where to look, not timings.

| Share of time | Calls | Function |
|---:|---:|---|
| 21.2% | 1,687 | `query` (spatial.py) |
| 10.6% | 12,140 | `ndarray.repeat` (NumPy) |
| 4.5% | 1,200 | `nearest` (spatial.py) |
| 4.2% | 2,074 | `first_per_query` (spatial.py) |
| 3.0% | 13,961 | `_clip` (NumPy) |
| 2.7% | 2,475 | `delta` (geometry.py) |
| 2.2% | 4,155 | `_broadcast_to` (NumPy) |
| 2.0% | 400 | `decide` (controllers.py) |
| 1.9% | 388 | `_spawn` (resources.py) |
| 1.6% | 1,613 | `ndarray.argsort` (NumPy) |

The neighbour search (`query`, `nearest`, `first_per_query` and the `repeat` calls, all of
which it makes) takes about two fifths of a tick. Deciding what to do is 2%. If the engine ever has to
be faster, the spatial index is where the time is.

## The same laptop on battery

Later the same day the laptop was running on battery (62% charge, Windows power plan
"Balanced"), and the browser tests showed worlds advancing far more slowly than the tables
above allow. The benchmark was run again:

| World | Organisms | ms per tick (wall) | lowest to highest | ms per tick (processor) | Ticks per second | Other load |
|---|---:|---:|---:|---:|---:|---:|
| `living-planet`, earlier (from the table above) | 800 | 4.92 | 3.82 to 5.86 | 4.49 | 203 | 22% |
| `living-planet`, on battery | 800 | 35.36 | 30.36 to 49.50 | 32.62 | 28 | 24% |

Seven times slower, with about the same load from other programs. The processor time rose
with the wall time, so the process was not waiting for anything: the processor itself was
running slower. To rule the code out, the commit the first table was measured on was timed
again in the same minutes as the current one, over the first 600 ticks of `living-planet`:
50.7 ticks per second for the old commit, 54.4 for the current one. The difference is in the
machine, not in the code. Whether the laptop was plugged in during the earlier measurement
was not recorded, so the power state is the likely cause and not an established one.

Two things follow. On battery a live world advances at a few tens of ticks per second at
most, whatever speed is asked for; the page shows the speed it measures, so it says so. And
a test must wait for a tick to be reached, never for a time: the first version of the browser
tests assumed a speed, and failed on battery for that reason alone.

## What a feature costs: memory

Costed before it was called cheap. The same world of about 960 organisms, with no memory and
with four remembered places each, three rounds each:

| Memory | ms per tick (wall), three rounds |
|---|---|
| off | 3.78, 3.77, 3.75 |
| four slots | 4.78, 4.41, 4.38 |

Four slots add 0.6 to 1.0 ms to a tick at this size, between 17% and 27%. A world with memory
switched off pays nothing for it: the store is not created, and the published runs made before
memory existed still end in the same state hashes
([research notes](README.md#checking-a-note)).

## What a feature costs: the sea and the sky

The 3D view used to draw the island alone on a dark ground. It now draws a sea to the horizon
and a sky, so most of the picture is covered by one more shader. Costed before it was kept:
the lab at 1440 by 900, `living-planet` paused at tick 0, drawn by the laptop's integrated
graphics (Intel UHD, Direct3D 11), with the browser's limit of 60 pictures per second lifted
so that the cost of a picture shows. Three readings of four seconds at each rendering level,
the old scene and the new one served by the development server and measured within the same
half hour, on mains power:

| Rendering level | Island alone | With the sea and the sky |
|---|---|---|
| 0, glow | 68.4, 66.3, 68.7 | 67.7, 67.9, 71.5 |
| 1, glow | 59.2, 68.2, 67.3 | 58.7, 73.7, 73.8 |
| 2, no glow | 68.8, 71.5, 71.3 | 73.1, 73.8, 73.9 |
| 3, no glow, 0.7 of the pixels each way | 72.5, 71.9, 72.5 | 74.0, 73.6, 73.6 |

No cost that this measurement can see. The rates sit between 66 and 74 pictures per second
whichever scene is drawn and almost whichever level, so something other than the scene sets
them here, and the readings of one cell differ by more than the two scenes do. What the table
supports is narrower than "free": on this machine the new scene stays above 60 pictures per
second at every level. It was measured at one window size and with the world paused. The
built application, measured afterwards with the script below, read 72 to 74 at every level.

## Experiments

A multi-seed experiment runs its worlds in separate worker processes
([decision 0010](../decisions/0010-runs-as-units-in-worker-processes.md)), so its wall time
falls with the number of processors until memory bandwidth or other work on the machine gets
in the way. The longest published experiment, 24 runs of 20,000 ticks
([the cost of a long life](cost-of-a-long-life.md)), took 11 minutes on 6 worker processes
while other work was running on the machine. That is an order of magnitude, not a benchmark:
the experiments in these notes were not run on a quiet machine, and their wall times are not
reported as performance.

## What this does not show

- **Frame rate.** Nothing here measures the browser. The renderer and the WebSocket have their
  own costs, and the simulation rate, the publication rate and the drawing rate are separate
  ([decision 0005](../decisions/0005-separate-simulation-and-rendering-rates.md)).
- **Other machines.** One laptop. A desktop processor or a different NumPy build will differ.
- **Power states in general.** One measurement on battery. How much slower depends on the
  charge, the power plan and the temperature of the machine, none of which was varied.
- **Variation between days.** Three runs on one day agree within 6%. That is the only
  estimate of the measurement's noise.
- **Denser worlds.** The scaling table holds the density fixed. A world packed more tightly
  puts more neighbours in every cell, and a tick then costs more per organism than the table
  says.
- **A regression test.** The script prints a table; it does not fail. Comparing two commits
  means running it on both, on the same machine, close together in time.

## Reproduce

```powershell
cd backend
.\.venv\Scripts\python ..\benchmarks\engine_throughput.py --presets first-life neural-minds predator-prey instinct-and-learning living-planet lifetime-learning --sizes 125 250 500 1000 2000 4000 --profile
```

The script prints the machine, the load from other programs before it starts, and the tables
above as Markdown.

The drawing rate of the 3D view, at each rendering level:

```powershell
cd frontend
npm run build
node scripts/framerate.mjs
```

It prints one row per level and the graphics adapter that drew them. To cost a change to the
scene, run it before the change and after it.
