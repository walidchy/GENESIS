# Module boundaries

Each backend package owns one concept. The table lists what a package may import.

| Package | Owns | May import |
|---|---|---|
| `app.simulation` | `Simulation` engine, tick phases, config models, RNG streams, spatial hashing, geometry, state hashing, snapshots | all engine packages, `analytics` |
| `app.environment` | world geometry, procedural noise, biomes, temperature, obstacles, food resources, environmental events, climate | `simulation.rng`, `simulation.geometry`, `simulation.spatial` |
| `app.organisms` | `Population` arrays, sensors, actions, controllers, physiology, memory | `genetics`, `neural`, `environment` (read-only queries) |
| `app.genetics` | gene registry, genotype → phenotype expression, mutation, crossover | NumPy only |
| `app.neural` | activations, MLP layout, batched forward pass, initialization | NumPy only |
| `app.evolution` | lineage registry, selection operators, controlled optimization mode, speciation | `genetics`, `neural`, `simulation` (optimizer only) |
| `app.learning` | Q-learning (gridworld + organism controller) | NumPy only |
| `app.analytics` | metrics recorder, diversity, statistics, survival analysis, behaviour metrics, clustering, population models | NumPy (+ SciPy only where documented) |
| `app.experiments` | presets, headless runner, batches, comparisons, replay orchestration | engine packages, `analytics`; `persistence` only via injected repositories |
| `app.persistence` | SQLAlchemy models, repositories, snapshot file store | SQLAlchemy, engine data types |
| `app.realtime` | live sessions (threads), frame protocol, WebSocket handlers | `experiments`, `simulation`, `persistence` |
| `app.api` | FastAPI routers, request/response models, error mapping | everything above |
| `app.core` | settings, logging | standard library, pydantic-settings |

## Why the boundary matters

1. **Testability** — the engine can be tested with plain `pytest` and NumPy assertions.
2. **Reproducibility** — no hidden I/O or wall-clock time inside a tick.
3. **Performance** — no ORM objects or JSON encoding in the hot loop.
4. **Replaceability** — the API, the database or the transport can change without touching
   simulation rules.

## Design patterns in use (and why)

| Pattern | Where | Problem it solves |
|---|---|---|
| Strategy | `organisms/controllers.py` | Random, rule-based, neural and Q-learning controllers share one interface, so experiments can swap or mix them. |
| Observer | `Simulation.add_listener` | Sessions and recorders react to births, deaths and events without the engine knowing who listens. |
| Command | `realtime/session.py` | UI actions become queued commands executed between ticks on the simulation thread, avoiding races. |
| State machine | `realtime/session.py` | Explicit run lifecycle (`created → running ⇄ paused → finished/extinct/stopped`) with validated transitions. |
| Repository | `persistence/repositories.py` | Services persist experiments without depending on SQLAlchemy query details. |
| Factory | `experiments/presets.py` | Named presets build complete, validated configurations. |
