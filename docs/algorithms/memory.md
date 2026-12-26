# A memory of places

What an organism can remember, how a memory changes, what it costs, how it reaches behaviour,
and how its worth is measured. Memory is off unless a world asks for it, and a world without
it is bit for bit the world it was before memory existed.

Code: `backend/app/organisms/memory.py`, the *remember* phase of
`backend/app/simulation/engine.py`, the two memory rules of the forager in
`backend/app/organisms/controllers.py`.
Tests: `backend/tests/unit/test_memory.py`, `backend/tests/unit/test_memory_engine.py`.
Measured results: [`../research/memory.md`](../research/memory.md).

## What a memory is

A memory is a place and what happened there. An organism has `slots` of them (four in the
preset and in every experiment so far, eight at most), and each slot holds five numbers:

| Field | Meaning |
|---|---|
| `x`, `y` | where it happened, in world units |
| `strength` | 1 when the memory is formed or refreshed, then fading; 0 in an empty slot |
| `kind` | empty, **food** (the organism ate there) or **danger** (it lost health there) |
| `formed` | the tick it was formed or last refreshed |

The whole population's memories are one array of shape `(N, slots, 5)` in
`Population.acquired["memory"]`. It is acquired state
([ADR-0008](../decisions/0008-inherited-and-acquired-state.md)): rows are created empty at
birth, dropped at death, saved in snapshots and included in the state hash, and the
reproduction code never reads them.

**Nothing remembered is inherited.** A newborn starts with empty slots, whatever its parent
knew.

## Four rules, and nothing else

A memory changes in four ways. All are programmed; none looks at whether the memory was
useful.

| Rule | When | Effect |
|---|---|---|
| **forming** | the organism eats, or ends a tick with less health than it began | the experience takes a slot (see below) at strength 1 |
| **fading** | every tick | `strength ← strength · (1 − decay)`, with `decay` 0.002 |
| **giving up** | the organism is within `radius` of a food memory and sees no food | a further `strength ← strength · (1 − disappointment)`, with `disappointment` 0.03 |
| **forgetting** | `strength < forget_below` (0.05) | the slot is emptied |

Which slot an experience takes, in this order:

1. the nearest remembered place **of the same kind** within `radius` (30 u). That memory is
   refreshed and moved to the new spot, so a patch of food is one memory and not four;
2. an empty slot;
3. the weakest memory, which is overwritten. Capacity is limited, and what is kept is what
   was reinforced most recently.

With the default values a memory that is never refreshed is at half strength after 346 ticks
and is forgotten after 1,496. A food memory whose owner stands at the place and finds nothing
is forgotten after 92 ticks. An organism therefore searches around a place where it ate, and
stops when nothing more turns up.

What counts as a loss of health is the net change over the tick's metabolism: heat or cold
beyond the organism's tolerance, or a hazardous biome. Two things do not count. An injury from
a meteor is applied before the tick's health is noted, so it leaves no memory. And a grazer
struck by a hunter is dead, not hurt.

Complexity: each rule is one vectorised pass, O(N · slots) per tick.

## What it costs

Each slot costs `upkeep` energy per tick (0.001 EU), **used or not**, on top of the upkeep of
the body ([traits and costs](traits-and-costs.md)). Four slots cost 0.004 EU per tick, which
is 9% of what a founder of the default world spends at rest (0.0432 EU per tick, measured).
An organism with memory pays this from birth, before it has anything to remember.

The price is what makes memory a trade-off and not a free improvement. The experiment that
varied it found the remembering line no longer gaining at four times this price and all but
eliminated at sixteen times.

## How a memory reaches behaviour

Memory does not move an organism. It adds **six senses** to the fourteen every organism has,
and the organism's controller makes of them what it can.

| Sense | Value |
|---|---|
| `memory_food_sin`, `memory_food_cos` | bearing, relative to the heading, of the **strongest** remembered food place. Both are 0 when there is none, and also while the organism is within `radius` of it: there is then nowhere to be pointed to |
| `memory_food_strength` | the strength of that memory; 0 when there is none. Strength without a bearing means "this is the place" |
| `memory_danger_sin`, `memory_danger_cos` | bearing of the **nearest** remembered danger |
| `memory_danger_proximity` | `strength · (1 − distance / sensor_range)`, clipped to 0–1: a danger far away or nearly forgotten weighs little, and one beyond the organism's own sensing range weighs nothing |

