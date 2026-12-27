# Performance of the engine

How fast the simulation runs on the machine it was built for, measured, with the conditions
of the measurement. These are numbers for one laptop on one day. They are here so that a
change which makes the engine slower can be noticed, and so that a feature is costed before
it is called cheap.

**In short.** The preset worlds run at 200 to 730 ticks per second with the engine alone. The
time of a tick grows in proportion to the population, about 2.7 microseconds per organism
plus a fixed 0.7 ms, and one process keeps 60 ticks per second up to about 4,000 organisms.
Two fifths of that time is spent finding neighbours. A browser that draws the 3D scene in
software slows the engine beside it tenfold, so such a browser is given the flat map. A page
that is slower than the stream of frames asks for them one at a time and is sent the latest,
so it shows a pause in half a second where it took three and a half.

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

## A browser that draws in software

A browser without graphics acceleration (a virtual machine, a remote desktop, acceleration
turned off in the settings, the Linux runner of continuous integration) still offers WebGL
and draws it with the processor. The browser tests failed on such a runner, and what such a
browser costs was measured on the laptop by starting the same browser with `--disable-gpu`.
The lab at 1440 by 900, `living-planet` at the highest speed, the scene at its lightest
rendering level, on mains power:

| | Scene, graphics processor | Scene, drawn in software | Flat map, same software browser |
|---|---|---|---|
| Engine, ticks per second | 39 | 4, between 1 and 9 from one second to the next | 66 |
| Frames the page received per second | 21 to 25 | 1 to 7 | 22 to 26 |
| Pictures drawn per second | 60 to 63 | 9 to 20 | 16 to 19 |
| Main thread held by tasks over 50 ms | none | 1.0 to 2.5 s in every second | none |
| A click on Pause was handled in | 87, 92 ms | 1.4, 1.9, 2.3 s | 89 ms |
| The page then said "paused" after | 40, 51 ms | 0.2, 0.6, 2.1 s | 94 ms |

The middle column is commit `0e49059`, the last one that drew the scene in software: three
runs of 12, 15 and 40 seconds. The other two are single runs of 12 seconds.

The surprise is the first row. The engine is a separate program, and it was the one that
slowed down. With timers put round the session's loop for this measurement (they are not in
the code), one batch of engine work took 31 to 33 ms beside the accelerated scene and 100 to
2,200 ms beside the software one, and the server's event loop woke 6 ms late on average in
the first case and 70 to 1,580 ms late in the second. It is not ordinary load: a second
Python process stepping the same world at the same moment took 10.3 ms per tick against 8.3 ms
alone, and 12 or 24 busy processes beside the accelerated scene left a batch at 31 to 44 ms.
Why the software renderer does this to a server whose work passes between two threads, and
not to one busy thread, was not established.

So the scene is no longer drawn in software: the page asks the browser first, and shows the
flat map where the answer is no
([decision 0013](../decisions/0013-the-scene-needs-graphics-acceleration.md)). That is the
third column. The browser test of a branch, which on four slow cores failed two times in
three after waiting two minutes for its world to reach tick 240, passes there in ten seconds.

The scene has a price where it is accelerated too. At the rendering level the laptop settles
on by itself, one run of twelve seconds read 14 to 32 engine ticks per second with the scene
(25 on average, 32 to 39 pictures per second) and 47 to 73 with the flat map (65 on average).
What takes the difference was not investigated.

The flat map had a waste of its own: it drew the whole world at every refresh of the screen,
whether or not a frame had arrived. It now draws only when the picture would differ. In Edge
started with `--disable-gpu`, at 1440 × 900 against the development server, ten seconds each
and one run of each:

| The flat map | Pictures per second | Main thread busy |
|---|---:|---:|
| Before, world paused | 60.1 | 28.0% |
| Before, world running | 60.1 | 28.3% |
| Now, world paused | 0.0 | 7.4% |
| Now, world running | 21.5 | 17.7% |

Both running worlds went from about tick 30 to tick 330 in those ten seconds, so the engine
was not what the saving bought here; the page's own thread was.

## A page slower than the stream

A page that could not keep up with thirty frames a second used to fall behind the engine, and
to go on falling. The session keeps one frame for each viewer, so that a viewer that reads
slowly is sent the latest. A browser does not read slowly: it takes every message off the
socket as it comes and hands them to the page one after another, so the frames the page had
no time for waited inside the browser, and the page showed each of them in turn.

The page now asks for each frame once it has dealt with the one before, and is sent the
latest ([decision 0014](../decisions/0014-a-page-asks-for-each-frame.md)). Measured on the
laptop with the page's processor made six times slower through the browser's developer
tools, the scene drawn by the graphics processor at 1440 by 900, `living-planet` at the
highest speed, three runs of twenty seconds each way:

| | Frames sent by the clock | Frames sent when the page asks |
|---|---|---|
| Furthest the page was behind the engine | 151, 128, 108 ticks | 23, 25, 28 ticks |
| Frames the page received | 260, 306, 302 | 148, 113, 197 |
| Pictures it drew | 100, 117, 110 | 242, 209, 344 |
| Ticks the engine advanced | 938, 1,049, 931 | 878, 897, 864 |
| A click on Pause was handled in | 3.1, 3.0, 3.3 s | 2.2, 1.0, 0.5 s |
| The page then said "paused" after | 3.8, 3.2, 3.7 s | 0.7, 0.4, 0.3 s |

Sent fewer frames, the page draws twice as many pictures: it no longer spends its time
reading frames it will not show. A page at its real speed loses nothing by asking. One run of
fifteen seconds each way received 20 frames a second when it asked and 22 by the clock, drew
31 pictures a second both ways, and said "paused" 47 and 64 ms after the click.

Asking does not make a slow page quick. Made twenty times slower, the page draws about one
picture a second. In one run it was 27 to 701 ticks behind the engine when it asked, against
628 to 1,074 and growing by the clock; but a test that plays and pauses a world 25 times
still waited more than fifteen seconds for one of the pauses to show in three runs out of
five.

Nor does it help the software browser of the section above, where it is the engine that is
slow: with the scene forced back into that browser for one run each way, the engine advanced
72 ticks in 15.7 seconds when the page asked and 65 in 15.6 seconds by the clock.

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

- **The browser, beyond three sections.** Only the sea and the sky, the software browser and
  the slow page were measured with a page open. Everything else is the engine alone: the
  renderer and the WebSocket have their own costs, and the simulation rate, the publication
  rate and the drawing rate are separate
  ([decision 0005](../decisions/0005-separate-simulation-and-rendering-rates.md)).
- **A weak machine.** The slow page was made slow with the browser's developer tools, which
  slow the page's own thread and nothing else. A weak machine also slows the engine, the
  drawing and the browser's other work.
- **The runner itself.** The software browser was measured on the laptop, under Windows. On
  the Linux runner only the outcome of the tests is known.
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

Whether the engine and the page keep up with each other while a world runs:

```powershell
node scripts/keepup.mjs                    # the browser as it is
node scripts/keepup.mjs 12 --disable-gpu   # a browser that draws in software
$env:GENESIS_KEEPUP_SLOW = 6
node scripts/keepup.mjs 20                 # a page six times slower
$env:GENESIS_KEEPUP_CLOCK = 1
node scripts/keepup.mjs 20                 # the same page, with frames sent by the clock
```

It prints a row about every second, how long a pause takes to show, and which picture of the
world the browser was given.
