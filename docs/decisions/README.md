# Architecture decision records

Significant technical decisions, recorded with their context, alternatives and the conditions
under which they should be revisited. Copy [`0000-template.md`](0000-template.md) for new ones.

| ADR | Decision |
|---|---|
| [0001](0001-modular-monolith.md) | Modular monolith instead of services |
| [0002](0002-2d-simulation-3d-rendering.md) | 2D simulation with 2.5D/3D presentation |
| [0003](0003-neuroevolution-before-deep-rl.md) | Neuroevolution before deep reinforcement learning |
| [0004](0004-spatial-hashing.md) | Vectorized uniform spatial hash grid |
| [0005](0005-separate-simulation-and-rendering-rates.md) | Independent simulation, publication and rendering rates |
| [0006](0006-structure-of-arrays.md) | Structure-of-arrays population storage |
| [0007](0007-hand-written-statistics.md) | Statistics written by hand and validated against SciPy |
| [0008](0008-inherited-and-acquired-state.md) | Inherited and acquired state are stored apart |
| [0009](0009-every-trait-is-paid-for.md) | Every inherited capacity has an upkeep |
| [0010](0010-runs-as-units-in-worker-processes.md) | One run is one observation, each in its own process |
| [0011](0011-one-thread-per-engine.md) | A live engine is used by one thread at a time |
| [0012](0012-memory-through-senses-and-a-marked-line.md) | Memory acts through senses, and is measured against an inert mark |
| [0013](0013-the-scene-needs-graphics-acceleration.md) | The 3D scene is drawn only with graphics acceleration |
| [0014](0014-a-page-asks-for-each-frame.md) | A page asks the engine for each frame |
