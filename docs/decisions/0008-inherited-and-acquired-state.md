# ADR-0008: Inherited and acquired state are stored apart

- **Status:** accepted
- **Date:** 2026-12-25

## Context

With individual learning, an organism's behaviour has two sources: what it was born with and
what its own experience has changed. The project must be able to say which is which, for one
organism in the inspector and for a population in an experiment.

## Problem

Where does what an organism learns live, and can it ever reach its offspring?

## Considered alternatives

1. **Let learning overwrite the inherited values** — simplest, one table per organism. But
   offspring would inherit what the parent learned (Lamarckian inheritance), and the engine
   could no longer tell evolution from learning.
2. **Keep learned state inside each controller object** — separates the two, but the state
   would not follow births, deaths, snapshots and the state hash unless every such path knew
   about every controller.
3. **A second store on the population, beside the genome** — `Population.acquired`, a
   dictionary of arrays whose first axis is the organism.

## Decision

Alternative 3. Inherited values stay in `Population.genes` and `Population.weights`.
Everything acquired in life lives in `Population.acquired`: rows are created empty at birth,
dropped at death, saved in snapshots, included in the state hash, and never read by
reproduction. A controller that learns starts each newborn from its inborn values and writes
only to the acquired copy.

## Reasons

- "No Lamarckian inheritance" becomes a property of the storage, not a convention: the
  reproduction code has no access path to acquired state.
- The inspector can show both tables of one organism and mark where they differ.
- Births, deaths, snapshots and determinism handle every future kind of acquired state
  (memory, for instance) without new code.

## Trade-offs

- A learning organism holds its table twice (250 numbers each).
- A world in which learned behaviour *is* inherited cannot be configured. It would have to be
  added on purpose, as its own documented rule.

## Reconsider when

An experiment calls for cultural transmission or epigenetic inheritance. That is then a new,
explicit channel between organisms, not a relaxation of this boundary.
