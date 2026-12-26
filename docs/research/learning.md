# Learning during life and behaviour that is inherited

Two experiments ask the same thing in two worlds: is a population better off when its members
learn during their lives than when they only inherit how to behave?

**Answer.** Learning on top of an inherited behaviour was not shown to make a population
larger in either world. Learning with nothing inherited did clearly worse than inheriting.
Where food was thin enough for populations to fail, the picture was about failing or
lasting, not about size: populations that both inherit and learn died out in one run of ten,
those that only inherit in six of ten, those that only learn in eight of ten.

Designs: [`experiments/learning-scarce-food.json`](../../experiments/learning-scarce-food.json),
[`experiments/learning-sufficient-food.json`](../../experiments/learning-sufficient-food.json) ·
one row per run: [`data/learning-scarce-food.csv`](data/learning-scarce-food.csv),
[`data/learning-sufficient-food.csv`](data/learning-sufficient-food.csv)

## The six ways of deciding

| Controller | At birth | During life | Offspring receive |
|---|---|---|---|
| `instinct` | the parent's table of action values, mutated | never changes | that table, mutated |
| `hybrid` | the parent's inborn table, mutated | adjusted by Q-learning | the **inborn** table, mutated |
| `qlearning` | an empty table | filled by Q-learning | nothing |
| `neural` | the parent's network weights, mutated | never changes | those weights, mutated |
| `rule` | a hand-written program | never changes | the same program |
| `random` | nothing | every action drawn by chance | nothing |

`instinct` is evolution of behaviour without learning, `qlearning` is learning without
evolution of behaviour, and `hybrid` has both. Nothing learned is ever inherited. An organism
that learns pays 0.004 energy units per tick for it. The rules are in
[learning within a lifetime](../algorithms/learning.md). `instinct` is the control in both
experiments: every other controller is compared with it.

Both hypotheses below were written after a pilot of two seeds on other seeds than the ones
used here, and before any run of the experiment itself.

## Experiment 1: scarce food

**Question.** Where food is so thin that finding it decides who lives, does learning during
life help a population, compared with inheriting behaviour alone?

**Hypothesis.** Organisms that inherit their action values and also learn (hybrid) sustain a
larger population than organisms that only inherit them (instinct). Organisms that must learn
everything again in each life (qlearning) sustain a smaller one. Random movers die out.

| | |
|---|---|
| World | `first-life` on a 700 × 700 field with 4 rocks, no hunters |
| Food | 40 pellets at the start and at most, regrowth 1.2 pellets per tick on an empty field |
| Founders | 110 organisms, population cap 4,000 (never reached) |
| Runs | 10 seeds (1001 to 1010) per controller; 8,000 ticks each |
| Primary outcome | mean population over the second half of the run |

### Result

![Mean population of every run, scarce food](figures/learning-scarce-food-runs.svg)

| Controller | Mean population | 95% CI | SD | Median | Runs that died out |
|---|---:|---:|---:|---:|---:|
| instinct | 91.2 | −4.2 to 186.7 | 133.4 | 1.9 | 6 of 10 |
| hybrid | 139.2 | 43.9 to 234.6 | 133.3 | 90.2 | 1 of 10 |
| qlearning | 3.6 | 0.6 to 6.7 | 4.3 | 1.7 | 8 of 10 |
| neural | 19.5 | −24.4 to 63.4 | 61.3 | 0 | 9 of 10 |
| rule | 170.9 | 95.7 to 246.1 | 105.1 | 176.5 | 2 of 10 |
| random | 0 | 0 to 0 | 0 | 0 | 10 of 10 |

A run in this world either holds a population of a few hundred or loses it, so the values of
one condition sit in two heaps and its mean lies between them, where no run is. The symmetric
interval of such a mean can reach below zero, which a head count cannot.

