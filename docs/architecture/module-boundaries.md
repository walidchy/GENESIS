# Module boundaries

Each backend package owns one concept. The table lists what it holds today and what it imports
from the rest of `app`. The engine, analysis and experiment packages use NumPy, Pydantic and
the standard library and nothing else.

| Package | Owns | Imports from `app` |
|---|---|---|
| `simulation` | `Engine` and its tick phases (`engine.py`), every configuration model with its bounds (`config.py`), named random streams (`rng.py`), world geometry, the spatial index (`spatial.py`), presets, frames for display, snapshots, the timeline of keyframes | every engine package, and `analytics.metrics` for its samples |
| `environment` | terrain, biomes and obstacles (`terrain.py`), the food field (`resources.py`), day, night and seasons (`climate.py`), environmental events (`events.py`) | `simulation` (configuration, random streams, geometry) |
| `organisms` | the `Population` arrays, senses, the energy budget (`physiology.py`), the controller interface with the random, rule and neural controllers | `genetics`, `neural`, `learning`, `simulation` |
| `genetics` | the gene registry, expression of genes as traits, founders, mutation | `simulation` (configuration) |
| `neural` | the batched multilayer perceptron: architecture, weights, forward pass, weight mutation | none |
| `evolution` | reproduction, predation, the lineage registry, clustering into simulated species | `genetics`, `neural`, `organisms`, `simulation` |
| `learning` | tabular Q-learning, the discretised situations, the learning controller, an educational gridworld | `organisms`, `simulation` |
| `analytics` | metric samples, history for charts, the organism report, statistics, the guided comparison, survival analysis, the Lotka–Volterra yardstick | the engine packages it reads from |
| `experiments` | a design as data (`spec.py`), the runner and its worker processes, outcomes, the parameter catalogue, comparisons, the printable report | `analytics`, `simulation` |
| `persistence` | the database connection and migrations on start-up, the tables, the experiment store | `experiments` (to read a stored design) |
| `realtime` | live sessions: the loop, the lock, the frame broadcast, the session manager | `simulation` |
| `api` | routers, request models, error envelope, the experiment queue, serving the built frontend | everything above |
| `core` | settings from the environment, logging, the build's commit | none |

`app/cli.py` is the headless entry point. It imports the engine and the experiment packages,
and from `core` only the function that reads the commit for a result's provenance.

## Why the boundary matters

1. **Testability.** The engine is tested with plain `pytest` and NumPy assertions, with no
   server, database or browser.
2. **Reproducibility.** Nothing inside a tick reads a clock, a file or a socket.
3. **Performance.** No ORM objects and no JSON encoding in the tick loop.
4. **Replaceability.** The API, the database or the transport can change without touching a
   rule of the simulation.

`backend/tests/unit/test_architecture.py` enforces it by parsing the imports of every module.

## Patterns in use, and what each one is for

| Pattern | Where | The problem it solves |
|---|---|---|
| Strategy | `organisms/controllers.py`, `learning/controller.py` | Random, rule, neural and tabular controllers share one interface (`decide`, `observe`, `newborn`, `prepare`), so a world or an experiment swaps the controller by name and the engine does not know which it runs. |
| Structure of arrays | `organisms/population.py` | One array per property instead of one object per organism, so every phase is a vectorised pass. |
| Data, not code | `simulation/config.py` (`EventSpec`), `experiments/spec.py` | An environmental event and an experiment design are validated data. They can be stored, replayed and compared, and nothing a person submits is executed. |
| Command | `api/routes/sessions.py` (`ControlRequest`) | Play, pause, step, speed and reset are validated messages from REST or the WebSocket, applied under the session's lock between batches of ticks. |
| Publish and subscribe | `realtime/sessions.py` (`Viewer`) | The loop offers each frame to every viewer and a viewer holds the latest; viewers come and go without the loop knowing who listens or how fast. |
| Repository | `persistence/experiments.py` (`ExperimentStore`) | The experiment queue stores and reads results without knowing the tables or the query language. |
| Registry | `genetics/genome.py` (`GENES`), `experiments/outcomes.py` (`OUTCOMES`) | Genes and outcomes are listed once; the inspector, the charts, the experiment form and the tests are derived from the list, so adding one cannot leave a part of the system behind. |

Patterns that were planned and not built are not listed. In particular there is no listener
interface on the engine: the engine exposes its state, and callers read it after a tick.
