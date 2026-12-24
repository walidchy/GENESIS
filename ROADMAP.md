# GENESIS Roadmap

Each milestone is a vertical slice. A box is ticked only after its acceptance criteria were
verified (tests executed, behaviour inspected). See `PROJECT_STATUS.md` for evidence.

## Milestone 0 — Project foundation
- [x] Repository initialization, conventions, license
- [x] Architecture design documentation
- [x] Backend foundation (FastAPI, settings, health endpoint)
- [x] Database configuration (SQLAlchemy + Alembic, SQLite default, PostgreSQL optional)
- [x] Frontend foundation (Vite, React, TypeScript strict, Tailwind)
- [x] Design system and brand assets (logo, icon, favicon)
- [x] Frontend ↔ backend communication
- [x] Basic branded landing page
- [x] Initial CI (GitHub Actions)
- [x] Windows launcher (`Start-GENESIS.bat`)
- [x] CONTRIBUTING.md, ROADMAP.md, PROJECT_STATUS.md, README

**Acceptance:** project starts locally; frontend talks to backend; initial tests pass; setup is
documented; git repository is clean.

## Milestone 1 — Living world ✅ complete
- [x] Deterministic fixed-timestep engine with explicit phases and named RNG streams
- [x] 2D world: dimensions, closed/wrap boundaries, procedural biomes, obstacles
- [x] Spatial hash grid (vectorized) for neighbourhood queries
- [x] Resource system with fertility-weighted regeneration
- [x] Organism movement, energy and metabolism with documented trade-offs
- [x] Aging and mortality with recorded causes (`starvation`, `damage`, `old_age`)
- [x] Random and rule-based controllers
- [x] Headless CLI runner
- [x] Live session: start, pause, resume, reset, step, speed
- [x] WebSocket streaming with latest-frame backpressure (tick is the monotonic sequence)
- [x] Basic real-time world visualization (Canvas 2D)

**Acceptance:** organisms move and consume resources; energy changes correctly; organisms die;
seeded runs are reproducible; no fake behaviour. **Verified** — see PROJECT_STATUS.md.

## Milestone 2 — Genetics and reproduction ✅ complete (inspector UI deferred)
- [x] Gene registry with valid ranges; genotype → phenotype expression
- [x] Asexual reproduction with energy cost, maturity, cooldown and population cap
- [x] Mutation operators (Gaussian drift, reset, neural-weight perturbation) with bounds
- [x] Inheritance and lineage (generations, lineage ids, recorded causes of death)
- [x] Genetic diversity metrics (trait variance, sampled pairwise distance, lineage diversity)
- [x] Population analytics — [ ] organism inspector UI (deferred to the frontend milestones)

**Acceptance:** offspring inherit genomes; mutations obey probabilities and bounds;
reproduction consumes energy; lineages evolve. **Verified** — see PROJECT_STATUS.md.

## Milestone 3 — Neural intelligence 🟡 core complete
- [x] NumPy MLP (configurable architecture, activations, deterministic init, inherited weights)
- [x] Sensor registry with normalized inputs; decoded action outputs (turn, throttle, eat)
- [x] Neuroevolution through inheritance + mutation
- [x] Baselines available as controllers: random, rule-based, neural
- [ ] Controlled evolutionary optimization mode (explicit fitness, selection, elitism)
- [ ] Neural network inspector with real activations; two-organism comparison
- [ ] Multi-seed controller comparison experiments

**Acceptance (core):** neural outputs drive actions; weights are inherited and mutated — **verified**
in a running `neural-minds` session. The optimization mode, activation inspector and multi-seed
comparisons remain to build.

## Milestone 4 — Premium simulation experience
- [ ] Procedural instanced organisms, terrain, resource particles
- [ ] Frame interpolation (render rate independent of simulation rate)
- [ ] Camera: pan, zoom, orbit, follow, reset, overview, smooth transitions
- [ ] Selection, observation mode, keyboard shortcuts, touch
- [ ] Scientific overlays with legends
- [ ] Performance monitor and adaptive quality
- [ ] Binary frame encoding (justified by measurement)

**Acceptance:** polished visuals; rendering reflects authoritative state; performance measured;
no resource leaks on repeated navigation.

## Milestone 5 — Experiment Studio
- [x] Ten curated presets with scientific questions (each preset carries its research question)
- [ ] Environmental events (scheduled and manual) recorded on the timeline
- [ ] Schema-driven parameter editor with validation and descriptions
- [ ] Persistence of experiments, runs, metrics, events, organism summaries
- [ ] Multi-seed batch runs (headless)
- [ ] Experiment history; JSON import/export; CSV export

**Acceptance:** experiments can be configured, saved and rerun; results stored; invalid
parameters rejected.

## Milestone 6 — Research Analytics
- [ ] Statistics library (descriptive, CIs, t-tests, Mann–Whitney, ANOVA, Kruskal–Wallis,
      chi-square, effect sizes) validated against SciPy
- [ ] Assumption checks and guided test selection
- [ ] Charts: population, births/deaths, survival (Kaplan–Meier), trait distributions,
      box plots, scatter, correlation matrix, lineages, event annotations
- [ ] Multi-seed comparisons with interpretation

**Acceptance:** calculations validated; assumptions documented; results from real data.

## Milestone 7 — Advanced ecosystem
- [ ] Biome effects, day/night cycle, seasons
- [ ] Resource categories (renewable, high-energy, hazardous, carcass)
- [ ] Predator–prey interactions; Lotka–Volterra comparison
- [ ] Optional sexual reproduction with crossover
- [ ] Genetic clustering (simulated species) with tracking
- [ ] Behaviour analysis metrics (aggregation, polarization, migration, home range)

**Acceptance:** rules configurable; earlier experiments stay reproducible; dynamics measured.

## Milestone 8 — Individual learning and communication
- [ ] Q-learning gridworld (educational) and Q-learning organism controller
- [ ] Lightweight memory (path-integrated food memory)
- [ ] Communication signals with energy cost; signal informativeness metric
- [ ] Learning vs evolution and memory vs no-memory comparisons

**Acceptance:** learning and evolution clearly distinguished; performance acceptable; claims
supported by experiments.

## Milestone 9 — Replay and alternative timelines
- [ ] Versioned snapshot persistence (no pickle), validation on load
- [ ] Exact restoration (continuation equals uninterrupted run)
- [ ] Replay via keyframes + deterministic re-simulation; historical banner
- [ ] Branching from snapshots; timeline comparison

**Acceptance:** snapshots restore equivalent state; branches preserve originals; historical and
live state clearly distinguished.

## Milestone 10 — Final professional release
- [ ] Visual refinement, accessibility and responsive review
- [ ] Security review
- [ ] End-to-end tests (Playwright)
- [ ] Learning guides, ADRs, research write-ups with measured results
- [ ] Versioned release

**Acceptance:** core workflows functional; limitations documented; build and tests pass;
scientific claims supported by measurements.
