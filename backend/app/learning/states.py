"""What a tabular learner tells apart, and what it can do.

The senses are continuous; a table needs a finite number of situations. Each organism's
senses are reduced to one of :data:`STATE_COUNT` states, the product of three coarse readings:

* **food**: none sensed, ahead, to the left, to the right, or in reach (touching);
* **energy**: hungry (below half of capacity) or fed;
* **other**: the organism it must mind, which is the nearest grazer for a hunter and the
  nearest hunter for a grazer: none sensed, ahead, left, right, or close.

The five actions are motor commands, not skills: nothing here tells an organism to approach
food. Whether a learner comes to turn towards a pellet and eat it is for its experience (or,
for inborn tables, for selection) to settle.

Coarser states learn faster and tell less apart; this choice is a modelling decision, and a
different one would give a different learner.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

FOOD = ("no food", "food ahead", "food left", "food right", "food in reach")
ENERGY = ("hungry", "fed")
OTHER = ("nobody", "other ahead", "other left", "other right", "other close")
STATE_COUNT = len(FOOD) * len(ENERGY) * len(OTHER)

ACTIONS = ("forward", "turn left", "turn right", "eat", "rest")
ACTION_COUNT = len(ACTIONS)
# One row per action: turn in [-1, 1], throttle in [0, 1], eat in {0, 1}.
MOTOR: FloatArray = np.array(
    [
        [0.0, 1.0, 0.0],  # forward
        [1.0, 0.5, 0.0],  # turn left
        [-1.0, 0.5, 0.0],  # turn right
        [0.0, 0.15, 1.0],  # eat, or strike for a hunter
        [0.0, 0.0, 0.0],  # rest
    ]
)

AHEAD = math.cos(math.radians(25.0))  # a bearing within 25° of the heading counts as ahead
CLOSE = 0.8  # proximity from which the other organism counts as close


def _bearing(sin: FloatArray, cos: FloatArray) -> IntArray:
    """1 ahead, 2 left, 3 right, from a bearing given as sine and cosine."""
    return np.where(cos >= AHEAD, 1, np.where(sin > 0.0, 2, 3)).astype(np.int64)


def encode(sensors: FloatArray, reach: FloatArray) -> IntArray:
    """The state index of every organism, shape ``(N,)``.

    ``sensors`` is the ``(N, SENSOR_COUNT)`` matrix of :mod:`app.organisms.sensors`.
    ``reach`` is, per organism, the food proximity from which a pellet is touching its body.
    Complexity: O(N).
    """
    proximity = sensors[:, 2]
    food = np.where(
        proximity <= 0.0, 0, np.where(proximity >= reach, 4, _bearing(sensors[:, 0], sensors[:, 1]))
    )
    energy = (sensors[:, 5] >= 0.0).astype(np.int64)
    # A hunter reads prey (columns 8-10) and a grazer reads threats (11-13); never both.
    hunting = sensors[:, 10] > 0.0
    near = np.where(hunting, sensors[:, 10], sensors[:, 13])
    sin = np.where(hunting, sensors[:, 8], sensors[:, 11])
    cos = np.where(hunting, sensors[:, 9], sensors[:, 12])
    other = np.where(near <= 0.0, 0, np.where(near >= CLOSE, 4, _bearing(sin, cos)))
    return (food + len(FOOD) * energy + len(FOOD) * len(ENERGY) * other).astype(np.int64)


def describe(state: int) -> dict[str, str]:
    """The three readings behind a state index, in words."""
    if not 0 <= state < STATE_COUNT:
        raise ValueError(f"state {state} is outside 0..{STATE_COUNT - 1}")
    food, rest = state % len(FOOD), state // len(FOOD)
    return {
        "food": FOOD[food],
        "energy": ENERGY[rest % len(ENERGY)],
        "other": OTHER[rest // len(ENERGY)],
    }
