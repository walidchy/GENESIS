# ADR-0004: Vectorized uniform spatial hash grid

- **Status:** accepted
- **Date:** 2026-12-23

## Context

Every tick, each organism needs the nearest food pellet and neighbouring organisms within its
sensor range, and food contacts must be detected. With N organisms and F pellets, comparing
everything with everything costs O(N·F + N²) distance computations per tick.

## Problem

Which spatial partitioning structure should answer radius queries?

## Considered alternatives

1. **Brute force** — trivial and exact, but 1,000 organisms × 2,000 pellets = 2 million
   distances per tick, plus 1 million organism pairs.
2. **k-d tree** (`scipy.spatial.cKDTree`) — excellent asymptotics and supports periodic
   boxes, but it is a black box for the learning goals of the project.
3. **Quadtree** — adapts to clustering, but pointer-heavy structures are slow in pure Python
   and awkward to vectorize.
4. **Uniform grid (spatial hash)** — points are bucketed into square cells of side ≥ the query
   radius; a query inspects only its own cell and the neighbouring cells.

## Decision

A uniform grid implemented with NumPy only: points are sorted by cell id (CSR layout:
`order`, `cell_start`, `cell_count`), and all candidate pairs for all queries are produced at
once with `np.repeat`-based ragged expansion — no Python loop over organisms.
`cKDTree` and brute force are used **in tests** to validate the results.

## Reasons

- Build cost O(N log N); query cost proportional to the number of candidates, which is small
  when cell size ≈ sensor range.
- Fully vectorized, deterministic, and easy to explain and visualize.
- Handles both closed and toroidal (wrap-around) worlds by wrapping neighbour cell indices.

## Trade-offs

- Performance degrades if many points cluster in one cell (worst case O(N²)).
- Cell size is tuned to the maximum query radius; very heterogeneous radii waste candidates.

## Reconsider when

Profiling shows neighbour queries dominate tick time with strongly clustered populations, in
which case a k-d tree (SciPy) or Numba-compiled grid traversal should be benchmarked.
