# Hunters, grazers and the time it takes to digest a kill

**Question.** Does the time a hunter needs to digest a kill decide whether hunters and
grazers coexist?

**Hypothesis, written before the runs.** A short handling time lets hunters overexploit the
grazers and then starve; a long one keeps hunters rare. Coexistence with a sizeable hunter
population should be most likely in between.

**Answer.** Partly. A long handling time kept hunters rare, and the middle value was the only
one at which both kinds were numerous in every run. A short one did let hunters overexploit:
the grazer count fell to zero in six runs of eight. The hunters did not then starve, which
the hypothesis had predicted: an organism at or above the hunting threshold still digests
part of a plant pellet, and the hunters lived on.

Design: [`experiments/predator-prey.json`](../../experiments/predator-prey.json) ·
one row per run: [`data/predator-prey.csv`](data/predator-prey.csv)

## Design

| | |
|---|---|
| World | `predator-prey` preset: 800 × 800 field, rule-based controllers |
| Food | 400 pellets at the start, at most 800, regrowth 4 pellets per tick on an empty field |
| Founders | 130 grazers and 12 hunters; population cap 4,000 (never reached) |
| What differs | `predation.handling_time`: 40, 100 or 200 ticks during which a hunter that made a kill can neither strike nor eat |
| Runs | 8 seeds (301 to 308) per condition; 4,000 ticks each |
| Primary outcome | mean number of hunters over the second half of the run |

A *hunter* is any organism whose inherited carnivory is 0.5 or more; the others are
*grazers*. Carnivory is a gene like the others: it passes to offspring with mutation, so a
lineage can cross the threshold in either direction. The gene sets the diet. An organism
keeps `1 − 0.9 · carnivory` of a plant pellet's energy and `0.5 · carnivory` of a carcass, so
a founding hunter (carnivory 0.9) keeps 19% of a pellet and a hunter at the threshold 55%. A
strike on a grazer of the same size kills half of the time and costs energy either way.
Hunters do not strike each other.

The preset's hunting values (lean meat, a handling time of 100, twelve founding hunters) were
picked from a scan of three settings with one seed each. That was tuning, not an experiment,
and its numbers were not kept. This experiment is the test of that choice on eight fresh
seeds, with the handling time moved to either side.

## Result

![Mean hunters of every run, by handling time](figures/predator-prey-runs.svg)

| Handling time | Runs | Mean hunters | 95% CI | SD | Extinct |
|---|---:|---:|---:|---:|---:|
| 40 | 8 | 202.4 | 116.7 to 288.0 | 102.4 | 0 |
| 100 | 8 | 118.8 | 71.6 to 166.0 | 56.5 | 0 |
| 200 | 8 | 19.6 | 10.9 to 28.3 | 10.4 | 0 |

The means differ: Welch's ANOVA F(2, 9.7) = 22.6, p < 0.001, η² = 0.581; Kruskal–Wallis
H = 16.5, p < 0.001. After Holm's correction:

| Pair | Difference | 95% CI | Hedges' g | Adjusted p |
|---|---:|---:|---:|---:|
| 40 against 100 | +84 | −8 to 175 | 0.96 | 0.069 |
| 40 against 200 | +183 | 97 to 269 | 2.37 | 0.004 |
| 100 against 200 | +99 | 52 to 147 | 2.31 | 0.004 |

Hunters were rare at a handling time of 200 and common at 40 and 100; the difference between
40 and 100 is not established.

![Hunters over time](figures/predator-prey-hunters.svg)

## Who was left (exploratory, with one programmed analysis)

The count of hunters says nothing about the grazers. Each run was also classified by who was
alive, and a Lotka–Volterra model was fitted to it as a yardstick. That analysis is part of
the application and runs on every experiment with hunters; the outcomes in the table are
exploratory.

| Handling time | Both kinds alive at the end | Grazer count reached zero | Hunters died out |
|---|---:|---:|---:|
| 40 | 3 of 8 | 6 of 8 | 0 of 8 |
| 100 | 8 of 8 | 0 of 8 | 0 of 8 |
| 200 | 8 of 8 | 0 of 8 | 0 of 8 |

At a handling time of 40 the grazer count reached zero between ticks 1,820 and 3,600 in six
runs. Five of them ended with hunters only, 203 to 724 of them. The sixth ended with 89
hunters and a single organism below the threshold: a descendant of hunters whose carnivory
had mutated back under 0.5, which is why that run counts as having both kinds at the end.

| | 40 | 100 | 200 | Welch's ANOVA |
|---|---:|---:|---:|---|
| Mean grazers, second half | 76 | 385 | 1,008 | F(2, 13.0) = 88.4, p < 0.001 |
| Deaths by predation per run | 882 | 1,457 | 323 | F(2, 10.7) = 32.8, p < 0.001 |
| Food left standing | 261 | 215 | 101 | F(2, 13.4) = 8.86, p = 0.004 |
| Mean carnivory at the end | 0.64 | 0.29 | 0.06 | F(2, 9.6) = 41.1, p < 0.001 |

![Mean carnivory over time](figures/predator-prey-carnivory.svg)

Read together: where a kill is digested quickly, hunting pays, carnivory spreads through the
population and the grazers are eaten out; the field then stands a third full, against an
eighth where grazers fill the world. Where a kill takes 200 ticks to digest, hunting pays little, the
mean carnivory falls towards zero and the world fills with grazers. Most kills happened at
the middle value, where both kinds stayed numerous.

The classical model does not describe these runs. The fitted Lotka–Volterra rates had the
signs the model requires in 9 of 24 runs, its two lines explained at most 14% of the variance
of a per-capita growth rate (median per condition), and no run showed a cycle in both series.

## What this does not show

- A threshold for coexistence. Three values of one parameter give three points; where between
  40 and 100 the grazers begin to survive was not measured.
- Predator–prey cycles. None was detected in 4,000 ticks. The model's predators starve
  without prey; these hunters do not, which removes the crash that drives the classical
  cycle. That is a property of the rules chosen here, stated in
  [population dynamics](../algorithms/population-dynamics.md).
- That hunters "switch diet". Nothing in a hunter changes when the grazers are gone: the same
  inherited carnivory gives it the same share of every pellet as before.
- Growth rates were estimated between samples many ticks apart, which blurs fast changes and
  lowers the share of variance any model can explain.

## Reproduce

```powershell
cd backend
.\.venv\Scripts\python -m app.cli experiment ..\experiments\predator-prey.json --workers 6
.\.venv\Scripts\python ..\scripts\research_figures.py ..\experiments\output\predator-and-prey.json --series hunters population food carnivory --name predator-prey
.\.venv\Scripts\python ..\scripts\verify_research.py predator-prey
```

Engine 0.3.0, commit `ae4aa11`, Python 3.13.2, NumPy 2.5.5, Windows 11, 6 worker processes.
