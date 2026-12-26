# What a memory of places is worth

Five experiments ask what an organism gains from remembering where it ate and where it was
hurt, and what a population gains when all its members do.

**Answer.** A line of organisms that remembers takes over from a line that does not, when
both live off the same food: from half of the founders it grew to about nine tenths of the
population where food grows in patches, and to about three quarters where it grows evenly.
A world in which every organism remembers was not shown to hold more organisms than a world
in which none does. And the advantage has a price: at four times the default upkeep the
remembering line no longer gained, and at sixteen times it was all but eliminated.

Memory, in these worlds, changes who gets the food. It was not shown to change how many
organisms the food feeds.

| Experiment | Design | Table |
|---|---|---|
| 1. Competition, patchy food | [`memory-in-competition.json`](../../experiments/memory-in-competition.json) | [`data/memory-in-competition.csv`](data/memory-in-competition.csv) |
| 2. Competition, even food | [`memory-even-food.json`](../../experiments/memory-even-food.json) | [`data/memory-even-food.csv`](data/memory-even-food.csv) |
| 3. The same on 24 new worlds | [`memory-even-food-more-seeds.json`](../../experiments/memory-even-food-more-seeds.json) | [`data/memory-even-food-more-seeds.csv`](data/memory-even-food-more-seeds.csv) |
| 4. A whole population that remembers | [`memory-whole-population.json`](../../experiments/memory-whole-population.json) | [`data/memory-whole-population.csv`](data/memory-whole-population.csv) |
| 5. The price of remembering | [`memory-upkeep.json`](../../experiments/memory-upkeep.json) | [`data/memory-upkeep.csv`](data/memory-upkeep.csv) |

## What is remembered

An organism with memory has four slots. Each holds a place and what happened there: it ate,
or it lost health. A new experience near a remembered place of the same kind refreshes that
memory; otherwise it takes a free slot, or replaces the weakest memory. Every memory fades
by 0.2% of its strength per tick. A food memory fades by a further 3% on each tick its owner
stands at the place and sees no food. A memory that falls below 5% of full strength is
erased. Keeping the slots costs 0.001 energy units per slot per tick, used or not.

Memory reaches behaviour through six extra senses: the bearing and strength of the strongest
remembered food place, and the bearing and nearness of the nearest remembered danger. The
organisms in these experiments are rule-based foragers with two added rules, both for when no
food is in sight: head for the strongest remembered food place, and turn away from a
remembered danger that lies close ahead.

Nothing remembered is inherited. A newborn starts with empty slots. The rules are in
[`backend/app/organisms/memory.py`](../../backend/app/organisms/memory.py).

## How the worth of memory is measured

Comparing a world with memory to a world without says what memory does for a population.
What it does for an organism needs both kinds in one world, eating the same food.

Half of the founders are *marked* (56 of 110, chosen by their ids with no random draw). The
mark is inherited; it does nothing by itself. In the experimental conditions the marked line,
and only it, has memory. In the control the marked line has no memory either: a mark with no
effect. If the two lines do equally well, the marked line keeps its starting share of 0.509
on average, and wanders up or down in any one world by chance. The control shows how far
chance alone moves it.

The outcome is the share of the marked line in the last sample with anyone alive.

The same world is used throughout: `first-life` on a 700 × 700 field with 4 rocks, 80 pellets
of food at the start and at most, regrowth 1.2 pellets per tick on an empty field, 110
founders. `resources.patchiness` is 3 where food is patchy (new pellets fall on fertile
ground far more often than on poor ground) and 0 where it is even (every spot is as likely as
any other).

## Before the experiments: trials

The questions below were found by trying the rules on six other seeds (11 to 16). Those
trials are not evidence, and they are reported so that the path to the designs is visible.

- With every organism remembering, the mean population late in the run was much the same
  as with none: 235.8 against 235.0 with even food, 301.6 against 311.1 at the default
  patchiness, 305.7 against 318.7 with patchy food (four seeds, 4,000 ticks). A larger radius,
  a slower rate of giving up, a single slot and a memory without upkeep were also tried, and
  none stood out.
- With the two lines in one world and patchy food, the remembering line ended at 0.97 or more
  in six runs of six, with upkeep and without. With even food it ended at 0.93 or more in six
  of six without upkeep, and at 0.89 or more in five of six with it; the sixth ended at 0.
  The line that was only marked ended anywhere between 0 and 1 (six seeds, 8,000 ticks).

