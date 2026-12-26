# ADR-0009: Every inherited capacity has an upkeep

- **Status:** accepted
- **Date:** 2026-12-26

## Context

Selection in GENESIS is indirect: organisms that survive and reproduce pass on their genes.
The project's rule is that no trait may be an unconditional advantage. While documenting the
traits it turned out that two of the eleven genes, `lifespan` and `thermal_tolerance`, cost
nothing anywhere in the engine: a longer potential life and a wider comfort band were always
at least as good as a shorter and a narrower one.

## Problem

How should a free trait be handled, given that fixing it changes the result of every run?

## Considered alternatives

1. **Leave it and document it** — no result changes, but the stated rule is false, and any
   finding about those two genes would only show selection pushing a free trait upwards.
2. **Add the costs, switched off by default** — old runs stay reproducible, yet the default
   world still breaks the rule.
3. **Add the costs, on by default, and raise the engine version** — the default world obeys
   the rule; earlier results must be measured again.

## Decision

Alternative 3. Maintenance gains two terms, `longevity_rate` per 1,000 ticks of inherited
lifespan and `tolerance_rate` per 10 degrees of inherited tolerance, both paid every tick
whether or not the capacity is used. `ENGINE_VERSION` becomes 0.3.0.
`tests/unit/test_trade_offs.py` lists every gene as a capacity, a strategy or neutral, and
fails when a gene is not listed.

## Reasons

- A rule that is not enforced decays. The test turns "each trait has a cost" from a sentence
  into a check that a new gene cannot pass by accident.
- Both costs have a standard biological reading: the upkeep of a durable body, and the
  generalist's price for breadth.
- The experiments written up so far take minutes each to run again, and no write-up had been
  published with the old numbers.

## Trade-offs

- Runs and snapshots from engine 0.2.0 are not reproducible in 0.3.0 (snapshots are refused).
- The rates are modelling choices. They make the trade-offs exist; their size is not derived
  from data.

## Reconsider when

A measured result depends on the size of either rate. Then the rate becomes an experimental
factor in that design instead of a default.
