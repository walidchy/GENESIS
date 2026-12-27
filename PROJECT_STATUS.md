# Project status

_Last updated: 2026-12-27._

What is built is listed in [`ROADMAP.md`](ROADMAP.md) and what changed in
[`CHANGELOG.md`](CHANGELOG.md). This file holds the evidence: which checks were executed, on
what, with what result, and what was not verified.

## Checks executed

All on the target laptop (Windows 11, Intel Core i5 12th gen, 16 GB, no dedicated GPU), on
2026-12-27, on the code as committed that day.

| Check | Command | Result |
|---|---|---|
| Backend tests | `python -m pytest -q` | 646 passed in 3 min 25 s |
| Backend lint and format | `ruff check .`, `ruff format --check .` | clean |
| Frontend format, types, lint | `prettier --check .`, `tsc -b --noEmit`, `eslint .` | clean |
| Frontend unit tests | `npm run test` | 187 passed in 27 files |
| Frontend build | `npm run build` | succeeds |
| Browser tests, with the graphics card | `npm run e2e` | 16 passed, 1 skipped (the software-only test) |
| Browser tests, without acceleration | `GENESIS_E2E_SOFTWARE=1`, same build | 16 passed, 1 skipped (the lost-context test) |
| Continuous integration | GitHub Actions on `main` | all four jobs green: Python 3.11, Python 3.13, frontend, browser tests on Linux |

The backend was last changed in the commit the 646 tests ran on. The browser tests start
their own engine on port 8791 with an empty data folder.

## The audit of 2026-12-27

Every page (home, lab, a running lab, the tree of life, an organism, the shortcut list, the
experiment designer, a result, an unknown address) was opened at 390, 820, 1440 and 2560
pixels wide and photographed; the pages were walked with the Tab key alone, opened with the
engine stopped, and the designer was given numbers it does not allow.

No page overflowed at any width and none wrote an error to the console. What was found, and
fixed the same day:

| Found | Now |
|---|---|
| Three frames for four pages: the experiments page had a bar of its own and the unknown address none | One header on every page that is not the lab |
| Two visual voices: tracked monospace capitals, monospace figures, twelve hand-written text sizes down to 8 px, a glow, blurred panels | One set of tokens; nothing under 10 px; no glow, no blur |
| With the engine stopped, the lab showed nine figures at zero and buttons that did nothing | A page that says so, with a way to try again; the same words on every page |
| One click deleted an experiment and all its runs | Asked first, in place |
| `-3` seeds gave "-6 runs, 0 ticks in total" | The field is marked and no total is shown |
| A line of the tree of life crossed the name of a species | Lines are drawn under the names |
| The first label of a strip plot read ",250" | It has room |
| The flat map drew 60 pictures a second with the world paused | It draws when the picture would differ: 0 paused, 21.5 running (measured) |
| Seven links named "Read the note", five header links before any content | Each link names its note; a link skips the header |
| A slow page fell behind the engine by up to 151 ticks | The page asks for each frame and gets the latest (decision 0014) |

Every interactive element reached by Tab shows a focus ring. Measurements are in
[`docs/research/performance.md`](docs/research/performance.md).

## Not verified

- **PostgreSQL.** The database is reached through a URL and SQLAlchemy; only SQLite was run.
- **A real phone.** The narrow layouts were checked in a desktop browser at 390 pixels.
  Touch on the 3D view (orbit with one finger, zoom with two) was not tried on a device.
  To check: build the interface (`npm run build` in `frontend/`), start the engine by hand
  with `--host 0.0.0.0` in place of `127.0.0.1`, open `http://<address of the laptop>:8000/`
  from a phone on the same network, then orbit, select and step a world. The launcher
  listens on `127.0.0.1` only, on purpose; stop the hand-started engine afterwards.
- **A screen reader.** Roles and names are asserted by the tests; no screen reader was run.
- **Other platforms.** CI runs the tests on Linux. macOS was not tried, and a state hash is
  only promised for one platform and NumPy version.
- **A second machine.** Every performance figure comes from one laptop.

## Known limits

- A page six times slower than the laptop keeps up; at twenty times slower it draws about one
  picture a second and a click can wait more than fifteen seconds.
- The 3D scene costs the engine beside it throughput even with acceleration (25 against 65
  ticks per second in one run); what takes the difference was not investigated.
- Space pressed twice before a frame arrives asks to play twice. The page shows the engine's
  state, so it does not guess the second press.
- A software renderer under a name the page does not know is given the 3D scene.
- Not built: signals between organisms, disease, sexual reproduction, comparing two
  organisms. The roadmap gives the order.

## Next

1. Signals between organisms, with a cost, a range and an experiment that measures them.
2. Two timelines side by side, and inspecting a past moment without branching from it.
3. A release: a version number, PostgreSQL against a real server, the engine on a second
   machine, a screen-reader pass.
