# ADR-0006: Structure-of-arrays population storage

- **Status:** accepted
- **Date:** 2026-12-23

## Context

The population changes every tick (births, deaths) and every organism's numeric state
(position, heading, energy, ...) is updated every tick. The target is ~1,000 organisms at
interactive tick rates in Python.

## Problem

Should each organism be a Python object, or should the population be stored as NumPy arrays?

## Considered alternatives

1. **One object per organism** (`class Organism`) — intuitive, but every update is a Python
   attribute access; a tick over 1,000 organisms with ~20 operations each costs tens of
   milliseconds, and neural networks cannot be evaluated in a batch.
2. **Structure of arrays** — one NumPy array per field (`x`, `y`, `energy`, `genome`,
   `weights`, ...), rows aligned by index, rows ordered by birth.

## Decision

Structure of arrays, wrapped by a `Population` class that guarantees aligned appends and
compaction. `Population.view(index)` builds a read-only dictionary for inspection APIs.
`benchmarks/bench_soa_vs_objects.py` measures both approaches on this machine; the measured
numbers are recorded in `docs/research/performance.md`.

## Reasons

- Phases become vectorized expressions; NumPy executes the inner loops in C.
- A batched forward pass evaluates every network with one `einsum`.
- Snapshots are trivial: save each array.

## Trade-offs

- Code reads less like "an organism doing things"; documentation must explain each phase.
- Deaths require compacting every array (O(N · fields)) — acceptable at this scale.

## Reconsider when

Population sizes reach the tens of thousands and compaction or Python overhead per phase
dominates; then Numba kernels or a fixed-capacity layout with free lists should be measured.
