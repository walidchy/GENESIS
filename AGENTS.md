# AGENTS.md — persistent context for coding sessions

Read this file, `PROJECT_STATUS.md` and `ROADMAP.md` before changing anything.

## 1. Vision

GENESIS is an interactive **artificial life research platform**. Autonomous digital organisms
with heritable genomes and neural controllers live in a 2D ecosystem, compete for resources,
reproduce with mutation and evolve. Researchers configure worlds, run multi-seed experiments,
inspect neural networks and lineages, apply inferential statistics, replay history and branch
alternative timelines.

Every visible behaviour must come from the simulation rules. Nothing is scripted to *look* alive.

## 2. Scientific principles (non-negotiable)

- Organisms are simplified computational models. Never claim consciousness, feelings,
  understanding or intelligence beyond what an experiment measured.
- Distinguish **evolution** (population-level, across generations) from **learning**
  (individual, within a lifetime), **inherited** traits from **acquired** behaviour, and
  **programmed** rules from **emergent** patterns. Document which is which.
- Natural (ecological) selection is indirect: organisms that survive and reproduce pass on
  genomes. Explicit fitness functions only exist in the separate *optimization* mode.
- No trait may carry an unconditional advantage; each has a cost (see `docs/algorithms/`).
- Extinction and negative results are valid outcomes. Never hardcode success.
- Statistical comparisons use independent runs (seeds) as experimental units, never correlated
  ticks of one run.
- Never fabricate metrics, screenshots, benchmark numbers or test results.

## 3. Architecture constraints

- Modular monolith. Engine packages (`app/simulation`, `app/environment`, `app/organisms`,
  `app/genetics`, `app/neural`, `app/evolution`, `app/learning`, `app/analytics`) depend only
  on NumPy, Pydantic and the standard library. They must **not** import FastAPI, SQLAlchemy,
  websockets or anything in `app/api`, `app/persistence`, `app/realtime`.
  `tests/unit/test_architecture.py` enforces this.
- The engine runs headless (`python -m app.cli run ...`) and is fully testable from Python.
- Fixed timestep. Simulation rate, publication rate and rendering rate are independent.
- Determinism: same config + seed + external event sequence ⇒ identical state hash on the same
  platform and NumPy version. Each subsystem draws from its own named RNG stream.
- Organism state is a structure of arrays (`Population`), not one Python object per organism.
- The frontend renders authoritative server state; it never invents organism behaviour.
- Snapshots use a versioned `.npz` + JSON header format loaded with `allow_pickle=False`.

## 4. Repository layout

```
backend/app/          Python package (engine + API)        backend/tests/  pytest suites
backend/migrations/   Alembic migrations                   frontend/src/   React + TS app
docs/architecture/    system design + Mermaid diagrams     docs/algorithms/ algorithm notes
docs/learning/        educational guides                   docs/decisions/  ADRs
docs/research/        experiment write-ups with measured results
experiments/          example experiment configs (JSON)    benchmarks/      perf scripts
scripts/              launcher + utilities
```

## 5. Commands

Backend (from `backend/`, Windows PowerShell):

```powershell
py -3.13 -m venv .venv; .\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest -q                 # all tests
.\.venv\Scripts\python -m pytest -q -m "not slow"   # fast suite
.\.venv\Scripts\python -m ruff check . ; .\.venv\Scripts\python -m ruff format --check .
.\.venv\Scripts\python -m alembic upgrade head      # migrate database
.\.venv\Scripts\python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
.\.venv\Scripts\python -m app.cli run --preset first-life --ticks 2000   # headless run
```

Frontend (from `frontend/`):

```powershell
npm install
npm run dev          # http://127.0.0.1:5173 (proxies /api to :8000)
npm run lint ; npm run typecheck ; npm run test ; npm run build
npm run e2e          # Playwright (needs backend running or uses webServer config)
```

Whole stack: `Start-GENESIS.bat` at the repository root.

## 6. Coding standards

- Python ≥ 3.11 syntax only (CI runs 3.11 and 3.13). Ruff for lint + format, line length 100.
- Type hints everywhere; NumPy arrays documented with shape and dtype in docstrings.
- Pure functions for physics/metabolism; phases mutate state explicitly in `engine.py`.
- TypeScript strict mode, ESLint + Prettier. No `any` without a comment explaining why.
- Prefer small modules with one responsibility. Patterns only where they solve a problem
  (Strategy for controllers, Observer for events, Repository for persistence, Command for
  session control, State machine for the run lifecycle).
- Every algorithm gets a docstring that names its complexity.

## 7. Testing rules

- Unit tests for every algorithm; property/invariant tests (Hypothesis) for engine state;
  integration tests for API + persistence + WebSocket; Vitest for frontend logic;
  Playwright for workflows.
- Numerical code is validated against an established library (SciPy) where one exists.
- Do not claim a test passed unless it was executed in this session.

## 8. Hardware constraints

Target machine: Windows, Intel Core i5 12th gen, 16 GB RAM, no dedicated GPU.
No paid APIs, cloud services or GPU requirements. Profile before optimizing; record measured
numbers in `docs/research/performance.md`.

## 9. Git workflow

- Remote: `https://github.com/walidchy/GENESIS.git`, branch `main`.
- Conventional commits (`feat(scope): ...`, `fix`, `test`, `docs`, `perf`, `refactor`, `ci`,
  `build`, `chore`). One coherent, verified change per commit. No filler commits.
- Never force-push, never rewrite published history, never commit secrets, virtual
  environments, `node_modules`, databases or generated experiment output.

## 10. Rules for future sessions

1. Inspect `git status` and `PROJECT_STATUS.md` first.
2. Work in vertical slices: implement → test → inspect behaviour → document → commit.
3. Update `PROJECT_STATUS.md` (verified results, limitations, next tasks) at milestone ends.
4. Keep the engine/API boundary clean; add an ADR in `docs/decisions/` for significant choices.
5. When something cannot be verified (no browser, no Postgres credentials), say so explicitly.