What a controller does with them:

- **The hand-written forager** (`rule`) has two more rules, both for when no food is in
  sight. It turns towards the strongest remembered food place (a full turn when the place is
  behind it), and it turns away from a remembered danger that lies ahead with a proximity
  above 0.5. At a remembered place it wanders as it always does, which keeps it searching
  there until the memory gives up. These rules are **programmed**. Whether they pay for the
  upkeep is not: that is what the experiments measure.
- **A neural controller** has six more inputs. Its weights on them start random and are
  shaped by selection alone. Nothing guarantees that a network comes to use them, and no
  experiment in this repository has measured it yet.
- **The table-based controllers** (`qlearning`, `instinct`, `hybrid`) reduce the senses to 50
  situations that do not include memory. A configuration that asks for memory with one of
  them is refused, so that no organism pays for a memory it cannot read.

## Who has memory: the marked line

With `share` at 1 every organism has memory. Below 1 only that share of the founders have
it, and their descendants with them: the **marked line**. The others store nothing, sense
nothing from memory and pay no upkeep. Both lines live off the same food in one world.

Which founders are marked is fixed by their ids, with no random draw:

```
founder k is marked  ⇔  frac(k · φ) < share        φ = 0.6180339887…
```

Multiples of the golden ratio spread evenly over the unit interval, so among any run of
consecutive ids very nearly `share` of them are marked (56 of 110 founders at a share of
0.5). The mark is recomputed from an organism's lineage whenever it is needed, so there is
nothing to store and nothing to inherit except the lineage itself. Because no random number
is drawn, marking never shifts another random stream. Migrants who arrive later are founders
of new lines and are marked by the same rule.

A world can also mark a line and give it **no slots**. The mark then has no effect at all.
That is the control every comparison needs: it shows how far a line's share wanders by chance
alone ([ADR-0012](../decisions/0012-memory-through-senses-and-a-marked-line.md)).

## Where it sits in a tick

Recall happens in the *sense* phase, from the memories as they stood at the end of the
previous tick. Storing happens in the *remember* phase, after feeding: giving up and fading
come first, then the tick's experiences are recorded, so what was just experienced ends the
tick at full strength. See [the simulation loop](../architecture/simulation-loop.md).

## What the laboratory shows

Everything shown is read from the store; nothing is drawn that the engine did not record.

- **Inspector.** The Organism tab lists the selected organism's memories strongest first
  (what happened, how far, how long ago, how strongly held) and draws them on a map around
  it, with its sensing range and the way it faces. A line marks the food place its memory
  sense points to, and is absent while it stands on that place, as the sense is. An organism
  with empty slots is told apart from one whose line has no memory.
- **World.** The same places are marked on the ground where they are, as wide as a place is:
  a small ring inside where it ate, a cross where it lost health, fainter as they fade.
- **Colouring.** *Memory* shades each organism by the number of places it holds; organisms
  of the line without memory are grey.
- **World tab.** The mean number of places held and the marked line's share of the living,
  with its course over the run.

The preset *Remembered places* is the world of the first experiment, with half of the
founders marked.

## What was measured

Five experiments, written up in [`../research/memory.md`](../research/memory.md):

- In competition where food grows in patches, the remembering line ended at 0.93 of the
  population on average against 0.51 for a line with the inert mark (12 runs each).
- Where food grows evenly the first 12 runs did not settle it; 24 new runs did (0.765
  against 0.353).
- A world in which every organism remembers was **not** shown to hold more organisms than a
  world in which none does (312 against 309).
- At four times the default upkeep the remembering line no longer gained; at sixteen times
  it ended below one half in all 12 runs.

Memory, in these worlds, changes who gets the food. It was not shown to change how many
organisms the food feeds.

## Limits

- **Places only.** There is no memory of other organisms, of events or of the organism's own
  path. A memory is a point with a fixed radius, not a map.
- **Capacity is not heritable.** The number of slots is a setting of the world, so memory
  cannot grow or shrink by evolution; it can only be present or absent in a line. A gene for
  capacity would be a new inherited trait and a new engine version.
- **Use is programmed for the forager.** The result "memory helps a line" is a result about
  those two rules in those worlds. The evolved use by neural controllers is untested.
- **Recall is exact.** A remembered position does not blur or drift; only its strength fades.
- **One strongest food place.** The food senses report a single place, so an organism never
  weighs two remembered places against each other.
