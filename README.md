<p align="center">
  <img src="assets/brand/genesis-logo-dark.svg" alt="GENESIS" width="420" />
</p>

<p align="center"><strong>An interactive artificial life laboratory — evolving organisms, neural controllers and reproducible experiments.</strong></p>

GENESIS simulates autonomous digital organisms that live in a 2D ecosystem. Each organism has a
heritable genome, a sensory system, an energy budget and a controller (rule-based or a small
neural network whose weights are part of the genome). Organisms forage, compete, reproduce with
mutation and die; populations adapt — or go extinct — under the pressure of their environment.

> GENESIS does not create life or conscious entities. Organisms are simplified computational
> models inspired by living systems; every observed behaviour comes from implemented rules.

<p align="center">
  <img src="docs/screenshots/hero-first-life.png" alt="A live GENESIS simulation: organisms foraging across a biome world" width="860" />
  <br/>
  <em>A live run — organisms (coloured by energy) cluster on food patches and avoid obstacles. Nothing here is scripted; the clustering is foraging under the rules.</em>
</p>

## What works today

- A **deterministic engine** (same seed ⇒ identical state hash): procedural biomes, a regrowing
  food field, metabolism, sensing, aging and death with recorded causes.
- **Genetics & evolution**: heritable genomes, mutation, asexual reproduction with a population
  cap, lineage tracking and three diversity metrics.
- **Neural minds**: a batched per-organism MLP whose weights are inherited and mutated, so brains
  evolve across generations.
- A **live browser laboratory**: pick one of ten presets, play/pause/step, change speed, and watch
  population, births, deaths, generations and diversity update in real time over a WebSocket.
- A **headless CLI** for reproducible runs without a browser.

Still to come (see [`ROADMAP.md`](ROADMAP.md)): run snapshots & replay, multi-seed statistics
validated against SciPy, a premium WebGL view, and within-lifetime learning.

## Status

Active development — Milestones 0–2 complete and Milestone 3 (neural) core complete. See
[`PROJECT_STATUS.md`](PROJECT_STATUS.md) for verified results and measured performance, and
[`ROADMAP.md`](ROADMAP.md) for the full milestone checklist.

## Architecture

A modular monolith: a Python backend owns the authoritative, deterministic simulation; a React
application renders it. The engine never imports the web stack and runs headless.

```mermaid
flowchart LR
    Browser -- REST --> API[FastAPI]
    Browser -- WebSocket frames --> RT[Live sessions]
    API --> Engine[Simulation engine<br/>NumPy, structure of arrays]
    RT --> Engine
    API --> DB[(SQLite / PostgreSQL)]
    CLI[Headless CLI] --> Engine
```

Details: [`docs/architecture`](docs/architecture/README.md) ·
decisions: [`docs/decisions`](docs/decisions/README.md).

## Technology

| Layer | Stack |
|---|---|
| Engine | Python 3.11+, NumPy (vectorized structure-of-arrays), Pydantic configs |
| API | FastAPI, WebSockets, SQLAlchemy 2, Alembic, SQLite (default) or PostgreSQL |
| Frontend | React 19, TypeScript (strict), Vite, Tailwind CSS 4, React Router, Canvas 2D rendering |
| Quality | pytest + Hypothesis, Ruff, Vitest + Testing Library, ESLint, Prettier, Playwright, GitHub Actions |

Runs on an ordinary laptop (developed on an Intel i5-12th gen, 16 GB RAM, no dedicated GPU).
No paid APIs, cloud services or GPUs are required. A WebGL/Three.js renderer is on the roadmap;
the current visualization is dependency-free Canvas 2D.

## Installation (Windows)

Prerequisites: **Python 3.11+** and **Node.js 20+**.

```powershell
git clone https://github.com/walidchy/GENESIS.git
cd GENESIS
.\Start-GENESIS.bat
```

The launcher checks your tools and ports, offers to install missing dependencies (it asks
first), starts the backend (`http://127.0.0.1:8000`) and the frontend
(`http://127.0.0.1:5173`) and opens the browser. Options: `-Production` (single port, built
frontend), `-CheckOnly` (verify without starting), `-BackendPort`, `-FrontendPort`.

Manual setup:

```powershell
# backend
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# frontend (second terminal)
cd frontend
npm install
npm run dev
```

Configuration is optional: copy [`.env.example`](.env.example) to `.env` to change ports,
the database (PostgreSQL supported) or resource limits. The API binds to `127.0.0.1` only.

## Testing

```powershell
cd backend;  .\.venv\Scripts\python -m pytest -q; .\.venv\Scripts\python -m ruff check .
cd frontend; npm run lint; npm run typecheck; npm run test; npm run build
```

CI runs the same checks on every push ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

## Experiment presets

Ten curated worlds, each posing a question answered by the run rather than by a script:

| `neural-minds` | `harsh-climate` | `archipelago` |
|---|---|---|
| ![neural minds](docs/screenshots/neural-minds.png) | ![harsh climate](docs/screenshots/harsh-climate.png) | ![archipelago](docs/screenshots/archipelago.png) |
| Random brains, selected over generations | A temperature gradient across biome bands | Obstacles fragment the population |

Run any preset headless, fully reproducible:

```powershell
cd backend
.\.venv\Scripts\python -m app.cli run --preset neural-minds --ticks 2000 --seed 42
```

## Scientific limitations

- Organisms, traits and energy units are abstractions; parameters are simulation choices,
  not biological measurements.
- Determinism is guaranteed for the same seed, configuration, event sequence, platform and
  NumPy version; other platforms may differ in floating-point rounding.
- Evolution is not guaranteed to improve anything. Extinction and negative results are valid
  outcomes; conclusions require multiple independent seeds.

## License

[MIT](LICENSE) © 2026 Walid Chyboub
