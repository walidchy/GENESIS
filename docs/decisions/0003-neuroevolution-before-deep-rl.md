# ADR-0003: Neuroevolution before deep reinforcement learning

- **Status:** accepted
- **Date:** 2026-12-23

## Context

Organisms need adaptive controllers. Hundreds of organisms act every tick on a CPU-only
laptop. The project also has an educational goal: the developer must understand every
algorithm.

## Problem

Which learning paradigm should drive organism behaviour first?

## Considered alternatives

1. **Deep reinforcement learning per organism** (e.g. PPO/DQN with PyTorch) — powerful, but
   one gradient-trained network per organism is computationally prohibitive on CPU, requires
   reward engineering per organism, and blurs the distinction between evolution and learning.
2. **Shared deep RL policy** — efficient, but organisms would no longer have individual
   heritable controllers, which removes evolution from the picture.
3. **Neuroevolution** — each organism owns a small feed-forward network whose weights are part
   of its genome. Weights change only through inheritance and mutation under natural selection.

## Decision

Neuroevolution first (alternative 3). Tabular Q-learning is added later (Milestone 8) as an
optional, clearly separated *lifetime learning* mechanism.

## Reasons

- Needs no gradients, datasets or reward shaping: survival and reproduction are the selection.
- A batched NumPy forward pass for 1,000 small networks costs well under a millisecond.
- It keeps the scientific story clean: population-level adaptation vs individual learning.

## Trade-offs

- Evolution is slow and noisy compared with gradient descent; improvements can take many
  generations and are not guaranteed.
- Network topology is fixed per experiment (no NEAT-style topology evolution yet).

## Reconsider when

Experiments show that fixed-topology neuroevolution plateaus on tasks that require credit
assignment within a lifetime, and the target hardware can afford it.
