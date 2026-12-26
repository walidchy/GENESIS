"""What an organism remembers: a few places, each fading with time.

A memory is a place and what happened there. An organism has ``slots`` of them, and each holds

=====  ==========  ==============================================================
 0     x           where it happened (u)
 1     y
 2     strength    1 when formed or refreshed, then fading; 0 in an empty slot
 3     kind        0 empty, 1 food (it ate there), 2 danger (it lost health there)
 4     formed      the tick it was formed or last refreshed
=====  ==========  ==============================================================

for the whole population in one array of shape ``(N, slots, 5)``, kept in
``Population.acquired["memory"]``. It is *acquired* state: a newborn starts with empty slots
and nothing an organism remembers is passed to its offspring.

Four rules change a memory, and nothing else does:

* **forming**: an experience takes a slot. One within ``radius`` of a remembered place of the
  same kind refreshes that memory and moves it to the new spot, so a patch is one memory and
  not many. Otherwise it takes an empty slot, and when none is left it replaces the weakest
  memory: capacity is limited, and what is kept is what was reinforced most recently.
* **fading**: every tick each memory keeps ``1 - decay`` of its strength.
* **giving up**: a food memory whose owner is at the place and sees no food there loses a
  further ``disappointment`` of its strength on that tick. An organism therefore searches
  around a place where it ate, and stops if nothing more turns up.
* **forgetting**: a memory weaker than ``forget_below`` is erased and its slot is free again.

**Who has memory.** With ``share`` below 1 only some founders have it, and their descendants
with them: the *marked line*. The others never remember anything and pay nothing. Both kinds
then live off the same food in one world, which is how the worth of memory to an individual is
measured: by whether the marked line grows or shrinks. Which founders are marked is fixed by
their ids (:func:`marked`), not drawn at random, so marking never shifts another random number.
A world can also mark a line and give it no slots: a marker with no effect, the control such a
comparison needs.

What a memory is *for* is not decided here. :func:`senses` turns the store into six more
numbers in an organism's sensor vector, and its controller makes of them what it can: the
hand-written forager follows a rule, a neural controller has weights on them that selection
shapes, and nothing guarantees that either does better for it. Memory is paid for whether it
helps or not: ``upkeep`` energy per slot per tick.

Every function is one vectorised pass, O(N · slots).
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from app.simulation.geometry import Geometry, wrap_angle

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

X, Y, STRENGTH, KIND, FORMED = range(5)
FIELDS = 5
EMPTY, FOOD, DANGER = 0, 1, 2
KINDS = ("empty", "food", "danger")

GOLDEN = 0.6180339887498949  # fractional part of the golden ratio


def marked(lineage: IntArray, share: float) -> NDArray[np.bool_]:
    """Which organisms belong to the marked line, given the id of each one's founder.

    Founder ``k`` is marked when the fractional part of ``k · φ`` is below ``share``. Multiples
    of the golden ratio spread evenly over the unit interval, so among any run of consecutive
    founder ids very nearly ``share`` of them are marked, with no random draw and nothing to
    store: the mark can be recomputed from the lineage at any time. O(N).
    """
    lineage = np.asarray(lineage)
    if share >= 1.0:
        return np.ones(lineage.shape, dtype=bool)
    return (lineage * GOLDEN) % 1.0 < share


MEMORY_SENSES: tuple[str, ...] = (
    "memory_food_sin",
    "memory_food_cos",
    "memory_food_strength",
    "memory_danger_sin",
    "memory_danger_cos",
    "memory_danger_proximity",
)


def blank(n: int, slots: int) -> FloatArray:
    """Empty memories for ``n`` organisms, shape ``(n, slots, 5)``."""
    return np.zeros((n, slots, FIELDS), dtype=np.float64)


def held(memory: FloatArray) -> IntArray:
    """How many places each organism remembers now, shape ``(N,)``. O(N · slots)."""
    return (memory[:, :, KIND] != EMPTY).sum(axis=1)


def fade(memory: FloatArray, decay: float, forget_below: float) -> None:
    """One tick of fading, then forgetting what has become too weak. In place."""
    memory[:, :, STRENGTH] *= 1.0 - decay
    gone = (memory[:, :, KIND] != EMPTY) & (memory[:, :, STRENGTH] < forget_below)
    memory[gone] = 0.0


def give_up(
    memory: FloatArray,
    x: FloatArray,
    y: FloatArray,
    fruitless: NDArray[np.bool_],
    radius: float,
    share: float,
    geometry: Geometry,
) -> None:
    """Weaken the food memories of organisms that are at the place and see no food. In place.

    ``fruitless`` marks, per organism, that it sensed no food this tick.
    """
    dx, dy = geometry.delta(memory[:, :, X], memory[:, :, Y], x[:, None], y[:, None])
    here = (memory[:, :, KIND] == FOOD) & (np.hypot(dx, dy) <= radius) & fruitless[:, None]
    memory[:, :, STRENGTH] = np.where(
        here, memory[:, :, STRENGTH] * (1.0 - share), memory[:, :, STRENGTH]
    )


def record(
    memory: FloatArray,
    rows: IntArray,
    x: FloatArray,
    y: FloatArray,
    kind: int,
    tick: int,
    radius: float,
    geometry: Geometry,
) -> None:
    """Organisms ``rows`` each had an experience of ``kind`` at ``(x, y)`` this tick. In place.

    ``rows`` holds each organism at most once; ``x`` and ``y`` are aligned with it.
    The slot is, in this order: the nearest remembered place of that kind within ``radius``,
    an empty slot, the weakest memory. Ties go to the lowest slot.
    """
    rows = np.asarray(rows, dtype=np.int64)
    count = rows.size
    if count == 0 or memory.shape[1] == 0:
        return
    mine = memory[rows]
    dx, dy = geometry.delta(mine[:, :, X], mine[:, :, Y], x[:, None], y[:, None])
    distance = np.hypot(dx, dy)
    near = (mine[:, :, KIND] == kind) & (distance <= radius)
    refreshed = near.any(axis=1)
    nearest = np.where(near, distance, np.inf).argmin(axis=1)
    # An empty slot counts as weaker than any memory, so it is taken first.
    weakest = np.where(mine[:, :, KIND] == EMPTY, -1.0, mine[:, :, STRENGTH]).argmin(axis=1)
    slot = np.where(refreshed, nearest, weakest)
    memory[rows, slot, X] = x
    memory[rows, slot, Y] = y
    memory[rows, slot, STRENGTH] = 1.0
    memory[rows, slot, KIND] = float(kind)
    memory[rows, slot, FORMED] = float(tick)


def senses(
    memory: FloatArray,
    x: FloatArray,
    y: FloatArray,
    heading: FloatArray,
    reach: FloatArray,
    radius: float,
    geometry: Geometry,
) -> FloatArray:
    """The six memory senses of every organism, shape ``(N, 6)``, each in ``[-1, 1]``.

    * ``memory_food_sin``, ``memory_food_cos``: bearing, relative to the heading, of the
      *strongest* remembered food place. Both are 0 when there is none, and also when the
      organism is at that place (within ``radius``): there is then nowhere to be pointed to.
    * ``memory_food_strength``: the strength of that memory, 0 when there is none. Strength
      without a bearing therefore means "this is the place".
    * ``memory_danger_sin``, ``memory_danger_cos``: bearing of the *nearest* remembered danger.
    * ``memory_danger_proximity``: its strength times ``1 - distance / reach``, so a danger
      far away or nearly forgotten weighs little. 0 when there is none within ``reach``.

    ``reach`` is each organism's own sensing range: the scale it knows distances by.
    """
    n, slots = memory.shape[0], memory.shape[1]
    out = np.zeros((n, len(MEMORY_SENSES)), dtype=np.float64)
    if n == 0 or slots == 0:
        return out
    rows = np.arange(n)
    dx, dy = geometry.delta(x[:, None], y[:, None], memory[:, :, X], memory[:, :, Y])
    distance = np.hypot(dx, dy)
    relative = wrap_angle(np.arctan2(dy, dx) - heading[:, None])

    food = np.where(memory[:, :, KIND] == FOOD, memory[:, :, STRENGTH], 0.0)
    best = food.argmax(axis=1)
    strength = food[rows, best]
    away = (strength > 0.0) & (distance[rows, best] > radius)
    out[:, 0] = np.where(away, np.sin(relative[rows, best]), 0.0)
    out[:, 1] = np.where(away, np.cos(relative[rows, best]), 0.0)
    out[:, 2] = strength

    danger = memory[:, :, KIND] == DANGER
    nearest = np.where(danger, distance, np.inf).argmin(axis=1)
    closeness = 1.0 - distance[rows, nearest] / np.maximum(reach, 1e-9)
    proximity = memory[rows, nearest, STRENGTH] * np.clip(closeness, 0.0, 1.0)
    felt = danger[rows, nearest] & (proximity > 0.0)
    out[:, 3] = np.where(felt, np.sin(relative[rows, nearest]), 0.0)
    out[:, 4] = np.where(felt, np.cos(relative[rows, nearest]), 0.0)
    out[:, 5] = np.where(felt, proximity, 0.0)
    return out


def describe(memory: FloatArray, x: float, y: float, tick: int, geometry: Geometry) -> list[dict]:
    """One organism's memories (``memory`` has shape ``(slots, 5)``), strongest first.

    For the inspector: exactly what is stored, plus where each place lies from ``(x, y)`` now
    (``dx``, ``dy``: the shortest way there, which in a wrapped world may cross an edge).
    """
    held = np.flatnonzero(memory[:, KIND] != EMPTY)
    held = held[np.argsort(-memory[held, STRENGTH], kind="stable")]
    result = []
    for slot in held:
        px, py = float(memory[slot, X]), float(memory[slot, Y])
        dx, dy = (float(d) for d in geometry.delta(x, y, px, py))
        result.append(
            {
                "slot": int(slot),
                "kind": KINDS[int(memory[slot, KIND])],
                "x": round(px, 1),
                "y": round(py, 1),
                "strength": round(float(memory[slot, STRENGTH]), 4),
                "formed": int(memory[slot, FORMED]),
                "age": tick - int(memory[slot, FORMED]),
                "dx": round(dx, 1),
                "dy": round(dy, 1),
                "distance": round(float(np.hypot(dx, dy)), 1),
            }
        )
    return result