The conditions differ as a group (Kruskal–Wallis H = 32.4, p < 0.001). Every run of `random`
gave zero, so that condition has no variance and Welch's ANOVA is undefined; the application
shows the classical ANOVA instead (F(5, 54) = 6.50, p < 0.001) and warns that its assumption
of equal spreads is violated here (Brown–Forsythe p = 0.004). The rank-based test is the one
to read.

Against the control, after Holm's correction for five comparisons:

| Pair | Difference | 95% CI | Hedges' g | p | Adjusted p |
|---|---:|---:|---:|---:|---:|
| hybrid against instinct | +48 | −77 to 173 | 0.35 | 0.43 | 0.44 |
| qlearning against instinct | −88 | −183 to 8 | −0.89 | 0.068 | 0.29 |
| neural against instinct | −72 | −172 to 29 | −0.66 | 0.15 | 0.44 |
| rule against instinct | +80 | −34 to 193 | 0.64 | 0.16 | 0.44 |
| random against instinct | −91 | −187 to 4 | −0.93 | 0.059 | 0.29 |

No pair is established. The first two parts of the hypothesis point the right way and are not
supported at the declared level; the third held in every run.

### Lasting or failing

How many runs died out, and when, is the comparison this world calls for. It is computed for
every experiment in which a run died out.

![Share of runs with anyone alive, scarce food](figures/learning-scarce-food-survival.svg)

| Controller | Died out | Median tick of extinction | Mean ticks alive, up to 8,000 |
|---|---:|---:|---:|
| instinct | 6 of 10 | 3,670 | 5,150 |
| hybrid | 1 of 10 | more than half survived | 7,967 |
| qlearning | 8 of 10 | 5,842 | 5,893 |
| neural | 9 of 10 | 3,349 | 3,813 |
| rule | 2 of 10 | more than half survived | 7,533 |
| random | 10 of 10 | 2,693 | 2,729 |

