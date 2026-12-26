# Algorithm notes

What the engine computes, in words and formulas, with what is programmed kept apart from what
is left to emerge. Each note names the code it describes, the tests that check it and its
limits. A note describes the engine as it is: when the code changes, the note changes in the
same commit.

| Note | Covers |
|---|---|
| [Inherited traits and what they cost](traits-and-costs.md) | the eleven genes, the energy budget, why no trait is free, reproduction |
| [Learning within a lifetime](learning.md) | tabular Q-learning, inborn tables, what is inherited and what is acquired |
| [A memory of places](memory.md) | what is remembered and forgotten, its upkeep, the six memory senses, the marked line and its control |
| [Statistics](statistics.md) | the unit of analysis, distribution functions, every test and its SciPy reference, the guided comparison |
| [Survival analysis](survival-analysis.md) | censored runs, Kaplan–Meier curves, the log-rank test |
| [Population dynamics](population-dynamics.md) | hunters and grazers against the Lotka–Volterra model |

Decisions about how the system is built are recorded in [`../decisions/`](../decisions/).
What the experiments run with these rules found is in [`../research/`](../research/).

## Conventions

- **Programmed** means a rule written in the code. **Emergent** means a pattern that the rules
  do not state and that an experiment has to measure. A note says which is which.
- **Inherited** values live in the genome and pass to offspring with mutation. **Acquired**
  values are made during one life and die with it.
- An organism is a simplified computational model. A note may say that an organism "prefers"
  an action when its estimate for that action is the highest; it never says that an organism
  understands, intends or feels.
- Numbers quoted as results were measured in a run of this repository, and the note says
  which. Numbers quoted as defaults are read from `backend/app/simulation/config.py`.
