# Project Status

_Last updated: 2026-12-23_

## Current milestone

**Milestone 1 — Living world** (in progress). Milestone 0 is complete.

## Completed features

### Milestone 0 — foundation (verified)
- Standalone git repository, conventions, MIT license, CI workflow.
- Backend: FastAPI app factory, environment settings (`GENESIS_*`), consistent error envelope,
  `GET /api/v1/health` with database status, SQLAlchemy + Alembic (SQLite default, PostgreSQL
  via URL), automatic migrations on startup, safe static serving of the built frontend.
- Engine groundwork: validated `SimulationConfig`, named PCG64 random streams, toroidal/closed
  geometry, vectorized spatial hash grid.
- Frontend: Vite + React 19 + strict TypeScript + Tailwind 4, design system, brand assets,
  typed API client, backend status badge, routing, branded landing page.
- Windows launcher (`Start-GENESIS.bat`) with tool/config/port checks and `-CheckOnly`.
- Documentation: architecture overview, module boundaries, simulation loop, six ADRs,
  design system, README, `.env.example`.

## Verified test results

| Suite | Command | Result (2026-12-23) |
|---|---|---|
| Backend | `python -m pytest -q` | 48 passed |
| Backend lint | `ruff check .` + `ruff format --check .` | clean |
| Frontend | `npm run test` | 14 passed |
| Frontend static checks | `tsc -b`, `eslint .`, `prettier --check .` | clean |
| Frontend build | `npm run build` | succeeds |
| End-to-end (manual) | backend + Vite proxy, headless Edge screenshot | landing page shows "engine online v0.1.0", no console errors |
| Launcher | `Start-GENESIS.bat -CheckOnly` | detects running instances; rejects a port owned by another program |

## Environment observed on the development machine

| Tool        | Version  | Notes                                                       |
|-------------|----------|-------------------------------------------------------------|
| Python      | 3.13.2   | 3.11 also installed; backend venv uses 3.13                 |
| Node.js     | 26.13.1  | npm 11.20                                                   |
| PostgreSQL  | 18.3     | Windows service running; credentials not configured for us  |
| Docker      | 29.2.0   | optional                                                    |

## Open issues

- PostgreSQL support is implemented through SQLAlchemy URLs but has only been verified with
  SQLite (no PostgreSQL credentials available in this environment).
- The Claude-in-Chrome extension was not connected; visual checks use headless Edge through
  Playwright (`frontend/scripts/screenshot.mjs`).

## Known limitations

- No simulation is visible in the browser yet (Milestone 1).

## Technical debt

- `pytest` uses a project-local `--basetemp` because the system temp folder
  `pytest-of-HP` is not writable on the development machine.

## Next recommended tasks

1. Environment: procedural biomes, obstacles, resources.
2. Organisms: population arrays, sensors, controllers, physiology.
3. Engine tick loop, metrics, headless CLI, live sessions and WebSocket streaming.

## Recent important decisions

- GENESIS lives in its own repository nested in the Desktop folder; the surrounding Desktop
  repository (AutoSphere remote) is never touched.
- SQLite is the default database; snapshots will be stored as files, not rows.
