# GENESIS Roadmap

What is built, what is not, and the order in which the rest will be taken up. A box is ticked
only when the thing was verified: its tests were executed and its behaviour was looked at in
the running application. The evidence is in [`PROJECT_STATUS.md`](PROJECT_STATUS.md).

## Built and verified

### The engine

- [x] Deterministic fixed-timestep engine with explicit phases, named random streams and a
      state hash
- [x] World: procedural biomes, temperature field, obstacles, closed or wrap-around edges
- [x] Food that regrows toward a carrying capacity set by the fertility of the ground
- [x] Day and night, seasons, and six events (drought, bloom, heatwave, cold snap, meteor,
      migration), scheduled or caused by hand
- [x] Organisms as a structure of arrays: eleven genes, eight senses, energy, health, aging,
      death with its cause recorded
- [x] Every trait has a cost ([decision 0009](docs/decisions/0009-every-trait-is-paid-for.md))
- [x] Asexual reproduction with mutation, a population cap that blocks births, full ancestry
- [x] Simulated species by genetic clustering
- [x] Predation through an evolvable diet gene, with digestion time
- [x] Controllers: random, rule-based, neural (inherited weights), tabular Q-learning,
      inherited action values, hybrid
- [x] Memory of places with fading, limited room and an energy cost, in a marked line so
      that its effect can be measured against organisms without it
- [x] Headless command line for runs and experiments

### Time

- [x] Versioned snapshots without pickle, validated on load; a continued run equals an
      uninterrupted one
- [x] Keyframes every 100 ticks and exact rebuilding of any past tick by re-simulation
- [x] Branching a new timeline from a past tick, unchanged or with an event; the original
      stays as it was
- [x] Saving a moment to a file and opening it again in the browser
- [x] The original's population drawn behind a branch's, for comparison

### Experiments and statistics

- [x] Designs as conditions times seeds with a question, a hypothesis, a control and one
      declared primary outcome
- [x] Runs in worker processes, stored with one row per run and its state hash; an
      experiment can be cancelled, and one that a stopped server left unfinished is marked
      as interrupted
- [x] 22 outcomes; a catalogue of 105 parameters taken from the configuration model
- [x] Statistics on NumPy, validated against SciPy: descriptive, confidence intervals, t-tests
      (Student, Welch, paired), ANOVA (one-way, Welch), Brown–Forsythe, Kruskal–Wallis,
      Mann–Whitney, chi-square, Pearson, Spearman, effect sizes, bootstrap, permutation, Holm,
      Kaplan–Meier, log-rank
- [x] Guided reading of a result; exploratory outcomes labelled as such
- [x] Export: CSV, JSON, printable report
- [x] Lotka–Volterra model as a yardstick for hunter and grazer runs

### The laboratory in the browser

- [x] Live 3D world with orbit camera, follow mode, picking, frame interpolation, six
      colourings with legends, and adaptive quality
- [x] Flat 2D map for a browser without graphics acceleration, or one that loses it
- [x] A home page on a real run, started when the page opens and released when it closes;
      the lab carries on with that run
- [x] A stream paced by the page: a slow page is sent the latest frame, never a backlog
- [x] One set of design tokens behind every screen, and a designed state for an engine that
      is not running
- [x] Instruments: vital figures, tree of life, organism inspector (body, genome, senses,
      action, network activations, learner's values, memory, family)
- [x] Opening an organism from the keyboard or a button, without pointing at it
- [x] Time dock with branching and event markers; field notes written from recorded data
- [x] Experiment designer and result pages with strip plots, mean bands and survival curves
- [x] Keyboard shortcuts for the lab

### Research

- [x] Seven notes with measured results, including the predictions that failed
      ([`docs/research`](docs/research/README.md))
- [x] The per-run table of every published experiment and a script that makes runs again
      and compares their hashes
- [x] Engine throughput measured on the target laptop

### Quality

- [x] Unit, property and integration tests for the backend; an architecture test for the
      engine's imports
- [x] Unit tests for the frontend logic and pages
- [x] Browser tests of the whole application (Playwright)
- [x] A test that every relative link in the documentation leads somewhere
- [x] Continuous integration; Windows launcher

## Not built yet

In the order they will be taken up. Each is introduced as a rule of the engine with a cost,
a way to switch it off, tests, and an experiment that measures what it does. A feature that
is switched off must leave a run bit-identical, as the features above do.

1. **Signals between organisms.** A signal with an energy cost, a limited range and imperfect
   reliability; a sense that hears it; an overlay that shows who heard whom; an experiment
   on whether signalling changes survival or reproduction. No social outcome is written in.
2. **A richer ecosystem.**
   - [ ] Disease that spreads by contact, with an inherited resistance that has a cost
   - [ ] Carcasses that decay and return food to the ground
   - [ ] Sexual reproduction with crossover, as an option beside the asexual rule
   - [ ] Water and humidity as a second resource
   - [ ] A resource that does not regrow
3. **A scientific observer.** Explanations of what happened in a run, each one tied to the
   recorded numbers it rests on, and worded as correlation unless an experiment showed more.
   The field notes of the lab are the starting point. No language model is needed for it.
4. **More of the time machine.**
   - [ ] Two timelines side by side, with their differences by outcome
   - [ ] Inspecting a past moment without branching from it
5. **More of the inspector.**
   - [ ] Two organisms compared trait by trait
   - [ ] A profile of a species: its traits against the rest of the living
   - [ ] The history of what a learner was rewarded for
6. **Learning guides** in `docs/learning/`, each linked to a world or an experiment that
   shows what it explains.
7. **Experiments with more than one varied parameter**, and correlation and chi-square
   offered in the result page (both exist in the statistics library).
8. **An optimisation mode with an explicit fitness function**, kept apart from the worlds,
   where selection is only ever ecological.
9. **Societies, as an experiment.** Only after signals: territory, sharing, division of
   labour, each measured and none assumed. Not a claim about human societies.
10. **A release.** A version number, PostgreSQL verified against a real server, an
    accessibility review, the engine measured on a second machine.

## Open research questions

Leads from the notes in [`docs/research`](docs/research/README.md). None of them is answered.

- Does a wide thermal tolerance pay for itself where the climate swings? Its cost is new in
  engine 0.3.0 and has not been tested.
- A drought that kills: every run of the published one survived, so it says nothing about
  which traits come through a collapse.
- The hybrid controller against inherited instinct on new seeds: one exploratory test
  favoured it, and an exploratory result is a lead, not a finding.
- Memory for organisms with a neural controller, and a memory size that is itself inherited.
- Whether the injury of a meteor should be remembered as a place to avoid.