The share of runs that died out differs between the six conditions (χ²(5) = 29.2, p < 0.001,
Cramér's V = 0.70; approximate, because expected counts are small) and so does the time to
extinction (log-rank χ²(5) = 55.4, p < 0.001; a run alive at the end counts as lasting at
least that long).

Those two tests say that the six differ, not which. Comparing only `hybrid` with `instinct`
was not declared in advance: on its own that contrast gives log-rank χ²(1) = 6.12, p = 0.013,
with one extinction against six. It is one of fifteen pairs that could have been picked after
seeing the table, so it is a lead to test on new seeds, not a result.

![Population over time, scarce food](figures/learning-scarce-food-population.svg)

## Experiment 2: sufficient food

**Question.** Where food is easier to find, does learning during life still change how large
a population a world carries, compared with inheriting behaviour alone?

**Hypothesis.** With four times the standing food of the scarce world, the ways of deciding
differ much less: only random movers stay clearly below the others, and a hybrid of instinct
and learning carries at least as many organisms as instinct alone.

The world is the same except for the food: 160 pellets at the start and at most. Seeds 1101
to 1110.

### Result

![Mean population of every run, sufficient food](figures/learning-sufficient-food-runs.svg)

| Controller | Mean population | 95% CI | SD | Runs that died out |
|---|---:|---:|---:|---:|
| instinct | 476.8 | 399.4 to 554.1 | 108.2 | 0 of 10 |
| hybrid | 443.5 | 402.1 to 484.8 | 57.8 | 0 of 10 |
| qlearning | 328.6 | 282.4 to 374.9 | 64.7 | 0 of 10 |
| neural | 392.7 | 354.2 to 431.2 | 53.8 | 0 of 10 |
| rule | 353.1 | 313.7 to 392.6 | 55.1 | 0 of 10 |
| random | 145.6 | 111.6 to 179.5 | 47.5 | 0 of 10 |

The means differ: Welch's ANOVA F(5, 25.1) = 40.3, p < 0.001, η² = 0.736; Kruskal–Wallis
H = 37.3, p < 0.001. Against the control, after Holm's correction:

| Pair | Difference | 95% CI | Hedges' g | Adjusted p |
|---|---:|---:|---:|---:|
| hybrid against instinct | −33 | −117 to 50 | −0.37 | 0.41 |
| qlearning against instinct | −148 | −233 to −63 | −1.59 | 0.009 |
| neural against instinct | −84 | −167 to −2 | −0.94 | 0.093 |
| rule against instinct | −124 | −206 to −41 | −1.38 | 0.020 |
| random against instinct | −331 | −412 to −250 | −3.80 | < 0.001 |

The hypothesis was wrong about the first part: the ways of deciding still differed clearly,
and not only at the bottom. Organisms that learn everything anew carried about 150 fewer than
those that inherit, and so did the hand-written rules. On the second part the data are silent:
the hybrid's population was not shown to differ from instinct's, and the interval allows it to
be 117 smaller or 50 larger.

![Population over time, sufficient food](figures/learning-sufficient-food-population.svg)

## Across the two worlds (exploratory)

These comparisons were not declared in advance.

| | instinct | hybrid | qlearning | neural | rule | random |
|---|---:|---:|---:|---:|---:|---:|
| Deepest generation, scarce | 7.5 | 13.1 | 2.6 | 3.4 | 16.8 | 0.8 |
| Deepest generation, sufficient | 18.5 | 17.9 | 9.7 | 20.8 | 22.8 | 16.4 |
| Food left standing, sufficient | 29.4 | 30.1 | 60.1 | 33.3 | 17.3 | 117.7 |
| Mean age at death, sufficient | 784 | 758 | 803 | 798 | 623 | 964 |

- **The rule-based foragers change place.** They held the largest populations where food was
  scarce and among the smallest where it sufficed, while grazing the field lowest in both.
  This is the pattern of [the controllers experiment](controllers.md): skill at finding food
  decides whether a population lasts, and does not decide how large a lasting one is.
- **Learners that start empty pass through fewer generations.** With sufficient food the
  deepest lineage of a `qlearning` run reached generation 9.7 on average, against 16 to 23 for
  every other controller, random movers included, and twice as much food was left standing
  as under the controllers that inherit. The outcomes recorded here cannot say why. One
  reading is that an organism born with an empty table reproduces late, once it has learned
  to feed; the age of parents at reproduction would show it, and it was not recorded.
- **Inherited networks failed where inherited tables did not.** Under scarce food `neural`
  died out in nine runs and `instinct` in six. The two inherit different things (a table of 50
  situations by 5 actions, or the weights of a network that reads the senses directly) and
  mutate by different parameters, so the comparison is between two designs, not between
  "tables" and "networks" in general.

## What this does not show

- That learning is useless, or useful. The comparison that the question is about (hybrid
  against instinct) is not established in either direction in either world. Ten runs per
  condition cannot see a difference smaller than about a fifth of the population where food
  sufficed, and can see far less where populations either hold or collapse.
- That these learners learn well. The situations an organism can tell apart, the reward and
  the exploration schedule are modelling decisions; a different reduction of the senses would
  make a different learner. See what is programmed and what can emerge in
  [the algorithm note](../algorithms/learning.md).
- Anything about what one organism knows. The outcomes are head counts of populations. No
  claim is made that an organism understands its world; it holds a table of numbers that the
  update rule adjusts.
- A fair race between the controllers. Each has its own parameters (mutation of tables, of
  weights, the learning rate), set once and not tuned for these worlds.

## Reproduce

```powershell
cd backend
.\.venv\Scripts\python -m app.cli experiment ..\experiments\learning-scarce-food.json --workers 6
.\.venv\Scripts\python -m app.cli experiment ..\experiments\learning-sufficient-food.json --workers 6
.\.venv\Scripts\python ..\scripts\verify_research.py learning-scarce-food learning-sufficient-food
```

Engine 0.3.0, commit `ae4aa11`, Python 3.13.2, NumPy 2.5.5, Windows 11, 6 worker processes.
