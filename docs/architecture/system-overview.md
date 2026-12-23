# System overview

GENESIS is a **modular monolith**: one backend process (Python) that owns the authoritative
simulation, and one browser application (React) that visualizes it. There are no
microservices, queues or clusters — a single developer on a laptop must be able to run,
debug and understand the whole system. See [ADR-0001](../decisions/0001-modular-monolith.md).

## Context

```mermaid
flowchart LR
    R[Researcher<br/>browser] -- HTTP REST --> API
    R -- WebSocket frames --> RT
    subgraph Backend [backend process · FastAPI + NumPy]
        API[REST API<br/>app/api] --> SVC[Experiment services<br/>app/experiments]
        RT[Realtime sessions<br/>app/realtime] --> ENG
        SVC --> ENG[Simulation engine<br/>app/simulation + domain packages]
        SVC --> PER[Persistence<br/>app/persistence]
        RT --> PER
    end
    PER --> DB[(SQLite / PostgreSQL)]
    PER --> FS[(Snapshot files<br/>data/snapshots/*.npz)]
    CLI[Headless CLI<br/>python -m app.cli] --> ENG
```

## Layers and responsibilities

| Layer | Packages | Responsibility |
|---|---|---|
| **Domain engine** | `simulation`, `environment`, `organisms`, `genetics`, `neural`, `evolution`, `learning` | Deterministic fixed-timestep simulation. Pure NumPy + Pydantic. |
| **Analysis** | `analytics` | Metrics, diversity, statistics, survival analysis, clustering, population models. Pure NumPy (+ SciPy for validation and a few tests). |
| **Application** | `experiments` | Presets, headless runs, batches, comparisons, replay orchestration. |
| **Infrastructure** | `persistence`, `realtime`, `api`, `core` | Database, snapshot files, threads running live sessions, WebSockets, HTTP. |
| **Presentation** | `frontend/` | Rendering and interaction. Never computes organism behaviour. |

## Dependency direction

Dependencies point **inwards**: infrastructure → application → engine. The engine never imports
infrastructure. This is what makes the engine testable and runnable without a server.

```mermaid
flowchart TB
    api --> experiments
    api --> realtime
    api --> persistence
    realtime --> experiments
    realtime --> persistence
    experiments --> simulation
    experiments --> analytics
    persistence -. stores data produced by .-> simulation
    simulation --> environment
    simulation --> organisms
    simulation --> genetics
    simulation --> neural
    simulation --> evolution
    simulation --> learning
    simulation --> analytics
    organisms --> genetics
    organisms --> neural
```

The rule is enforced by `backend/tests/unit/test_architecture.py`, which parses every engine
module and fails if it imports `fastapi`, `starlette`, `sqlalchemy`, `websockets`, `uvicorn` or
any of the infrastructure packages.

## Runtime model

- **One simulation = one `Simulation` object** holding NumPy arrays (structure of arrays).
- A **live session** wraps a `Simulation` in a dedicated thread that executes commands
  (start, pause, step, speed, events) from a queue and publishes the latest frame.
- **WebSocket clients** read the latest frame (latest-value semantics). Slow clients skip
  frames instead of building an unbounded queue — this is the backpressure strategy.
- **Headless runs** (CLI, batches) execute the same engine without threads or sockets.
- **Persistence** happens outside the tick loop at configurable intervals (metric samples,
  events) and at run end (organism summaries). Large state goes to snapshot files, not rows.

## Three independent clocks

| Clock | Typical rate | Owner |
|---|---|---|
| Simulation ticks | 1 – several hundred ticks/s (user-controlled, or "max") | session thread |
| Frame publication | ≤ 20 frames/s | session thread |
| Rendering | display refresh (60 Hz), interpolating between frames | browser |

Changing the rendering quality or frame rate can never change experimental results.
See [ADR-0005](../decisions/0005-separate-simulation-and-rendering-rates.md).

## Further reading

- [Module boundaries](module-boundaries.md)
- [Simulation loop](simulation-loop.md)
