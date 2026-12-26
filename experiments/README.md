# Experiments

Each file here is an experiment design: a question, a hypothesis written before the runs, the
conditions to compare, and the seeds every condition is run with. One (condition, seed) cell is
one independent headless run, and runs are the unit of every statistical test.

```powershell
cd backend
.\.venv\Scripts\python -m app.cli experiment ..\experiments\food-supply.json
```

The command prints the primary outcome per condition with its confidence interval, the guided
comparison, and writes the full result (`.json`) and one row per run (`.csv`) to
`experiments/output/`, which is not committed. Measured results that are worth keeping are
written up in `docs/research/`.

## The designs

| Design | Question | Conditions × seeds × ticks |
|---|---|---|
| `food-supply.json` | Does a richer food supply carry a larger population in the long run? | 3 × 8 × 3,000 |
| `controllers.json` | How much of a population's success comes from the way its members decide what to do? | 3 × 8 × 3,000 |
| `predator-prey.json` | Does the time a hunter needs to digest a kill decide whether hunters and grazers coexist? | 3 × 8 × 4,000 |
| `drought-and-mutation.json` | Does the mutation rate change how a population comes through a long drought? | 3 × 8 × 3,000 |
| `learning-scarce-food.json` | Where food is so thin that finding it decides who lives, does learning during life help a population, compared with inheriting behaviour alone? | 6 × 10 × 8,000 |
| `learning-sufficient-food.json` | Where food is easier to find, does learning during life still change how large a population a world carries? | 6 × 10 × 8,000 |
| `cost-of-a-long-life.json` | Does paying upkeep for a long potential life make populations evolve shorter inherited lifespans? | 3 × 8 × 20,000 |
| `memory-in-competition.json` | Where food grows in patches, does a line that remembers where it ate take over from a line that does not, when both live off the same food? | 3 × 12 × 6,000 |
| `memory-even-food.json` | Does the remembering line still gain when food grows evenly everywhere? | 3 × 12 × 6,000 |
| `memory-even-food-more-seeds.json` | The same question on 24 new worlds, written after the first run left it open | 3 × 24 × 6,000 |
| `memory-whole-population.json` | Does a world carry more organisms when all of them remember where they ate than when none does? | 3 × 10 × 5,000 |
| `memory-upkeep.json` | How much must a memory cost to keep before the line that has one stops gaining on the line that has none? | 4 × 12 × 6,000 |

Each design names one primary outcome and, where it has one, a control condition that the
others are compared with.

## The fields

| Field | Meaning |
|---|---|
| `preset`, `base` | The world every condition starts from. |
| `conditions[].overrides` | What differs in a condition, as nested or dotted config keys. |
| `seeds` | Shared by all conditions, so two conditions can be compared seed by seed. |
| `ticks` | Length of each run. A world whose population dies out is still simulated to the end, so its food and its events stay real; the tick of the extinction is recorded. |
| `primary_outcome` | The outcome the question is about, chosen before looking at the runs. |
| `control` | Optional. The condition every other one is compared with, and with nothing else. |

## What a result records about itself

A result is meant to be read long after the runs, so it carries what is needed to judge and to
repeat it: the design as it was submitted, every run with its seed, its final state hash and
its outcomes, the label and description each outcome had at the time, and where the result came
from. The last part names the engine version, the commit of the code, whether the code under
`backend/app` had changes that were not committed (in which case the commit alone does not
reproduce the result, and the report says so), the Python and NumPy versions, the platform, the
number of worker processes and the time taken.

Two runs with the same engine version, configuration and seed end in the same state hash on
the same platform and NumPy version. A different engine version means different rules: its
results are not comparable run for run, and its snapshots are refused.
