<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/genesis-logo-dark.svg" />
    <img src="assets/brand/genesis-logo-light.svg" alt="GENESIS" width="420" />
  </picture>
</p>

<p align="center"><strong>An artificial life laboratory: digital organisms that evolve, learn and remember, and the tools to run experiments on them.</strong></p>

GENESIS simulates a population of digital organisms in a two-dimensional world. Each organism
has eleven heritable genes, eight senses, an energy budget and a controller that turns what it
senses into movement. Organisms forage, hunt, reproduce with mutation, age and die. Nothing
tells them how to behave and no score rewards them: an organism that survives long enough to
reproduce passes its genome on, and that is the only selection there is.

Around the engine is a laboratory. You can watch a world live, open any organism and read its
genome, its senses and what it remembers, go back to a past moment and branch a different
history from it, and design an experiment that runs on several seeds and is read with
inferential statistics.

> GENESIS does not create life or conscious entities. An organism here is a row of numbers
> that a few rules update. Every behaviour on screen comes from those rules, and every figure
> comes from the simulation.

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/screenshots/landing.png" />
    <img src="docs/film/genesis.webp" alt="The live laboratory in motion: the camera turns around an island of organisms in the sea, and a meteor falls on it" width="900" />
  </picture>
</p>

## What you can do with it

The whole tour in 54 seconds, captioned and without sound. It was recorded from the running
application; the file is [`docs/film/genesis.mp4`](docs/film/genesis.mp4).

https://github.com/user-attachments/assets/1545fddf-256b-4e4f-99b0-bb8d0bc2b10f

### Watch a world live

<p align="center">
  <img src="docs/screenshots/lab.png" alt="The live laboratory: a 3D world of organisms with the world's vital figures beside it and the population over time below" width="900" />
</p>

Eighteen preset worlds, each built around a question: a balanced world, scarcity, hunters and
grazers, a long drought, a mass extinction, brains that start random, organisms that learn
during life. Play, pause, step one tick at a time, change the speed (the page shows the speed
the machine really reaches), colour the organisms by species, energy, diet, health,
generation or memory, and cause a drought, a bloom, a heatwave, a cold snap, a meteor or a
migration yourself. The home page already runs a world when it opens; the lab carries on with
that one, at the tick it has reached.

The world is drawn in 3D with Three.js. A browser without graphics acceleration is given the
same laboratory on a flat map, with the same colours, selection and events: drawn in software,
the 3D scene slows the engine beside it tenfold.

<p align="center">
  <img src="docs/screenshots/flat-map.png" alt="The flat map: the same world and instruments, drawn in two dimensions" width="900" />
</p>

### Open an organism

<p align="center">
  <img src="docs/screenshots/organism.png" alt="The organism inspector: body, genome, senses and the places one organism remembers" width="900" />
</p>

Click an organism, or step through the living with N and P. The inspector shows its body, its
genes next to the population's mean, what it sensed in its latest tick and what it did, its
ancestors and how many children it has. For an organism with a neural controller it shows the
activations of its network; for a learner, the values it compared; for an organism that
remembers, the places it holds and how strong each memory still is. All of it is read from the
engine at that tick.

### Follow the species

<p align="center">
  <img src="docs/screenshots/tree-of-life.png" alt="The tree of life: simulated species branching over time" width="900" />
</p>

Genomes that drift far enough from the rest are counted as a new simulated species. The tree
shows when each one split off, how many of its members are alive, and which have died out.
Reproduction here is asexual, so this describes divergence; it is not the biological notion of
a species.

### Go back and branch

<p align="center">
  <img src="docs/screenshots/timelines.png" alt="Two timelines: the original run and a branch that started with a drought" width="900" />
</p>

A run keeps a keyframe every 100 ticks. Pick any past moment and branch a new timeline from
it, unchanged or starting with an event. The engine rebuilds that exact moment by replaying
from the nearest keyframe; the original is never touched and stays one click away. A branch
that changes nothing repeats the original number for number, which is tested. The current
moment can also be saved to a file and opened again later.

### Run an experiment

<p align="center">
  <img src="docs/screenshots/experiment-design.png" alt="The experiment designer: a question, a hypothesis, the parameter to vary, its conditions, the seeds and the primary outcome" width="900" />
</p>

<p align="center">
  <img src="docs/screenshots/experiment-result.png" alt="An experiment's result: the mean population per condition with confidence intervals, every run as a point, and the statistical reading" width="900" />
</p>

