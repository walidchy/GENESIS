# ADR-0002: Two-dimensional simulation, three-dimensional presentation

- **Status:** accepted
- **Date:** 2026-12-23

## Context

The brief asks for a visually memorable world but also for correctness, reproducibility and
performance on a laptop without a dedicated GPU.

## Problem

Should the simulated world be 2D or 3D?

## Considered alternatives

1. **3D simulation** — richer locomotion, but neighbour queries, sensors, collision and
   movement all become more expensive (3D grids, solid angles, gravity/terrain physics) and
   much harder to analyse and to explain.
2. **2D simulation rendered in 2D** — cheapest, but visually flat.
3. **2D simulation rendered as a 2.5D/3D scene** — positions, headings and sensing live on a
   plane; the browser presents them with terrain relief, lighting and a perspective camera.

## Decision

Alternative 3.

## Reasons

- Every scientific quantity (distance, bearing, density) stays simple and inspectable.
- The spatial hash grid, sensors and conflict rules are 2D and therefore cheap.
- Three.js can still provide depth, glow, relief and camera motion; terrain height is purely
  decorative and has no effect on the simulation (documented in the renderer).

## Trade-offs

- Behaviours that need a vertical dimension (flying, burrowing) cannot emerge.
- Decorative relief could suggest that height matters; the UI legend states that it does not.

## Reconsider when

A research question explicitly requires vertical movement or 3D sensing.