The memory settings used in the experiments are the defaults, which were set before the
trials and not adjusted to them. The three designs of experiments 1, 2 and 4 were then
written and committed before any of their runs existed, on seeds the trials had not used.

## Experiment 1: competition where food is patchy

**Question.** Where food grows in patches, does a line of organisms that remembers where it
ate take over from a line that does not, when both live off the same food?

**Hypothesis, written before the runs.** Yes. A forager that goes back to where it last ate
keeps to ground where food has been found, so the remembering line should grow from half of
the founders towards the whole population, and should do so even when it pays the upkeep of
its memory. A line that is only marked, and remembers nothing, should stay near one half on
average and move up or down by chance alone.

Twelve seeds (601 to 612) per condition, 6,000 ticks each.

![Share of the marked line of every run, patchy food](figures/memory-in-competition-runs.svg)

| Marked line | Runs | Mean share at the end | 95% CI | SD | Median |
|---|---:|---:|---:|---:|---:|
| marked only (control) | 12 | 0.511 | 0.329 to 0.693 | 0.286 | 0.582 |
| memory, no upkeep | 12 | 0.872 | 0.752 to 0.993 | 0.190 | 0.942 |
| memory | 12 | 0.931 | 0.861 to 1 | 0.110 | 0.993 |

The means differ: Welch's ANOVA F(2, 19.3) = 10.9, p < 0.001, η² = 0.465; Kruskal–Wallis
H = 14.2, p < 0.001. Against the control, after Holm's correction:

| Pair | Difference | 95% CI | Hedges' g | Adjusted p |
|---|---:|---:|---:|---:|
| memory, no upkeep, against marked only | +0.362 | 0.154 to 0.569 | 1.44 | 0.002 |
| memory against marked only | +0.420 | 0.231 to 0.610 | 1.87 | < 0.001 |

The hypothesis held on each count. The control stayed at one half on average while its runs
spread out between 0.02 and 1; the remembering line rose, with or without upkeep.

![Share of the marked line over time, patchy food](figures/memory-in-competition-marked-share.svg)

## Experiments 2 and 3: competition where food grows evenly

**Question.** Does the remembering line still gain on the other when food grows evenly
everywhere, so that a remembered meal says nothing about the ground?

**Hypothesis, written before the runs.** Yes, though by less. A place where a pellet was
found is a place where few others were feeding, whatever the ground is like, so going back to
it should still pay. If memory paid only by keeping foragers on fertile ground, the
remembering line would gain nothing here, and would lose share once it pays the upkeep.

### Experiment 2: twelve seeds, and no answer

Seeds 621 to 632, 6,000 ticks.

![Share of the marked line of every run, even food, 12 seeds](figures/memory-even-food-runs.svg)

| Marked line | Runs | Mean share at the end | 95% CI | SD | Died out |
|---|---:|---:|---:|---:|---:|
| marked only (control) | 12 | 0.530 | 0.268 to 0.792 | 0.413 | 2 |
| memory, no upkeep | 12 | 0.821 | 0.604 to 1 | 0.342 | 1 |
| memory | 12 | 0.845 | 0.661 to 1 | 0.289 | 1 |

