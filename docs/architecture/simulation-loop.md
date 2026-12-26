# Simulation loop

The engine advances in **fixed timesteps** called *ticks*. A tick is an abstract unit of
simulated time: nothing inside a tick reads a clock. Every tick runs the same phases in the
same order, and each phase is one vectorised pass over **all organisms at once**. That removes
the hidden bias of a per-organism loop (`for organism in organisms: organism.update()`), where
the first organism in the list always moves, eats and reproduces before the others.

Code: `backend/app/simulation/engine.py` (`Engine.step`).

```mermaid
flowchart TD
    A[0 · Events<br/>start scheduled and triggered events, derive this tick's climate] --> B[1 · Index<br/>food and organisms, for nearest-neighbour queries]
    B --> C[2 · Sense<br/>fourteen normalised senses per organism, six more where organisms remember]
    C --> D[3 · Decide<br/>the controller maps senses to turn, throttle, eat]
    D --> E[4 · Move<br/>turn, accelerate, step, walls and rocks]
    E --> F[5 · Metabolise<br/>upkeep, movement, heat or cold, damage, healing]
    F --> G[6 · Hunt<br/>hunters in contact strike grazers]
    G --> H[7 · Feed<br/>organisms touching food eat it]
    H --> R[8 · Remember<br/>memories fade, a meal or a loss of health is stored<br/>only in a world with memory]
    R --> I[9 · Observe<br/>a learner is told what its action led to]
    I --> J[10 · Reproduce<br/>eligible organisms leave a mutated child]
    J --> K[11 · Die<br/>remove the dead, record one cause each]
    K --> L[12 · Advance<br/>age, digestion and reproduction timers]
    L --> M[13 · Regrow<br/>the food field regenerates]
    M --> N[Every 50 ticks: update species · every 10 ticks: sample metrics]
```

Four details of the order matter:

- **A learner observes before anyone reproduces.** The energy a parent gives its child is an
  investment, not a loss its last action should be blamed for.
- **Death is assessed after reproduction.** An organism that reaches its lifespan or a fatal
  injury on a tick may still leave a child on that tick. One killed by a hunter cannot: its
  energy went to the hunter, and it no longer eats.
- **One cause per death**, the first that applies: killed by a hunter, starved, damaged by the
  environment, old age.
- **An organism recalls before it acts and stores after it has eaten.** The memory senses of a
  tick read the memories as the previous tick left them. Storing comes after feeding: fading
  first, then the tick's meal or loss of health at full strength
  ([a memory of places](../algorithms/memory.md)).

## Determinism

- All randomness comes from `RandomStreams`: independent PCG64 generators spawned from one
  `numpy.random.SeedSequence(seed)`, one per subsystem (`world`, `resources`, `founders`,
  `mutation`, `conflicts`, `controllers`, `reproduction`, `events`, `learning`, `analytics`,
  `predation`). Adding a random draw in one subsystem does not shift the numbers of another.
  A stream's seed depends on its position in the list, so new streams are appended, never
  inserted.
- The `analytics` stream samples organisms for the diversity metric. It is a stream of its own
  so that measuring a run can never change it.
- Rows of the population stay in birth order. Removing the dead keeps the order of the living
  and children are appended, so no phase depends on where an organism happens to sit.
- Events triggered by hand are logged with the tick at which they took effect, and replayed at
  that tick when the past is rebuilt. An event always draws its random position, even when a
  position was given, so that choosing a place does not shift later events.
- `Engine.state_hash()` is a SHA-256 over the tick, the food count and the arrays of the
  population, including what organisms have learned. Tests assert that two runs with the same
  configuration and seed end in the same hash, and that a run restored from a snapshot
  continues exactly like the run that was never interrupted.

The guarantee holds for the same engine version, platform and NumPy version. Another processor
or NumPy build may round floating-point operations differently; that is stated, not hidden.
Snapshots from another engine version are refused, because the rules differ.

## Conflicts

**Food.** Each organism that tries to eat targets its nearest pellet within reach, and each
pellet goes to the nearest of the organisms targeting it. Exact ties are broken by a tiny
random priority from the `conflicts` stream. An organism eats at most one pellet per tick, a
pellet feeds at most one organism, and the others can try again on the next tick.

**Prey.** Each hunter that strikes picks its nearest grazer in contact. When several pick the
same grazer, only the closest strikes.

**The population cap.** When more organisms are ready to reproduce than the cap leaves room
for, the ones that do are chosen by a random permutation from the `reproduction` stream, never
by their position. The cap blocks births and never removes a living organism, and blocked
births are counted, so a result that the cap decided can be recognised as such.

## Cost of a tick

`N` organisms, `F` food pellets, `G` genes, `P` weights per network.

| Phase | Cost |
|---|---|
| Index | O(N log N + F log F): one sort by cell for each index |
| Sense | O(N·K + C): K neighbouring cells per organism, C candidates actually compared |
| Decide | O(N) for random, rule and tabular controllers; O(N·P) for neural networks |
| Move, metabolise, advance | O(N) |
| Remember, and the memory senses | O(N · slots) |
| Hunt, feed | O(Q·K + C) for the Q organisms that strike or try to eat |
| Reproduce | O(B·(G + P)) for B births |
| Die | O(N · columns) when anyone died: the arrays are compacted |
| Regrow | O(new pellets) |
| Species, every 50 ticks | O(N·G) for centroids plus O(S·K·G) for S strays against K species |
| Metrics, every 10 ticks | O(N) plus O(m²·G) for the diversity sample of m = 64 organisms |

In the worst case, with every point in one cell, a neighbour query degrades to O(N·F). The
choice of a hash grid over other structures is recorded in
[ADR-0004](../decisions/0004-spatial-hashing.md).
