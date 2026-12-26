# ADR-0010: One run is one observation, and each run gets its own process

- **Status:** accepted
- **Date:** 2026-12-24

## Context

An experiment is a grid of cells: every condition is run with every seed. A design of 6
conditions and 10 seeds is 60 headless runs of several thousand ticks. The engine is
single-threaded NumPy code, the target machine has a 12th-generation i5 and no GPU, and the
same machine also serves the live laboratory.

## Problem

What is the experimental unit, and how are the cells executed?

## Considered alternatives

1. **Threads in the API process** — simple, but the engine holds the interpreter lock for most
   of a tick, so threads would run one after another and stall the live view.
2. **One long run per condition, ticks as observations** — fast, and statistically wrong:
   consecutive ticks of one run are almost copies of each other.
3. **A cell per process, runs as the units** — real parallelism, isolation between runs, and a
   unit of analysis that is actually independent.

## Decision

Alternative 3. `run_experiment` hands each (condition, seed) cell to a worker of a
`ProcessPoolExecutor` created with the `spawn` start method, so behaviour is the same on
Windows and Linux. A cell returns one record: its outcomes, a fixed-grid time series, its
state hash and its timing. By default the pool leaves two logical cores free. Experiments
started from the interface queue behind each other on one background thread; they never
compete for the same cores. Cancelling sets a shared flag that every cell checks every 32
ticks.

Statistics accept only per-run values (see `docs/algorithms/statistics.md`).

## Reasons

- Independence is structural: cells share no memory, each builds its world from its own seed.
- A crashed or cancelled cell cannot corrupt the others or the live sessions.
- A run's result does not depend on how many workers ran beside it; the state hash is
  recorded so this can be checked.

## Trade-offs

- Starting a process costs a fraction of a second, which matters only for very short runs.
- Each worker loads its own copy of the engine, about 35 MB.
- Progress is coarse: it advances when a cell finishes, not tick by tick.

## Reconsider when

Designs need hundreds of cells on one machine, or a free-threaded Python makes threads a real
alternative for NumPy-bound work.
