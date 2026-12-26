# Inherited traits and what they cost

Every organism inherits eleven genes. This note lists what each one gives, what it costs, and
how the rule "no trait is an unconditional advantage" is enforced.

Code: `backend/app/genetics/genome.py` (the genes), `backend/app/organisms/physiology.py`
(energy), `backend/app/evolution/reproduction.py`, `backend/app/evolution/predation.py`.
Tests: `backend/tests/unit/test_trade_offs.py`, `test_physiology.py`, `test_genome.py`.

## Why every trait must cost something

Selection in GENESIS is indirect: there is no fitness function, only organisms that survive
long enough to reproduce. If a gene made its bearer better at no price, selection could only
ever push it to the end of its range, in every world, and "evolution" would be a slow way of
printing a constant. A trait is interesting only when its best value depends on the world.

So each gene is one of three kinds:

- a **capacity**, which costs energy every tick whether or not it is used;
- a **strategy**, which moves a balance, so that its gain and its loss are two sides of one rule;
- **neutral**, with no effect on survival at all.

`tests/unit/test_trade_offs.py` lists every gene under one of the three and fails when a gene
exists that is not listed, so a new gene cannot be added without deciding what it costs.

## The genes

A gene is a number in `[0, 1]` that expresses linearly to a trait value in its range.
Mutation happens in gene space and stays inside `[0, 1]`, so no trait can leave its range.

| Trait | Range (founder) | Kind | What it gives | What it costs |
|---|---|---|---|---|
| `size` | 0.5–2 (1) | capacity | energy capacity ∝ size²; a larger body to touch food with; strike odds ∝ hunter size / prey size | basal upkeep ∝ size²; movement cost ∝ size² · speed²; turning rate ∝ 1/size |
| `max_speed` | 0.5–4 (2) | capacity | the top speed it can reach | upkeep ∝ max speed, paid at rest too; moving costs ∝ speed² |
| `sensor_range` | 20–120 (60) | capacity | how far it senses food and others | upkeep ∝ range |
| `lifespan` | 500–8000 (2500) | capacity | the age at which it dies of old age | upkeep ∝ lifespan, paid whether or not it lives that long |
| `thermal_tolerance` | 2–25 (8) | capacity | half-width of the temperature band it bears without stress | upkeep ∝ tolerance, paid whether or not it meets such temperatures |
| `metabolic_efficiency` | 0–1 (0.5) | strategy | up to 50% off all upkeep | digestion takes up to twice as long; maturity comes up to twice as late |
| `reproduction_threshold` | 0.3–0.95 (0.6) | strategy | reproducing only when well fed: a safer parent and a larger gift | fewer offspring, later |
| `offspring_investment` | 0.1–0.7 (0.4) | strategy | a better provisioned child | a more depleted parent |
| `carnivory` | 0–1 (0) | strategy | energy from prey ∝ carnivory; at 0.5 or more it strikes grazers | energy from plants falls to 10% at carnivory 1; a strike costs energy, hit or miss |
| `thermal_optimum` | −15–45 (18) | neutral | where the comfort band sits | nothing: a place on a scale, good only where the climate matches |
| `pigment` | 0–1 (0.5) | neutral | nothing | nothing: it changes by mutation and drift alone |

`pigment` is there on purpose. A trait that selection cannot see shows what drift alone does
in the same population, which is the baseline for claiming that another trait was selected.
`carnivory` is neutral too while predation is disabled.

## Energy, tick by tick

Energy leaves an organism through four channels (all rates are configurable under
`organisms.metabolism`, in energy units per tick):

```
maintenance = ( basal_rate          · size²
              + sensor_rate         · sensor_range / 100
              + speed_capacity_rate · max_speed
              + longevity_rate      · lifespan / 1000
              + tolerance_rate      · thermal_tolerance / 10 )
              · (1 − 0.5 · metabolic_efficiency)

movement    = movement_rate · size² · speed²
thermal     = thermal_rate · (degrees outside the comfort band) / 5
actions     = eat_attempt_cost per attempt, strike_cost per strike, learning.upkeep per tick
```

A default founder pays about 0.043 energy units per tick at rest, of a capacity of 100.
Health is separate: it falls under heat or cold beyond a grace margin and under biome hazards,
and recovers by spending energy. An organism dies when energy or health reaches zero, when it
reaches its lifespan, or when it is eaten.

## The two costs added in engine 0.3.0

Until engine 0.2.0, `lifespan` and `thermal_tolerance` cost nothing. More was always better,
which broke the rule above for two of the eleven genes. Engine 0.3.0 charges both:

- **`longevity_rate`** (default 0.002 per 1,000 ticks of lifespan). A body built to last is
  paid for every tick. Where most organisms starve young, a long potential life is wasted
  upkeep; where they live to old age, it pays. This is the trade-off behind the classical
  prediction that high external mortality favours short lives (Medawar, 1952; Williams, 1957;
  Kirkwood, 1977).
- **`tolerance_rate`** (default 0.003 per 10 degrees of tolerance). A wide comfort band is
  paid for in mild climates too, so a generalist is not simply a better specialist.

Setting either rate to 0 restores the old behaviour, deliberately and visibly. Runs made with
engine 0.2.0 are not reproducible with 0.3.0, and a snapshot from one is refused by the other.

## What is recorded

The population means of `size`, `max_speed`, `sensor_range`, `metabolic_efficiency`,
`lifespan`, `thermal_tolerance` and `carnivory` are sampled every ten ticks, charted while a
world runs and kept for every run of an experiment, where each is also an outcome
(`mean_<trait>`, read from the last sample with anyone alive).

Two quantities are easy to confuse and are kept apart by name. `mean_lifespan` is the mean of
the inherited maximum age: what the genomes allow. `mean_age_at_death` is how long organisms
actually lived. Where most die young, the gap between the two is upkeep paid for nothing.

## Reproduction

An organism reproduces when it is old enough (`maturity_age · (1 + metabolic_efficiency)`),
its cooldown has passed and its energy is at least `reproduction_threshold` of its capacity.
It gives `offspring_investment` of its current energy to the child and loses a further 5% of
the gift as overhead. Energy is moved and lost, never created. The child inherits the genome
with mutation: each gene changes with probability 0.12, by a Gaussian step (σ = 0.08) or, one
time in ten, by a fresh uniform draw.

Reproduction is asexual. A population cap blocks births when it is reached; it never removes
a living organism, and blocked births are counted so that a result set by the cap is flagged.

## Limits

- The costs are linear and their rates are modelling choices. They make trade-offs exist; they
  do not reproduce the physiology of any real organism.
- Genes act independently: there is no pleiotropy or epistasis beyond the shared energy budget.
- One gene per trait, one copy per organism: no dominance, no recombination.

## References

- P. B. Medawar, *An Unsolved Problem of Biology*, H. K. Lewis, 1952.
- G. C. Williams, "Pleiotropy, natural selection, and the evolution of senescence", *Evolution*
  11, 398–411, 1957.
- T. B. L. Kirkwood, "Evolution of ageing", *Nature* 270, 301–304, 1977.
- S. C. Stearns, *The Evolution of Life Histories*, Oxford University Press, 1992.
- R. Levins, *Evolution in Changing Environments*, Princeton University Press, 1968
  (specialists and generalists).
