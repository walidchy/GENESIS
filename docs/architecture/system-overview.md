# System overview

GENESIS is a **modular monolith**: one backend process (Python) that owns the authoritative
simulation, and one browser application (React) that shows it. There are no microservices,
message brokers or clusters. One person on a laptop can run, debug and read the whole system.
See [ADR-0001](../decisions/0001-modular-monolith.md).

## Context

```mermaid
flowchart LR
    R[Researcher<br/>browser] -- REST --> API
    R <-->|WebSocket: frames out, commands in| API
    subgraph Backend [one backend process · FastAPI + NumPy]
        API[HTTP and WebSocket API<br/>app/api] --> RT[Live sessions<br/>app/realtime]
        API --> JOBS[Experiment queue<br/>app/api/jobs.py]
        RT --> ENG[Engine<br/>app/simulation + domain packages]
        JOBS --> EXP[Experiments<br/>app/experiments]
        JOBS --> PER[Persistence<br/>app/persistence]
    end
    EXP --> W[Worker processes<br/>one run each]
    W --> ENG2[Engine]
    PER --> DB[(SQLite or PostgreSQL)]
    CLI[Headless CLI<br/>python -m app.cli] --> ENG
    CLI --> EXP
```

The same engine code runs in three places: inside a live session, inside the worker processes
of an experiment, and directly under the command line. None of them changes what a run
computes.

## Layers

| Layer | Packages | Responsibility |
|---|---|---|
| **Engine** | `simulation`, `environment`, `organisms`, `genetics`, `neural`, `evolution`, `learning` | The deterministic fixed-timestep simulation. NumPy, Pydantic and the standard library only. |
| **Analysis** | `analytics` | What is measured on a run and how runs are compared: metric samples, organism reports, statistics, survival analysis, population dynamics. NumPy only. |
| **Experiments** | `experiments` | A design as data, its headless execution in worker processes, outcomes, guided comparison, printable report. |
| **Infrastructure** | `core`, `persistence`, `realtime`, `api` | Settings, the database, live sessions, HTTP and WebSocket. |
| **Presentation** | `frontend/` | Rendering and interaction. It draws the state the server sends and never computes what an organism does. |

## Dependency direction

Infrastructure depends on experiments and on the engine; the engine depends on nothing above
it. That is what lets the engine run and be tested without a server or a database.

```mermaid
flowchart TB
    api --> realtime
    api --> experiments
    api --> persistence
    api --> analytics
    cli --> experiments
    cli --> simulation
    realtime --> simulation
    persistence --> experiments
    experiments --> analytics
    experiments --> simulation
    analytics --> simulation
    subgraph engine [engine packages]
        simulation --> environment
        simulation --> organisms
        simulation --> evolution
        organisms --> genetics
        organisms --> neural
        organisms --> learning
        evolution --> genetics
    end
```

The arrows inside the engine are the main ones, not all of them: the engine packages import
each other where they need to (every one of them reads `simulation/config.py`, for instance),
and `simulation/engine.py` calls `analytics/metrics.py` to take its samples.

The rule that matters is enforced by `backend/tests/unit/test_architecture.py`. It parses every
module of the engine, analysis and experiment packages and fails if one imports `fastapi`,
`starlette`, `sqlalchemy`, `alembic`, `websockets`, `uvicorn`, `httpx`, or anything under
`app.api`, `app.persistence`, `app.realtime` or `app.core`.

## Runtime model

- **One run is one `Engine`**: a configuration, a set of named random streams, the world, and
  the population held as arrays (one array per property, one row per organism;
  [ADR-0006](../decisions/0006-structure-of-arrays.md)).
- **A live session** (`app/realtime/sessions.py`) owns one engine and advances it while it is
  running. Ticks are processor work, so they run in a worker thread; everything that touches
  the engine goes through one lock, so an engine is only ever used by one thread at a time
  ([ADR-0011](../decisions/0011-one-thread-per-engine.md)).
- **Viewers** receive frames over a WebSocket. The session holds one frame for each viewer,
  so a slow viewer misses the frames in between and gets the latest one; what a frame says
  only once, a changed terrain and the events that began, is kept until that viewer has been
  sent it. The lab's page asks for each frame when it has dealt with the one before, because
  a browser reads its socket whether or not the page keeps up
  ([ADR-0014](../decisions/0014-a-page-asks-for-each-frame.md)). A session pauses when its
  last viewer leaves, and idle sessions are reclaimed.
- **The home page's world** is a session opened only to be watched: the server drops it
  thirty seconds after its last viewer left, so a closed tab leaves nothing behind. When
  the visitor goes on to the lab, the lab asks the server to keep that session
  (`POST /sessions/{id}/keep`) and carries on with it, where a new one would start at tick 0.
- **Commands** (play, pause, step, speed, events) arrive over REST or the same WebSocket as
  validated data and are applied between batches of ticks.
- **The past** of a live session is a `Timeline` of exact snapshots held in memory, at most 48
  of them and 64 MiB: when a run grows longer the spacing between them doubles. Any past tick
  is rebuilt from the snapshot before it by running the engine forward, and can be branched
  into a new session. The original is never modified.
- **An experiment** runs every (condition, seed) cell as its own engine in its own process
  ([ADR-0010](../decisions/0010-runs-as-units-in-worker-processes.md)). One experiment runs at
  a time; the queue lives in `app/api/jobs.py`.
- **Stored**: experiments, their runs and results (SQLite by default, PostgreSQL by URL).
  **Not stored**: live sessions. They live in memory and end with the process; a snapshot of
  one can be downloaded as a file and opened again later.

## Three clocks

| Clock | Rate | Owner |
|---|---|---|
| Simulation ticks | 1 to 480 ticks per second requested; the rate reached is measured and shown | session loop |
| Frame publication | 30 frames per second at most; fewer to a page that asks for them more slowly | session loop |
| Rendering | the display's refresh rate, interpolating between frames | browser |

The session loop spends at most 70% of each frame interval on ticks. When the machine cannot
keep up, the run is slower and the picture stays fluid; the run itself is the same, tick for
tick. Rendering quality and frame rate cannot change a result
([ADR-0005](../decisions/0005-separate-simulation-and-rendering-rates.md)).

## Trust boundary

The server binds to `127.0.0.1` and has no accounts: it is a tool for one person on one
machine. What comes from outside the process is treated as untrusted all the same:

- configurations, experiment designs and commands are validated by Pydantic models with
  bounds on every number; an experiment is limited to 8 conditions, 64 seeds, 100,000 ticks
  per run and 6,000,000 ticks in all, and a population cap above the server's limit is refused;
- a snapshot is a `.npz` archive with a JSON header, loaded with `allow_pickle=False`, checked
  for format, engine version, array shapes and sizes before anything is built from it, and
  uploads are size-limited;
- the WebSocket checks the `Origin` header, because browsers do not apply CORS to WebSockets
  and any page the user visits could otherwise drive their simulations;
- the printable report is served with a content security policy that forbids scripts and
  every outside resource, and every piece of text a person wrote is escaped in it.

## Further reading

- [Module boundaries](module-boundaries.md)
- [Simulation loop](simulation-loop.md)
- [Algorithm notes](../algorithms/README.md)
- [Decisions](../decisions/README.md)
