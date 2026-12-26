# Mutation rate and a long drought

**Question.** Does the mutation rate change how a population comes through a long drought?

**Hypothesis, written before the runs.** Without mutation a population can only lose
variation, so it should do no better than one that mutates; a very high rate should cost
offspring that inherit poorly matched traits.

**Answer.** In the direction predicted, weakly. A population that never mutates did no better
than one at the default rate, and the population at a very high rate was about 9% smaller
through the drought and the recovery. The three conditions differ as a group; no single pair
is established after correcting for three comparisons. No run died out.

Design: [`experiments/drought-and-mutation.json`](../../experiments/drought-and-mutation.json) ·
one row per run: [`data/drought-and-mutation.csv`](data/drought-and-mutation.csv)

## Design

| | |
|---|---|
| World | `great-drought` preset on a 700 × 700 field: rule-based foragers, no hunters |
| Food | 250 pellets at the start, at most 600, regrowth 2.5 pellets per tick on an empty field |
| The drought | scheduled, the same in every run: from tick 1,200 to tick 2,100 regrowth is cut by 90% |
| What differs | `organisms.reproduction.gene_mutation_rate`: the chance that each gene of a newborn mutates: 0, 0.12 (the default) or 0.5 |
| Founders | 80 organisms, population cap 4,000 (never reached) |
| Runs | 8 seeds (401 to 408) per condition; 3,000 ticks each |
| Primary outcome | mean population over the second half of the run (ticks 1,500 to 3,000) |

The second half holds the last 600 ticks of the drought and the 900 ticks after it, so the
outcome measures how deep a population fell and how fast it came back.

## Result

![Mean population of every run, by mutation rate](figures/drought-and-mutation-runs.svg)

| Mutation rate | Runs | Mean population | 95% CI | SD | Extinct |
|---|---:|---:|---:|---:|---:|
| 0 | 8 | 295.4 | 275.0 to 315.7 | 24.4 | 0 |
| 0.12 | 8 | 291.3 | 273.8 to 308.8 | 21.0 | 0 |
| 0.5 | 8 | 267.0 | 253.3 to 280.6 | 16.3 | 0 |

The means differ as a group: Welch's ANOVA F(2, 13.6) = 5.05, p = 0.023, η² = 0.293;
Kruskal–Wallis H = 6.59, p = 0.037. After Holm's correction no pair stands out:

| Pair | Difference | 95% CI | Hedges' g | p | Adjusted p |
|---|---:|---:|---:|---:|---:|
| 0 against 0.12 | +4 | −20 to 29 | 0.17 | 0.72 | 0.72 |
| 0 against 0.5 | +28 | 6 to 51 | 1.30 | 0.018 | 0.053 |
| 0.12 against 0.5 | +24 | 4 to 45 | 1.22 | 0.022 | 0.053 |

The first row is the part of the hypothesis about no mutation: the interval runs from 20
fewer to 29 more organisms, so a difference larger than about a tenth of the population is
excluded and anything smaller is open. The other two rows point the way the hypothesis said,
each short of the corrected threshold.

![Population over time](figures/drought-and-mutation-population.svg)

Every population grew to about 640 organisms before the drought, fell to its lowest point
around tick 2,120, just after the rain returned (112, 107 and 93 organisms on average), and
was back to between 560 and 590 by tick 3,000. The final populations do not differ
(F(2, 14.0) = 0.78, p = 0.48): what a high mutation rate cost was depth in the trough, not the
ability to recover.

## What mutation changed (exploratory)

These outcomes were not declared in advance. They are leads, not findings.

| | 0 | 0.12 | 0.5 | Test (Welch's ANOVA unless named) |
|---|---:|---:|---:|---|
| Genetic diversity at the end | 0.20 | 0.47 | 0.81 | F(2, 12.0) = 1005, p < 0.001 |
| Species at the end | 1 | 4.9 | 15.1 | Kruskal–Wallis p < 0.001 |
| Births per run | 1,477 | 1,555 | 1,626 | F(2, 13.8) = 12.6, p < 0.001 |
| Mean age at death (ticks) | 755 | 709 | 640 | F(2, 13.6) = 15.5, p < 0.001 |
| Mean inherited lifespan | 2,506 | 2,578 | 2,868 | F(2, 11.8) = 12.4, p = 0.001 |
| Mean thermal tolerance | 7.9 | 8.5 | 9.8 | F(2, 10.4) = 38.9, p < 0.001 |
| Mean carnivory | 0.02 | 0.06 | 0.14 | F(2, 10.9) = 53.7, p < 0.001 |

![Genetic diversity over time](figures/drought-and-mutation-mean-pairwise-distance.svg)

Diversity behaves as the first half of the hypothesis assumed: without mutation it only
falls (from 0.22 among the founders to 0.20), and it rises with the rate.

The last three rows are a warning about reading the others. One mutation in ten replaces a
gene with a value drawn evenly from its whole range, which pulls every trait towards the
middle of that range whatever selection does: 4,250 ticks for lifespan, 13.5 degrees for
thermal tolerance, 0.5 for carnivory. Founders start below all three, and the three traits
moved up in step with the mutation rate. At a rate of 0.5 a population is not only more
varied, it is pushed away from the founders' values. The smaller population at that rate may
be the cost of this push (a longer potential life and a wider comfort band are paid for every
tick) and not of poorly matched offspring as such. This experiment cannot tell the two apart.

## What this does not show

- That mutation helps a population adapt to drought. No condition recovered better than the
  population that could not change at all, within the precision of eight runs.
- An optimum mutation rate. Three values were tried.
- Anything about a drought that kills. Every run survived; the hypothesis about variation
  matters most when populations fail, and none did. A harsher drought is the experiment that
  would test it.
- The cause of the cost at 0.5, as explained above.

## Reproduce

```powershell
cd backend
.\.venv\Scripts\python -m app.cli experiment ..\experiments\drought-and-mutation.json --workers 6
.\.venv\Scripts\python ..\scripts\research_figures.py ..\experiments\output\drought-and-mutation.json --series population mean_pairwise_distance
.\.venv\Scripts\python ..\scripts\verify_research.py drought-and-mutation
```

Engine 0.3.0, commit `ae4aa11`, Python 3.13.2, NumPy 2.5.5, Windows 11, 6 worker processes.
