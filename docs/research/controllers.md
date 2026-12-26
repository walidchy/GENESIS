# How organisms decide, and the size of a population

**Question.** How much of a population's success comes from the way its members decide what
to do?

**Hypothesis, written before the runs.** Hand-written foraging rules should carry the largest
population, random actions the smallest, and neural networks that start with random weights
should fall in between once selection has had time to act on them.

**Answer.** The prediction failed. The three populations were not shown to differ in size,
and the rule-based foragers, expected to be the most numerous, had the lowest mean. What
differed was how each population lived: the better foragers grazed the field lower, were
born more often and died younger.

Design: [`experiments/controllers.json`](../../experiments/controllers.json) ·
one row per run: [`data/controllers.csv`](data/controllers.csv)

## Design

| | |
|---|---|
| World | `first-life` on a 600 × 600 field: closed borders, no hunters |
| Food | 200 pellets at the start, at most 450, regrowth 2 pellets per tick on an empty field |
| What differs | `organisms.controller`: `random`, `rule` or `neural` |
| Founders | 60 organisms, population cap 4,000 (never reached) |
| Runs | 8 seeds (201 to 208) per condition; 3,000 ticks each |
| Primary outcome | mean population over the second half of the run |

`random` draws every action by chance. `rule` is a fixed program: turn towards the nearest
food in sight, slow down on the approach and eat; with nothing in sight, keep moving and
wander. `neural` gives each organism a small network whose weights are inherited with
mutation; the founders' weights are random, so any skill has to come from selection across
generations. None of the three learns during its life.

## Result

![Mean population of every run, by controller](figures/controllers-runs.svg)

| Controller | Runs | Mean population | 95% CI | SD | Extinct |
|---|---:|---:|---:|---:|---:|
| random | 8 | 726.8 | 644.6 to 809.1 | 98.4 | 0 |
| rule | 8 | 658.8 | 596.6 to 720.9 | 74.4 | 0 |
| neural | 8 | 722.6 | 645.5 to 799.6 | 92.1 | 0 |

The data do not show a difference: Welch's ANOVA F(2, 13.8) = 1.65, p = 0.228, η² = 0.123;
Kruskal–Wallis H = 3.02, p = 0.221. No pair differs after Holm's correction:

| Pair | Difference | 95% CI | Hedges' g | Adjusted p |
|---|---:|---:|---:|---:|
| random against rule | +68 | −26 to 162 | 0.74 | 0.43 |
| random against neural | +4 | −98 to 107 | 0.04 | 0.93 |
| rule against neural | −64 | −154 to 26 | −0.72 | 0.43 |

This is not evidence that the three are equal. The intervals leave room for differences of
up to about 160 organisms either way; eight runs per condition cannot see anything smaller.
What the data rule out is the hypothesis as written: rule-based foragers did not carry the
largest population.

![Population over time](figures/controllers-population.svg)

## Why skill did not buy numbers (exploratory)

These outcomes were not declared in advance. They are leads, not findings.

The three ways of deciding gave populations that lived differently:

| | random | rule | neural | Welch's ANOVA |
|---|---:|---:|---:|---|
| Food left standing | 97.4 | 37.5 | 66.7 | F(2, 13.8) = 10.7, p = 0.002 |
| Births per run | 1,845 | 2,144 | 1,867 | F(2, 13.4) = 11.5, p = 0.001 |
| Mean age at death (ticks) | 866 | 709 | 787 | F(2, 13.8) = 17.0, p < 0.001 |
| Deaths by starvation | 954 | 1,236 | 966 | F(2, 13.1) = 4.21, p = 0.039 |

![Food standing over time](figures/controllers-food.svg)

A population at its ceiling is about as large as the energy entering the world divided by
what one organism spends. With the regrowth rule `regen_rate · (1 − F / K)` and `K = 450`:

| | Food standing | Energy entering per tick | Per organism per tick |
|---|---:|---:|---:|
| random | 97.4 (22% of `K`) | 47.0 | 0.065 |
| rule | 37.5 (8% of `K`) | 55.0 | 0.084 |
| neural | 66.7 (15% of `K`) | 51.1 | 0.071 |

The rule-based foragers did find more food: they kept the field grazed lower, which let 17%
more energy enter their world than the random movers' world. They also spent 29% more of it
each. One programmed difference points that way: a rule-based forager searches at 0.85 of
its top speed, a random mover averages half, and moving costs energy. More energy in, more
energy out per head: the head count came out no higher. Being better at finding food changed
the turnover of the population, not its size.

The populations also ended with different inherited traits. Under the rule controller the
mean sight was shorter (46.9 against 59.8 and 59.3 units; F(2, 12.6) = 44.0, p < 0.001), the
top speed higher (2.45 against 2.06 and 2.12; F(2, 10.1) = 12.6, p = 0.002) and the body
smaller (0.89 against 0.95 and 0.94; F(2, 10.2) = 10.5, p = 0.003). Which controller a
population has changes which traits pay, which is a question for an experiment of its own.

![Mean sight over time](figures/controllers-sensor-range.svg)

## What this does not show

- That behaviour does not matter. Where food is thin enough that a population can fail, the
  way of deciding separates worlds that last from worlds that die out: see
  [learning and instinct](learning.md), where random movers died out in ten runs of ten.
  This experiment was run in a world rich enough for all three to persist.
- That the neural networks became good foragers. They left more food standing than the
  rules and less than chance, after about ten generations. The experiment did not measure
  what the networks compute.
- Anything about a single organism. In a food-limited world, an organism that forages better
  than its neighbours can still leave more descendants even though a whole population of
  such foragers is no larger: [the memory experiments](memory.md) measure exactly that
  difference.
- The energy table is derived from two measured quantities and the regrowth rule, with the
  same caveats as in [food supply](food-supply.md).

## Reproduce

```powershell
cd backend
.\.venv\Scripts\python -m app.cli experiment ..\experiments\controllers.json --workers 6
.\.venv\Scripts\python ..\scripts\research_figures.py ..\experiments\output\controllers.json --series population food max_speed sensor_range
.\.venv\Scripts\python ..\scripts\verify_research.py controllers
```

Engine 0.3.0, commit `ae4aa11`, Python 3.13.2, NumPy 2.5.5, Windows 11, 6 worker processes.
