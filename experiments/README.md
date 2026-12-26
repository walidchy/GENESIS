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

| Field | Meaning |
|---|---|
| `preset`, `base` | The world every condition starts from. |
| `conditions[].overrides` | What differs in a condition, as nested or dotted config keys. |
| `seeds` | Shared by all conditions, so two conditions can be compared seed by seed. |
| `ticks` | Length of each run. A world whose population dies out is still simulated to the end, so its food and its events stay real; the tick of the extinction is recorded. |
| `primary_outcome` | The outcome the question is about, chosen before looking at the runs. |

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
