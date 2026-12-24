# Project Status

_Last updated: 2026-12-24_

## Current milestone

**Milestone 3 — Neural minds (core complete).** Milestones 0–2 are complete, and the live
browser laboratory is shipped: organisms sense, act, forage, reproduce, mutate, age and die,
and a neuroevolution path lets heritable MLP brains drive behaviour — all streamed to a React
client in real time. Everything visible emerges from the engine rules; nothing is scripted.

## Completed features

### Milestone 0 — foundation (verified)
- Standalone git repository, conventions, MIT license, CI workflow.
- Backend: FastAPI app factory, environment settings (`GENESIS_*`), consistent error envelope,
  `GET /api/v1/health` with database status, SQLAlchemy + Alembic (SQLite default, PostgreSQL
  via URL), automatic migrations on startup, safe static serving of the built frontend.
- Engine groundwork: validated `SimulationConfig`, named PCG64 random streams, toroidal/closed
  geometry, vectorized spatial hash grid.
- Frontend: Vite + React 19 + strict TypeScript + Tailwind 4, design system, typed API client,
  routing, branded landing page.

### Milestone 1 — Living world (verified)
- **Environment** (`app/environment`): procedural value-noise terrain classified into biomes
  (Whittaker-style temperature/moisture table), a temperature field, scattered obstacles, and a
  logistic, fertility-weighted `FoodField` that regrows toward a per-cell carrying capacity.
- **Organisms** (`app/organisms`): a structure-of-arrays `Population` (no per-organism objects);
  pure-function `physiology` (maintenance, movement and thermal energy costs, damage, health
  regen); eight normalized `sensors` computed through the spatial grid.
- **Simulation** (`app/simulation`): a deterministic fixed-timestep `Engine` with a ten-phase
  `step()` and a platform-stable `state_hash()`; ten curated experiment presets; compact JSON
  frames for streaming; a headless CLI (`python -m app.cli run`).

### Milestone 2 — Genetics & reproduction (verified)
- **Genetics** (`app/genetics`): a gene registry derived from founder-trait bounds, genome
  expression, founder sampling and Gaussian mutation.
- **Evolution** (`app/evolution`): asexual reproduction with mutation; offspring inherit a
  mutated genome and (for neural controllers) mutated weights; a hard population cap that blocks
  new births rather than culling the living. Selection is indirect — survivors reproduce.
- **Analytics** (`app/analytics`): population metrics with three diversity measures
  (trait variance, mean pairwise genome distance, lineage count).

### Milestone 3 — Neural minds (core complete, verified)
- **Neural** (`app/neural`): a batched per-organism MLP (vectorized with `einsum`), configurable
  `Architecture`, weight init, forward pass, activations and weight mutation.
- **Controllers** (`app/organisms/controllers`): Random, Rule and Neural strategies behind one
  interface; neural brains map the eight senses to three actions (turn, throttle, eat).
- Confirmed in a running `neural-minds` session: population thrives, generations advance and the
  reported controller is `neural`.

### Live laboratory (verified)
- **API + realtime** (`app/api`, `app/realtime`): a `SessionManager`/`Session` layer; REST for
  presets, create, inspect, world, frame, control (play/pause/step/speed/reset) and delete; a
  WebSocket stream with latest-frame backpressure (a slow viewer only ever misses intermediate
  frames). A session pauses when its last viewer leaves and idle sessions are reclaimed, so
  closed tabs neither pin the CPU nor accumulate.
- **Frontend** (`frontend/src/features/world`): a Canvas 2D renderer reading the latest frame on
  its own animation loop, a live metrics panel, preset switching and run controls. Metrics are
  throttled into React state so the page never re-renders per frame.

## Verified test results (executed 2026-12-24, this session)

| Suite | Command | Result |
|---|---|---|
| Backend | `python -m pytest -q` | 181 passed |
| Backend lint | `ruff check .` + `ruff format --check .` | clean |
| Frontend | `npm run test` | 21 passed |
| Frontend static checks | `tsc -b --noEmit`, `eslint .`, `prettier --check .` | clean |
| Frontend build | `npm run build` | succeeds |
| Determinism | same config + seed ⇒ identical `state_hash()` after 300 ticks | holds |
| Architecture boundary | `tests/unit/test_architecture.py` (AST scan) | engine packages import no web/persistence modules |
| End-to-end | backend serving the built frontend, Playwright | live simulation runs: `first-life` reaches ~1,400 organisms, births/deaths/generations advance, five presets render distinct worlds |

## Measured performance

Measured this session on a **2-core cloud Linux VM** (not the target Windows machine), headless
engine, `first-life`:

| Population (mean) | Throughput |
|---|---|
| ~400 organisms | ~311 ticks/s |
| ~1,000 organisms | ~113 ticks/s |

Throughput scales with population (neighbour queries dominate). The browser streams at 30 fps and
steps up to 240 ticks/s, so the loop stays comfortably real-time at the sizes above. The target
machine (Windows, i5 12th gen, 16 GB, no GPU) is not profiled here; re-measure there before
quoting numbers for it.

## Known limitations / not yet built

- **No run persistence.** Sessions are in-memory; there is no snapshot save/load of a live run
  yet (planned, versioned `.npz` + JSON header — Milestone 5). The DB layer is used for app data,
  not simulation history.
- **No inferential statistics.** Diversity and population metrics are computed, but multi-seed
  comparisons with SciPy-validated tests are future work (Milestone 6).
- **Visualization is Canvas 2D.** A premium Three.js/WebGL view is roadmap (Milestone 4).
- **No individual learning.** Only evolution (across generations) is implemented; within-lifetime
  learning is future work (Milestone 8). Replay and timeline branching are Milestone 9.
- **PostgreSQL** is implemented via SQLAlchemy URLs but verified only against SQLite here.

## Next recommended tasks

1. Snapshot format (`.npz` + JSON header, `allow_pickle=False`) with save/load and a short
   determinism-after-reload test.
2. Multi-seed experiment runner and SciPy-validated summary statistics.
3. Optional Three.js renderer behind the same frame stream, with a Canvas 2D fallback.
