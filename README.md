<p align="center">
  <img src="assets/brand/genesis-logo-dark.svg" alt="GENESIS" width="420" />
</p>

<p align="center"><strong>An interactive artificial life laboratory — evolving organisms, neural controllers and reproducible experiments.</strong></p>

GENESIS simulates autonomous digital organisms that live in a 2D ecosystem. Each organism has a
heritable genome, a sensory system, an energy budget and a controller (rule-based or a small
neural network whose weights are part of the genome). Organisms forage, compete, reproduce with
mutation and die; populations adapt — or go extinct — under the pressure of their environment.
Researchers configure worlds, run multi-seed experiments, inspect neural activity and lineages,
apply inferential statistics, replay history and branch alternative timelines.

> GENESIS does not create life or conscious entities. Organisms are simplified computational
> models inspired by living systems; every observed behaviour comes from implemented rules.

## Status

Active development — see [`PROJECT_STATUS.md`](PROJECT_STATUS.md) for verified results and
[`ROADMAP.md`](ROADMAP.md) for the milestone checklist.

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
| Frontend | React 19, TypeScript (strict), Vite, Tailwind CSS 4, Three.js / React Three Fiber, Zustand, ECharts |
| Quality | pytest + Hypothesis, Ruff, Vitest + Testing Library, ESLint, Prettier, Playwright, GitHub Actions |

Runs on an ordinary laptop (developed on an Intel i5-12th gen, 16 GB RAM, no dedicated GPU).
No paid APIs, cloud services or GPUs are required.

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

## Scientific limitations

- Organisms, traits and energy units are abstractions; parameters are simulation choices,
  not biological measurements.
- Determinism is guaranteed for the same seed, configuration, event sequence, platform and
  NumPy version; other platforms may differ in floating-point rounding.
- Evolution is not guaranteed to improve anything. Extinction and negative results are valid
  outcomes; conclusions require multiple independent seeds.

## License

[MIT](LICENSE) © 2026 Walid Chyboub
