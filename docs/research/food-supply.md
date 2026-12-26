# Food supply and the size of a population

**Question.** Does a richer food supply carry a larger population in the long run?

**Hypothesis, written before the runs.** Yes. Regrowth sets the energy entering the world, so
the population that can be sustained should rise with it, though not in proportion: a crowded
world wastes more energy on searching.

**Answer.** Yes, and almost in proportion. Doubling the regrowth of food multiplied the
population by about 1.85 each time, and no run died out.

Design: [`experiments/food-supply.json`](../../experiments/food-supply.json) ·
one row per run: [`data/food-supply.csv`](data/food-supply.csv)

## Design

| | |
|---|---|
| World | `first-life` on a 600 × 600 field: closed borders, rule-based foragers, no hunters |
| Food | 200 pellets at the start, at most 450, 30 energy units each |
| What differs | `resources.regen_rate`: 1, 2 or 4 pellets per tick when the field is empty |
| Founders | 60 organisms, population cap 4,000 (never reached) |
| Runs | 8 seeds (101 to 108) per condition, the same seeds in every condition; 3,000 ticks each |
| Primary outcome | mean population over the second half of the run (ticks 1,500 to 3,000) |

Each (condition, seed) cell is one independent headless run. The 24 runs are the 24
observations; nothing below treats a tick or an organism as an observation.

## Result

![Mean population of every run, by condition](figures/food-supply-runs.svg)

| Regrowth | Runs | Mean population | 95% CI | SD | Extinct |
|---|---:|---:|---:|---:|---:|
| 1 | 8 | 327.3 | 289.2 to 365.4 | 45.6 | 0 |
| 2 | 8 | 599.6 | 522.3 to 676.9 | 92.5 | 0 |
| 4 | 8 | 1122 | 981 to 1262 | 168.1 | 0 |

The means differ: Welch's ANOVA F(2, 11.6) = 95.9, p < 0.001; the rank-based check agrees
(Kruskal–Wallis H = 20.5, p < 0.001). The share of the variance between conditions is
η² = 0.906. Every pair differs after Holm's correction:

| Pair | Difference | 95% CI | Hedges' g | Adjusted p |
|---|---:|---:|---:|---:|
| 2 against 1 | +272 | 191 to 353 | 3.5 | < 0.001 |
| 4 against 2 | +522 | 373 to 672 | 3.6 | < 0.001 |
| 4 against 1 | +795 | 653 to 937 | 6.1 | < 0.001 |

The population ratios are 599.6 / 327.3 = 1.83 and 1122 / 599.6 = 1.87: a little less than the
factor of two in the supply, as the hypothesis said.

![Population over time](figures/food-supply-population.svg)

## Where the rest of the energy goes (exploratory)

These outcomes were not declared in advance. They are leads, not findings.

The food field regrows by `regen_rate · (1 − F / K)` pellets per tick, where `F` is the food
standing and `K = 450`. From the food that was left standing in the second half, the energy
entering each world can be worked out, and from it what one organism used:

| Regrowth | Food standing | Energy entering per tick | Per organism per tick |
|---|---:|---:|---:|
| 1 | 25.7 | 28.3 | 0.086 |
| 2 | 39.5 | 54.7 | 0.091 |
| 4 | 58.2 | 104.5 | 0.093 |

![Food standing over time](figures/food-supply-food.svg)

Two things eat into the factor of two. A richer world leaves more food standing (6% of `K` in
the poorest world, 13% in the richest), so its field regrows a little further from its
maximum rate. And each organism used about 8% more energy in the richest world than in the
poorest. A founder at rest pays 0.043 units per tick, so organisms here spent about twice
their resting cost.

Births rose with the supply (1,165, 2,024 and 3,535 per run) and so did deaths by starvation
(668, 1,099 and 1,819). The mean age at death did not clearly differ (706, 688 and 668 ticks;
Welch's ANOVA F(2, 13.7) = 1.16, p = 0.34): a richer world carried more organisms, not
longer-lived ones.

The mean inherited sight at the end was shorter where food was richer (53.5, 46.7 and 44.2
units; F(2, 12.2) = 21.8, p < 0.001). Sight is paid for every tick, and a pellet is nearer
where pellets are dense, so this is the direction a cost would push, but one experiment that
did not set out to ask it cannot say more.

## What this does not show

- The result holds for this world and these values. The rule that a population follows its
  energy supply is close to arithmetic here, because nothing else limits it: no hunters, no
  cold, a cap that was never reached.
- Three thousand ticks are few generations: the deepest lineage of a run reached the tenth or
  eleventh generation (9.8, 10.6 and 11.1 on average). That is long enough for a population
  to settle against its food supply and far too short to say much about what evolves.
- The energy table is derived from two measured quantities and the regrowth rule, and it is
  slightly high: a new pellet that would land on a rock is dropped, in the same share in
  every condition. Energy lost when a full organism eats, and energy spent on reproduction,
  are not separated.

## Reproduce

```powershell
cd backend
.\.venv\Scripts\python -m app.cli experiment ..\experiments\food-supply.json --workers 6
.\.venv\Scripts\python ..\scripts\research_figures.py ..\experiments\output\food-supply.json --series population food
.\.venv\Scripts\python ..\scripts\verify_research.py food-supply
```

Engine 0.3.0, commit `ae4aa11`, Python 3.13.2, NumPy 2.5.5, Windows 11, 6 worker processes.
The last command makes three of the 24 runs again and compares the state each ends in with
the hash in the data file.
