# Changelog

What changed in GENESIS, for someone who uses it or builds on it. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). No version has been released yet:
everything below is on `main`. Results of a simulation depend on the engine version, which
is recorded in every snapshot and experiment result; it is noted here when it changes.

## [Unreleased]

Engine version 0.3.0.

### Added

**The engine**

- A deterministic, fixed-timestep simulation: the same configuration, seed and events give
  the same SHA-256 state hash on the same platform and NumPy version. Each subsystem draws
  from its own named random stream.
- A world of procedural biomes with a temperature field, obstacles, closed or wrap-around
  edges, and food that regrows toward a carrying capacity set by the fertility of the ground.
- Day and night, seasons, and six environmental events (drought, bloom, heatwave, cold snap,
  meteor, migration) that can be scheduled in a configuration or caused by hand.
- Organisms as a structure of arrays: eleven heritable genes, eight senses, an energy budget,
  health, aging, and death with its cause recorded (starvation, damage, old age, predation).
- Asexual reproduction with mutation, a population cap that blocks births instead of culling,
  a full ancestry record, and simulated species formed by genetic clustering.
- Predation through an evolvable diet gene, with a digestion time after each kill.
- Six controllers behind one interface: random, rule-based, neural (a small network whose
  weights are inherited and mutated), tabular Q-learning, inherited action values, and a
  hybrid that inherits values and also learns.
- A memory of places: organisms of a marked line remember where they ate and where they were
  hurt, in a few slots that fade, compete for room and cost energy to keep.
- Exact, versioned snapshots (`.npz` with a JSON header, loaded without pickle) and a
  timeline of keyframes from which any past tick is rebuilt by re-simulation.
- Eighteen preset worlds, each built around a question.

**The laboratory in the browser**

- A home page that opens on a real world, started when the page opens and released when it
  closes, above what the experiments measured and the fourteen phases of a tick. The lab
  opens on that same world, at the tick it has reached and with its history since tick 0.
- A live 3D view of the world (Three.js), set in a sea under a sky that follows the world's
  day, with an orbit camera, follow mode, picking, six ways to colour the organisms and
  adaptive quality, and a flat 2D map with the same colours, selection and event placement
  for a browser that has no graphics acceleration or loses it.
- Instruments: the vital figures of the world, a tree of the species that formed, and an
  inspector that shows an organism's body, genome, senses, action, family, the activations
  of its network, what a learner compared, and the places it remembers.
- A time dock: the population over time, event markers, and branching a new timeline from
  any past tick, unchanged or starting with an event. The original is never modified.
- Saving the exact current moment to a file and opening it again.
- A research page: design an experiment (question, hypothesis, one varied parameter,
  conditions, a control, seeds, length, one primary outcome), run it, and read the result.

**Experiments and statistics**

- Experiments described as conditions times seeds, run headless in worker processes, stored
  with one row per run and the state hash each run ended in. A result records the engine
  version, the commit, and whether the source differed from that commit.
- 22 outcomes and a catalogue of 105 tunable parameters derived from the configuration model.
- Statistics written on NumPy and checked against SciPy in the test suite: descriptive
  statistics and confidence intervals, Student's, Welch's and paired t-tests, one-way and
  Welch's ANOVA, Brown–Forsythe, Kruskal–Wallis, Mann–Whitney U, chi-square, Pearson and
  Spearman correlation, Cohen's d, Hedges' g, Cliff's delta, bootstrap intervals, permutation
  tests, Holm's correction, Kaplan–Meier curves and the log-rank test.
- A guided reading of a result that states the null hypothesis, the test chosen and why, the
  decision, the effect size, and a warning when the population cap decided the outcome.
- Export as CSV (one row per run), JSON (the full record) and a printable report.
- Twelve example designs in `experiments/`, and a command line for runs and experiments.

**Research notes and documentation**

- Seven research notes written from stored results, including predictions that failed, with
  the per-run table of each experiment and a script that makes any run again and compares
  its hash with the published one.
- Measured engine throughput by world and by population size on the target laptop.
- Notes on the algorithms, fourteen architecture decision records, and the system as built.
- A film of the running application at the top of the README, and the script that records it
  (`frontend/scripts/film.mjs`).

**Quality**

- Backend unit, property and integration tests, an architecture test that keeps the engine
  free of web and database imports, frontend unit tests, and browser tests that drive the
  whole application: the lab, time travel, the flat map and an experiment end to end.
- A check that every relative link in the documentation leads somewhere.
- Continuous integration on Python 3.11 and 3.13 and Node 24.
- A Windows launcher that checks tools, configuration and ports before starting anything.

### Changed

- Engine 0.3.0: a long potential lifespan and a wide thermal tolerance now cost energy to
  keep, so that no trait is free. Results from earlier engine versions are not comparable.
- Nearest neighbours are found with a search disc that grows until it holds one.
- The three learning worlds share one thin-food world, so that they differ only in how
  their organisms decide.
- A page asks the engine for each frame and is sent the latest one. A page that draws
  slowly shows the present with fewer pictures, where it used to fall further and further
  behind ([decision 0014](docs/decisions/0014-a-page-asks-for-each-frame.md)).
- The 3D scene is drawn only with graphics acceleration; drawn in software it slowed the
  engine beside it tenfold
  ([decision 0013](docs/decisions/0013-the-scene-needs-graphics-acceleration.md)).
- One visual language on every screen: one type scale with nothing under 10 px, figures in
  the text face, one radius for controls, one curve of motion, panels with a hairline border
  and neither blur nor glow, and the same header on every page that is not the lab.
- The flat map draws only when its picture would differ; a paused world costs it nothing.
- A world that nobody is watching is paused.

### Fixed

- Fatal damage now kills; before, an organism at zero health lived on.
- Founders and migrants are no longer placed on ground where nothing can survive.
- A live engine is never used by two threads, even after a request is cancelled.
- Cancelling an experiment interrupts the runs that are under way.
- A run is simulated to its last tick after an extinction, so that runs of one experiment
  cover the same span.
- A stored result is read with the outcomes it measured, not with today's list.
- A tiny p-value is written as p < 0.001, never as p = 0.000.
- An interval is drawn only where its quantity can be, and a share no higher than one.
- A sentence about two groups gives its interval in the direction it speaks of.
- A pause is told to the viewers; before, the page could go on showing a run in progress.
- An event asked of a paused world is shown as waiting for the next tick; before, nothing
  showed until the next step.
- The flat map is coloured by what the page asks for, fits beside the panels and takes
  clicks; before, placing a meteor did nothing there.
- The experiments page can be reached from the interface.
- The tick and the measured speed are two separate texts; read together they looked like
  one number.
- Unusable input on the command line is explained in one line per problem.
- A key acts on what the page shows at that moment; on a busy machine, Space pressed right
  after a pause could pause again.
- What a skipped frame said only once, a changed world or an event, is kept for each viewer.
- A browser that draws in software is given the flat map even when it reports acceleration,
  and the flat map takes over when the browser takes the 3D context away.
- With the engine stopped, the lab, the experiments and the home page say so; before, the
  lab showed instruments full of zeros with buttons that did nothing.
- Deleting an experiment is asked first; one click used to remove it with every run.
- A number that is not allowed in a design is marked, and no total is worked out from it.
- In the tree of life, the line down to a later species no longer crosses a name.
- The first label under a strip plot is no longer cut off.
- The header's links can be skipped from the keyboard, and each link to a research note
  says which note it opens.
