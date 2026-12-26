# What a long inherited life costs

**Question.** Does paying upkeep for a long potential life make populations evolve shorter
inherited lifespans?

**Hypothesis, written before the runs.** Yes. In this world most organisms starve long before
old age, so a long inherited lifespan is upkeep paid for nothing. Without the cost the trait
is free to drift, and mutation, which is biased towards the middle of a gene's range, should
carry it upward. With the cost, selection should hold it lower, and lower still when the cost
is four times the default.

**Answer.** Yes, at each step. After 20,000 ticks the mean inherited lifespan stood at about
3,490 ticks where a long life is free, 2,470 at the default cost and 1,710 at four times that
cost. The founders' value was 2,500.

Design: [`experiments/cost-of-a-long-life.json`](../../experiments/cost-of-a-long-life.json) ·
one row per run: [`data/cost-of-a-long-life.csv`](data/cost-of-a-long-life.csv)

## Why this experiment exists

Every trait in GENESIS has to be paid for; otherwise selection could only ever push it one
way (see [decision 0009](../decisions/0009-every-trait-is-paid-for.md)). Until engine 0.3.0
two traits were free: the inherited maximum lifespan and the width of the temperature band an
organism tolerates. Version 0.3.0 gave both an upkeep. This experiment asks whether the cost
of the first one does anything, by switching it off, leaving it at its default and
quadrupling it.

## Design

| | |
|---|---|
| World | `first-life` on a 600 × 600 field: rule-based foragers, no hunters |
| Food | 200 pellets at the start, at most 450, regrowth 2 pellets per tick on an empty field |
| What differs | `organisms.metabolism.longevity_rate`: energy per tick for each 1,000 ticks of inherited lifespan: 0, 0.002 (the default) or 0.008 |
| Founders | 60 organisms with an inherited lifespan of 2,500 ticks; population cap 4,000 (never reached) |
| Runs | 8 seeds (501 to 508) per condition; 20,000 ticks each |
| Primary outcome | population mean of the inherited lifespan in the last sample with anyone alive |
| Control | no cost: both other conditions are compared with it |

At the founders' lifespan the default cost is 0.005 energy units per tick and the fourfold
cost 0.020, before the discount for metabolic efficiency; everything else a founder at rest
pays comes to 0.052 on the same footing. The lifespan gene can take values from 500 to 8,000
ticks. One mutation in ten redraws a gene evenly from its whole range, so mutation alone
pulls the population mean towards 4,250.

## Result

![Mean inherited lifespan of every run, by cost](figures/cost-of-a-long-life-runs.svg)

| Cost of a long life | Runs | Mean inherited lifespan | 95% CI | SD | Extinct |
|---|---:|---:|---:|---:|---:|
| none | 8 | 3,489 | 3,016 to 3,962 | 566 | 0 |
| default | 8 | 2,472 | 2,128 to 2,817 | 412 | 1 |
| fourfold | 8 | 1,709 | 1,480 to 1,938 | 274 | 0 |

The means differ: Welch's ANOVA F(2, 12.9) = 33.4, p < 0.001, η² = 0.763; Kruskal–Wallis
H = 18.6, p < 0.001. Against the control, after Holm's correction:

| Pair | Difference | 95% CI | Hedges' g | Adjusted p |
|---|---:|---:|---:|---:|
| default against none | −1,017 | −1,552 to −481 | −1.94 | 0.001 |
| fourfold against none | −1,780 | −2,274 to −1,285 | −3.78 | < 0.001 |

![Mean inherited lifespan over time](figures/cost-of-a-long-life-lifespan.svg)

The three conditions start together and part slowly. Without a cost the mean climbs towards
the middle of the gene's range, as mutation alone would carry it. At the default cost it
stays where the founders were: here the cost about balances the pull of mutation. At four
times the cost it falls below the founders' value and is still falling at the end.

One run died out (default cost, seed 505, at tick 19,655). Its value is the mean of its last
living sample, 2,016 ticks, and it is included above.

## The premise, checked (exploratory)

These outcomes were not declared in advance.

The hypothesis rests on organisms dying long before old age. They did: the mean age at death
was 558, 529 and 500 ticks in the three conditions, between a sixth and a third of the inherited
lifespans. The deepest lineage reached about generation 48 in every condition, so the trait
passed through tens of rounds of inheritance.

The population itself was not shown to differ (617, 497 and 399 organisms in the second half;
Welch's ANOVA F(2, 13.6) = 0.69, p = 0.52). The spread between runs is wide after 20,000
ticks, and eight runs cannot tell these means apart.

![Mean thermal tolerance over time](figures/cost-of-a-long-life-thermal-tolerance.svg)

The other trait that 0.3.0 put a price on, thermal tolerance, was not varied here, and it
rose in all three conditions: from 8 degrees among the founders to between 13.5 and 15.5,
which is at or past the middle of its range (13.5). Its default cost did not hold it down.
This world has warm and cold regions, so a wider band may pay for itself, or the cost may be
too small to matter against mutation. Which of the two is a question this experiment was not
built to answer, and the same design with `tolerance_rate` in place of `longevity_rate`
would.

## What this does not show

- That the default cost is "right". It is a value at which, in this one world, the lifespan
  gene neither climbed nor fell. In a world where organisms do reach old age the same cost
  would meet a real benefit, and the balance would sit elsewhere.
- That lifespans evolve to an optimum. The fourfold condition had not levelled off after
  20,000 ticks.
- Selection separated from drift in any single run. The claim is about the means of eight
  independent populations per condition, each of which also drifted.
- Anything about ageing. An organism that reaches its inherited lifespan dies; nothing
  declines before that.

## Reproduce

```powershell
cd backend
.\.venv\Scripts\python -m app.cli experiment ..\experiments\cost-of-a-long-life.json --workers 6
.\.venv\Scripts\python ..\scripts\research_figures.py ..\experiments\output\the-cost-of-a-long-life.json --series lifespan thermal_tolerance population --name cost-of-a-long-life
.\.venv\Scripts\python ..\scripts\verify_research.py cost-of-a-long-life
```

Engine 0.3.0, commit `ae4aa11`, Python 3.13.2, NumPy 2.5.5, Windows 11, 6 worker processes.
This is the longest of the published experiments: 24 runs of 20,000 ticks.