State a question and a hypothesis, choose a parameter to vary and the conditions to compare,
the seeds, the length of a run and one primary outcome. Every (condition, seed) cell is one
independent world, run headless in a worker process. The result page compares the conditions
with a test chosen from the design (Welch's t-test or Welch's ANOVA, with a rank-based test as
a check and Holm's correction for the pairs), gives effect sizes and confidence intervals, and
warns when the population cap decided the outcome instead of the parameter. Runs are the units
of every test: ticks and organisms of one run are correlated and are never counted as
observations.

Results can be exported as CSV (one row per run, with the hash of the state each run ended
in), as JSON, and as a printable report. The statistics are written in this repository on
NumPy and checked against SciPy in the test suite.

## What has been measured

Twelve experiment designs were run in this repository and written up, from their stored
results, in seven notes. Three designs came out as predicted without reservation. The rest
failed, held in part or stayed open, and are reported the same way.

| Question | What was found |
|---|---|
| Does a richer food supply carry a larger population? | Yes, almost in proportion. |
| Does it matter how organisms decide? | Prediction failed: random, rule-based and neural populations were not shown to differ in size. |
| Does digestion time decide whether hunters and grazers coexist? | Partly. Fast digestion empties the world of grazers and the hunters then live on plants, which was not predicted. |
| Does the mutation rate change how a population comes through a drought? | Weakly: a very high rate cost about 9% of the population. |
| Is a population better off when its members learn during life? | Not shown. Learning with nothing inherited did clearly worse. |
| Does paying for a long potential life make lifespans evolve shorter? | Yes, at each step of the cost. |
| What is a memory of places worth? | A remembering line takes over from one that does not; a whole population that remembers was not shown to be larger. |

The notes, the per-run tables and a script that makes any run again and compares its hash
with the published one are in [`docs/research`](docs/research/README.md).

## Getting started (Windows)

You need **Python 3.11 or later** and **Node.js 20 or later**.

```powershell
git clone https://github.com/walidchy/GENESIS.git
cd GENESIS
.\Start-GENESIS.bat
```

The launcher checks your tools and ports, asks before it installs anything, starts the API on
`http://127.0.0.1:8000` and the interface on `http://127.0.0.1:5173`, and opens the browser.
`-Production` builds the interface and serves everything from one port; `-CheckOnly` verifies
the setup and starts nothing. No administrator rights are needed.

By hand:

```powershell
# the API
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# the interface, in a second terminal
cd frontend
npm install
npm run dev
```

Configuration is optional. Copy [`.env.example`](.env.example) to `.env` to change ports, the
database (SQLite by default, PostgreSQL through a URL) or the resource limits. The API listens
on `127.0.0.1` only.

## Without a browser

The engine runs headless, and everything the interface does to it is available from Python
and from the command line.

```powershell
cd backend
.\.venv\Scripts\python -m app.cli presets
.\.venv\Scripts\python -m app.cli run --preset predator-prey --ticks 2000 --seed 7
.\.venv\Scripts\python -m app.cli experiment ..\experiments\food-supply.json
```

The twelve designs in [`experiments/`](experiments/README.md) are the ones behind the research
notes, and a starting point for your own.

## How it is built

A Python engine owns the simulation; a React application draws what the engine reports. The
engine packages import NumPy, Pydantic and the standard library and nothing else, which a test
enforces, so the engine runs and is tested without the web stack.

```mermaid
flowchart LR
    Browser -- REST --> API[FastAPI]
    Browser -- WebSocket frames --> Live[Live sessions<br/>one thread per engine]
    API --> Jobs[Experiment runs<br/>worker processes]
    API --> DB[(SQLite or PostgreSQL)]
    Live --> Engine[Simulation engine<br/>NumPy, structure of arrays]
    Jobs --> Engine
    CLI[Command line] --> Engine
```

| Layer | Built with |
|---|---|
| Engine | Python 3.11+, NumPy, Pydantic |
| API | FastAPI, WebSockets, SQLAlchemy 2, Alembic |
| Interface | React 19, TypeScript (strict), Vite, Tailwind CSS 4, Three.js |
| Checks | pytest, Hypothesis, SciPy as the reference for the statistics, Ruff, Vitest, ESLint, Prettier, Playwright, GitHub Actions |

It was built and measured on a laptop: Intel Core i5 (12th generation), 16 GB of RAM, no
dedicated GPU. No paid service, cloud or GPU is needed. The engine alone runs the preset
worlds at 200 to 730 ticks per second there; the conditions of that measurement are in
[`docs/research/performance.md`](docs/research/performance.md).

More: [architecture](docs/architecture/README.md) · [algorithms](docs/algorithms/README.md) ·
[decisions](docs/decisions/README.md) · [roadmap](ROADMAP.md) · [status](PROJECT_STATUS.md) ·
[changelog](CHANGELOG.md) · [contributing](CONTRIBUTING.md).

## Tests

```powershell
cd backend;  .\.venv\Scripts\python -m pytest -q; .\.venv\Scripts\python -m ruff check .
cd frontend; npm run lint; npm run typecheck; npm run test
cd frontend; npm run e2e      # builds the interface and drives the whole application in a browser
```

The browser tests start their own API on port 8791 with an empty data folder, so they do not
touch a running instance or its database. On Windows they use the installed Edge. They expect
the 3D scene; on a machine without graphics acceleration set `GENESIS_E2E_SOFTWARE=1` and they
expect the flat map, as they do in continuous integration. What was run, when, and with what
result is in [`PROJECT_STATUS.md`](PROJECT_STATUS.md).

## Limits

- Organisms, traits and energy are abstractions. The parameters are choices of the model, not
  measurements of anything living.
- A run is reproducible for the same seed, configuration, events, platform and NumPy version.
  On another platform the last digit of a floating-point operation may differ.
- Evolution here is not guaranteed to improve anything. Populations go extinct, and
  predictions fail; both are results.
- Not built yet: signals between organisms, disease, sexual reproduction, and comparing two
  organisms side by side. The [roadmap](ROADMAP.md) lists what is done and what is not.

## License

[MIT](LICENSE) © 2026 Walid Chyboub