The declared test did not reach the 0.05 level (Welch's ANOVA F(2, 21.6) = 2.48, p = 0.107)
while the rank-based check did (Kruskal–Wallis H = 6.23, p = 0.044). Against the control the
differences were +0.291 (−0.030 to 0.613) and +0.315 (0.011 to 0.618), both with an adjusted
p of 0.086. The application's own reading was that the conclusion is fragile and that more
seeds should be run. That is what was done, in place of choosing between the two tests.

This thin, even world sometimes loses its whole population. In such a run the share is that
of the last few organisms, which says little.

### Experiment 3: the same question on 24 new worlds

The design changes nothing but the seeds (701 to 724) and their number. It was committed
before its runs, and states in advance that the comparison is read with every run, which is
the declared analysis, and again without the runs that died out.

![Share of the marked line of every run, even food, 24 seeds](figures/memory-even-food-more-seeds-runs.svg)

| Marked line | Runs | Mean share at the end | 95% CI | SD | Died out |
|---|---:|---:|---:|---:|---:|
| marked only (control) | 24 | 0.353 | 0.184 to 0.521 | 0.399 | 3 |
| memory, no upkeep | 24 | 0.772 | 0.640 to 0.904 | 0.312 | 4 |
| memory | 24 | 0.765 | 0.642 to 0.888 | 0.292 | 5 |

The means differ: Welch's ANOVA F(2, 45.3) = 9.98, p < 0.001, η² = 0.260; Kruskal–Wallis
H = 15.4, p < 0.001.

| Pair | Difference | 95% CI | Hedges' g | Adjusted p |
|---|---:|---:|---:|---:|
| memory, no upkeep, against marked only | +0.420 | 0.211 to 0.628 | 1.15 | < 0.001 |
| memory against marked only | +0.412 | 0.209 to 0.616 | 1.16 | < 0.001 |

Without the twelve runs that died out the result is the same: Welch's ANOVA
F(2, 35.6) = 8.72, p < 0.001, with differences of +0.374 (0.155 to 0.593) and +0.405
(0.207 to 0.604).

The first half of the hypothesis held: the remembering line gains where a remembered meal
says nothing about the ground. The second half, "by less", is not supported: the gains here
(+0.42 and +0.41) are as large as where food is patchy (+0.36 and +0.42). The share of runs
that died out did not differ between the conditions (χ²(2) = 0.60, p = 0.74).

## Experiment 4: a whole population that remembers

**Question.** Does a world carry more organisms when all of them remember where they ate than
when none does?

**Hypothesis, written before the runs.** No, or hardly. When every organism remembers, none
gains on the others, and the food that grows is the same. Remembering foragers may graze the
food a little lower, which lets slightly more grow, but each of them pays the upkeep of its
memory: the population should be about the same without the upkeep and slightly smaller with
it.

Patchy food, every founder marked, ten seeds (641 to 650), 5,000 ticks. The outcome is the
mean population over the second half of the run.

![Mean population of every run, with and without memory](figures/memory-whole-population-runs.svg)

| Population | Runs | Mean population | 95% CI | SD | Extinct |
|---|---:|---:|---:|---:|---:|
| no memory (control) | 10 | 308.5 | 283.6 to 333.4 | 34.9 | 0 |
| memory, no upkeep | 10 | 323.1 | 285.5 to 360.7 | 52.5 | 0 |
| memory | 10 | 311.6 | 284.7 to 338.5 | 37.6 | 0 |

The data do not show a difference: Welch's ANOVA F(2, 17.6) = 0.26, p = 0.772, η² = 0.024;
Kruskal–Wallis H = 0.33, p = 0.849. Against the control the differences were +15 organisms
(−28 to 57) without upkeep and +3 (−31 to 37) with it.

This agrees with the hypothesis and does not prove it. Ten runs exclude a gain or a loss
larger than about a fifth of the population; a smaller effect in either direction would not
have been seen. The food left standing was not shown to differ either (17.9, 16.6 and 16.7
pellets; F(2, 18.0) = 0.21, p = 0.82).

## Experiment 5: the price of remembering

In experiments 1 and 3 the line that pays the default upkeep did as well as the line that
pays nothing. A cost that leaves no mark is close to no cost, and a trait without one has no
place in this project (see [decision 0009](../decisions/0009-every-trait-is-paid-for.md)).
This experiment looks for the price at which memory stops paying.

**Question.** How much must a memory cost to keep before the line that has one stops gaining
on the line that has none?

**Hypothesis, written before the runs** and after experiments 1 to 4. The gain should shrink
as the upkeep rises and turn into a loss between four and sixteen times the default. At
sixteen times, four places cost 0.064 energy units per tick to keep, more than a founder at
rest spends on everything else (0.043), and no foraging gain measured so far is that large:
there the remembering line should fall below one half. At four times (0.016 per tick) it
should still gain, by less than at the default.

Patchy food, twelve seeds (801 to 812), 6,000 ticks.

![Share of the marked line over time, by upkeep](figures/memory-upkeep-marked-share.svg)

| Marked line | Upkeep of four slots per tick | Mean share at the end | 95% CI | SD |
|---|---:|---:|---:|---:|
| marked only (control) | none | 0.497 | 0.220 to 0.773 | 0.436 |
| memory, default upkeep | 0.004 | 0.794 | 0.622 to 0.965 | 0.270 |
| memory, four times | 0.016 | 0.461 | 0.231 to 0.690 | 0.362 |
| memory, sixteen times | 0.064 | 0.031 | 0 to 0.070 | 0.061 |

The means differ: Welch's ANOVA F(3, 19.4) = 36.0, p < 0.001, η² = 0.448; Kruskal–Wallis
H = 23.7, p < 0.001. Against the control, after Holm's correction:

| Pair | Difference | 95% CI | Hedges' g | p | Adjusted p |
|---|---:|---:|---:|---:|---:|
| default upkeep against marked only | +0.297 | −0.013 to 0.608 | 0.79 | 0.060 | 0.119 |
| four times against marked only | −0.036 | −0.376 to 0.304 | −0.09 | 0.83 | 0.83 |
| sixteen times against marked only | −0.465 | −0.743 to −0.187 | −1.44 | 0.004 | 0.011 |

![Share of the marked line of every run, by upkeep](figures/memory-upkeep-runs.svg)

Read against the hypothesis:

- **Sixteen times: a loss, as predicted.** The remembering line ended below one half in
  twelve runs of twelve and at 1% or less in eight.
- **Four times: no gain, which was not predicted.** The line was expected to gain still, by
  less. It ended where the control did (0.46 against 0.50), with an interval wide enough to
  hold a moderate gain or a moderate loss.
- **The default: a gain that this experiment alone does not establish.** The line rose to 0.79
  on average, but the control's runs happened to scatter widely in these twelve worlds, and
  the difference of +0.30 has an interval that just reaches zero.

The default condition and the control are the same two worlds as the `memory` and
`marked only` conditions of experiment 1, on other seeds. Taking the 24 runs of each together
was not declared in advance: 0.862 (0.772 to 0.952) against 0.504 (0.351 to 0.656), a
difference of 0.359 (0.185 to 0.532), Welch's t-test p < 0.001, Hedges' g = 1.19;
Mann–Whitney U p < 0.001. The two experiments agree in direction, and together they leave
little doubt about the default price.

In this world, then, four remembered places are worth roughly what four times the default
upkeep costs: about 0.016 energy units per tick, a little over a third of what a founder at
rest spends. That figure comes from one condition with a wide interval and should be read as
an order of magnitude.

## Is the mark really neutral?

The comparisons rest on the control: a line that is only marked must do neither better nor
worse than the other. Across the four competition experiments the control ran 60 times. Its
mean share at the end was 0.449 (0.348 to 0.549), and 0.489 (0.386 to 0.592) in the 55 runs
that did not die out. Both intervals contain the starting share of 0.509. The mark shows no
effect of its own.

## What this does not show

- **That organisms work out how to use a memory.** What to do with a remembered place is
  written in the rule-based controller. The experiments measure whether that programmed use
  pays. A neural controller receives the same six senses and could evolve a use of its own;
  that has not been tried.
- **Which rule does the work.** Remembered food and remembered danger were always on
  together. Their separate effects were not measured.
- **Evolution of memory.** The number of slots is a setting of the world, not a gene, so
  memory does not spread by mutation here: a line either has it from the start or never does.
  What these experiments show is selection between two lines that differ in one programmed
  ability.
- **More than one world.** One field size, one food supply, about 300 organisms. In
  populations this small, chance moves a neutral line a long way in 6,000 ticks (the control
  ended anywhere from 0 to 1), which is why twelve runs were too few in experiment 2.
- **Exact intervals.** A share lies between 0 and 1 and many runs end at 1, so intervals built
  on the mean are approximate. The rank-based checks agree with the declared tests in every
  experiment except the second, which is the one that was run again.
- **A run that died out** contributes the share among its last few organisms. Experiment 3
  shows the result without such runs; experiments 1 and 5 had none.

## Reproduce

```powershell
cd backend
.\.venv\Scripts\python -m app.cli experiment ..\experiments\memory-in-competition.json --workers 8
.\.venv\Scripts\python -m app.cli experiment ..\experiments\memory-even-food.json --workers 8
.\.venv\Scripts\python -m app.cli experiment ..\experiments\memory-even-food-more-seeds.json --workers 8
.\.venv\Scripts\python -m app.cli experiment ..\experiments\memory-whole-population.json --workers 8
.\.venv\Scripts\python -m app.cli experiment ..\experiments\memory-upkeep.json --workers 8
.\.venv\Scripts\python ..\scripts\verify_research.py memory-in-competition memory-even-food memory-even-food-more-seeds memory-whole-population memory-upkeep
```

Engine 0.3.0, Python 3.13.2, NumPy 2.5.5, Windows 11, 8 worker processes. Experiments 1, 2
and 4 were run at commit `4ca693b`, experiment 3 at `b98b44e` and experiment 5 at `05645bb`;
each design was committed before its runs.
