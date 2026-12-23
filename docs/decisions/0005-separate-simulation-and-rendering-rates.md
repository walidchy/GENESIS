# ADR-0005: Separate simulation, publication and rendering rates

- **Status:** accepted
- **Date:** 2026-12-23

## Context

The simulation should run slowly (slow motion), at real time, or as fast as the CPU allows,
while the browser renders smoothly at its display refresh rate. Network bandwidth and JSON
encoding cost grow with population size.

## Problem

How should simulation updates, network messages and rendering be coupled?

## Considered alternatives

1. **Lock-step** — one frame sent and rendered per tick. Rendering stutters at low tick rates;
   at high tick rates the socket and the browser cannot keep up.
2. **Three independent clocks** — fixed-timestep simulation at a user-selected rate; frames
   published at most ~20 times per second (latest state wins); the browser renders at
   `requestAnimationFrame` rate and interpolates positions between the last two frames.

## Decision

Alternative 2.

## Reasons

- Simulation results never depend on rendering speed or network conditions.
- Bandwidth is bounded by the publication rate, not the tick rate.
- Interpolation gives smooth motion even in slow motion.

## Trade-offs

- The display lags the newest simulated state by up to one publication interval.
- At high tick rates the viewer sees a subsampled history (all metrics are still recorded
  every sample interval inside the engine).

## Reconsider when

A feature needs every tick to be visualized (e.g. frame-by-frame debugging), in which case the
step command plus the replay system already provide exact per-tick inspection.
