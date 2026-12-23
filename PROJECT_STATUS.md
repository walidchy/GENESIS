# Project Status

_Last updated: 2026-12-23_

## Current milestone

**Milestone 0 — Project foundation** (in progress)

## Completed features

- Repository initialized as a standalone git repository with remote
  `https://github.com/walidchy/GENESIS.git`.
- Repository conventions (`.gitignore`, `.gitattributes`, `.editorconfig`), MIT license.
- Persistent session context (`CLAUDE.md`) and milestone checklist (`ROADMAP.md`).

## Verified test results

_None yet — no code has been written._

## Environment observed on the development machine

| Tool        | Version  | Notes                                                       |
|-------------|----------|-------------------------------------------------------------|
| Python      | 3.13.2   | 3.11 also installed; backend venv uses 3.13                 |
| Node.js     | 26.13.1  | npm 11.20                                                   |
| PostgreSQL  | 18.3     | Windows service running; credentials not configured for us  |
| Docker      | 29.2.0   | optional                                                    |

## Open issues

- PostgreSQL credentials are unknown, so SQLite is the default development database.

## Known limitations

- Nothing implemented yet beyond documentation.

## Technical debt

- None yet.

## Next recommended tasks

1. Architecture documentation and backend scaffold.
2. Frontend scaffold with design system.
3. CI and Windows launcher.

## Recent important decisions

- GENESIS lives in its own repository nested in the Desktop folder; the surrounding Desktop
  repository (AutoSphere remote) is never touched.
