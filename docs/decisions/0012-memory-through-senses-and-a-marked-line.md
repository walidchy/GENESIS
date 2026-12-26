# ADR-0012: Memory acts through senses, and is measured against an inert mark

- **Status:** accepted
- **Date:** 2026-12-26

## Context

Organisms were to be given a memory of places: limited in capacity, fading, and paid for. The
project's rules apply to it as to every other capacity. No trait may carry an unconditional
advantage, nothing may be scripted to look successful, and whether memory helps has to be
measured with independent runs as the units.

## Problem

Two questions that turned out to be one design. How does a memory influence what an organism
does without the engine deciding the outcome? And how is the worth of a memory to an
individual measured, when every organism of a world shares the same food?

## Considered alternatives

How memory reaches behaviour:

1. **The engine steers.** An organism with nothing in sight is moved towards its remembered
   food. Simple, and it would look convincing. But the benefit would be written into the
   engine: every kind of controller would gain it alike, and an experiment could only
   confirm what the code already says.
2. **Memory inside the controller.** A recurrent network keeps whatever state selection finds
   useful. Nothing is programmed, but nothing can be shown either: there is no "place" to
   list in an inspector, no capacity to limit and no upkeep to charge per slot.
3. **Memory as extra senses.** The store is explicit (places, kinds, strengths), and six more
   numbers in the sensor vector describe it. The controller makes of them what it can.

How its worth is measured:

- **A. Two worlds.** One where everyone remembers, one where nobody does; compare the sizes
  of the populations. This measures what memory does for a population, which is a different
  question: a trait can spread in a population without the population growing.
- **B. Two lines in one world.** Some founders have memory, the rest do not, and both live
  off the same food. The measure is the share of the living that descend from the
  remembering founders.
- **C. B with a control.** A further condition in which the same founders carry the mark
  and no memory. A line's share wanders by chance alone, and only this shows by how much.

## Decision

Alternative 3, measured by C, with A kept as an experiment of its own.

- Memory is acquired state in `Population.acquired["memory"]`
  ([ADR-0008](0008-inherited-and-acquired-state.md)) and reaches behaviour only through the
  six memory senses. The engine never moves an organism because of what it remembers.
- `memory.share` below 1 marks that share of the founders; they and their descendants have
  memory, the others have none and pay nothing. With `memory.slots` at 0 the mark has no
  effect at all: the control.
- Which founders are marked is computed from their ids (`frac(k · φ) < share`), not drawn.
- Every slot costs upkeep whether it is used or not.

## Reasons

- The hand-written forager's use of memory is two visible rules, and a neural controller's
  use is left to selection. In both cases the result of an experiment is a finding about the
  rules, not a restatement of the engine.
- The store is something a person can inspect: the places are listed, drawn on a map and
  marked on the ground exactly as held.
- The control earned its place in the first experiment. The inert mark ended at a share of
  0.02 in one run and 1.00 in another, from a start of one half. Without it a single run of
  the memory condition would have been unreadable.
- Experiment A answered its own question: a population in which everyone remembers was not
  shown to be larger. Reported alone, it would have been read as "memory does nothing".
- Marking by id leaves every random stream untouched, so a world with memory switched off,
  or with the inert mark, is bit for bit the world it was before. The published runs made
  before memory existed still reproduce on the current engine.

## Trade-offs

- The number of slots is a setting of the world, not a gene. Memory cannot evolve by degrees;
  a line has it or does not.
- The marked share is close to `share`, not equal to it (56 of 110 founders at 0.5), and
  which founders are marked is the same in every run with the same founder ids.
- The food senses report only the strongest remembered place. A controller cannot weigh two
  places against each other.
- The table-based controllers cannot read memory, so the comparison "learning with and
  without memory" cannot be run. Such a configuration is refused instead of being allowed to
  pay for a memory it cannot use.

## Reconsider when

- An experiment asks whether memory capacity evolves. That needs a gene for it, an upkeep
  that scales with the gene, and a new engine version.
- A controller with internal state is added. Its memory would be of the second kind, and the
  two would need to be told apart in the inspector and in the documentation.
- A result depends on which founders are marked. The rule would then be replaced by a draw
  from its own random stream, at the cost of a new engine version.
