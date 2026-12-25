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
| `ticks` | Length of each run. A run that goes extinct ends early and is recorded as such. |
| `primary_outcome` | The outcome the question is about, chosen before looking at the runs. |
