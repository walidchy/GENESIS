# Simulation loop

The engine advances in **fixed timesteps** called *ticks*. A tick is an abstract unit of
simulated time; nothing inside a tick depends on wall-clock time. Each tick executes the same
ordered phases. Every phase reads the state produced by the previous phase and is applied to
**all organisms at once** (vectorized), which removes the hidden ordering bias that a
per-organism loop (`for organism in organisms: organism.update()`) would introduce: in such a
loop the first organism always moves, eats and reproduces before the others.

```mermaid
flowchart TD
    A[1 · Environment update<br/>seasons, day/night, scheduled events] --> B[2 · Resource regeneration<br/>fertility-weighted spawning]
    B --> C[3 · Sensing<br/>observations for every organism]
    C --> D[4 · Thinking<br/>controllers map observations → outputs]
    D --> E[5 · Intent decoding<br/>turn, thrust, eat, reproduce, signal]
    E --> F[6 · Movement<br/>heading, speed, obstacles, boundaries]
    F --> G[7 · Consumption<br/>contacts + conflict resolution]
    G --> H[8 · Energy expenditure<br/>basal, movement, sensing, thermal, actions]
    H --> I[9 · Reproduction<br/>eligibility, cap, offspring placement, mutation]
    I --> J[10 · Aging & mortality<br/>causes recorded, arrays compacted]
    J --> K[11 · Spatial index rebuild]
    K --> L[12 · Metrics & events]
    L --> M[13 · Frame available to observers]
```

## Determinism

- All randomness comes from `RandomStreams`, a set of independent PCG64 generators spawned from
  one `numpy.random.SeedSequence(seed)`. Each subsystem owns a stream (`world`, `resources`,
  `founders`, `mutation`, `conflicts`, `controllers`, `reproduction`, `events`, ...). Adding a
  random draw in one subsystem therefore does not shift the random numbers of another.
- Rows in the population arrays are kept in birth order (ascending id). Phases that must pick
  "who goes first" (food conflicts, reproduction under a population cap) use explicit,
  seeded random priorities instead of array order.
- External events (manual triggers from the UI) are recorded with the tick at which they were
  applied, so a run can be replayed exactly.
- `Simulation.state_hash()` hashes every state array; tests assert that two runs with the same
  seed produce identical hashes, and that restoring a snapshot continues identically.

Determinism is guaranteed on the same platform and NumPy version. Different BLAS libraries or
CPU instruction sets can change floating-point rounding; this is documented rather than hidden.

## Conflict resolution

Two organisms may touch the same food pellet in the same tick. The pellet goes to the closest
contender; exact distance ties are broken by a random priority drawn from the `conflicts`
stream. Losers can try again next tick. Every organism eats at most one pellet per tick.

When the population cap allows only *k* of *m* eligible parents to reproduce, the *k* parents
are chosen by a seeded random permutation, never by array position.

## Complexity per tick

| Phase | Cost |
|---|---|
| Spatial hash rebuild | O(N log N) (stable sort by cell) |
| Sensing (food, neighbours) | O(N · c) where c = candidates in neighbouring cells |
| Obstacle sensing | O(N · M), M = number of obstacles (small) |
| Neural forward pass | O(N · P), P = parameters per network |
| Movement, energy, mortality | O(N) |
| Compaction after deaths | O(N · columns) |

See [ADR-0004](../decisions/0004-spatial-hashing.md) for the spatial hashing choice.
