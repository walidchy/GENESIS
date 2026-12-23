"""Planar geometry for closed and toroidal (wrap-around) worlds.

In a **closed** world the edges are walls. In a **wrap** world the plane is a torus: the
shortest displacement from ``a`` to ``b`` along x is ``((bx − ax + W/2) mod W) − W/2``, i.e.
the raw difference folded into ``[−W/2, W/2)``. Every distance in the engine goes through
:meth:`Geometry.delta`, so sensing, contacts and metrics agree on the topology.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]

TWO_PI = 2.0 * np.pi


def wrap_angle(angle: FloatArray | float) -> FloatArray:
    """Fold angles into ``[−π, π)``."""
    return (np.asarray(angle) + np.pi) % TWO_PI - np.pi


@dataclass(frozen=True)
class Geometry:
    width: float
    height: float
    wrap: bool

    def delta(
        self, ax: FloatArray, ay: FloatArray, bx: FloatArray, by: FloatArray
    ) -> tuple[FloatArray, FloatArray]:
        """Shortest displacement vector from ``a`` to ``b`` (element-wise)."""
        dx = np.asarray(bx, dtype=np.float64) - ax
        dy = np.asarray(by, dtype=np.float64) - ay
        if self.wrap:
            dx = (dx + 0.5 * self.width) % self.width - 0.5 * self.width
            dy = (dy + 0.5 * self.height) % self.height - 0.5 * self.height
        return dx, dy

    def distance(
        self, ax: FloatArray, ay: FloatArray, bx: FloatArray, by: FloatArray
    ) -> FloatArray:
        dx, dy = self.delta(ax, ay, bx, by)
        return np.hypot(dx, dy)

    def confine(
        self, x: FloatArray, y: FloatArray, heading: FloatArray, radius: FloatArray | float
    ) -> tuple[FloatArray, FloatArray, FloatArray, NDArray[np.bool_]]:
        """Apply the boundary rule after movement.

        Returns new ``(x, y, heading, hit_wall)``. In a wrap world positions are folded back
        into the world and no wall is ever hit. In a closed world positions are clamped so the
        body stays inside, and the heading is reflected off the wall (angle of incidence =
        angle of reflection).
        """
        if self.wrap:
            return x % self.width, y % self.height, heading, np.zeros(x.shape, dtype=bool)
        r = np.broadcast_to(np.asarray(radius, dtype=np.float64), x.shape)
        x_lo, x_hi = r, self.width - r
        y_lo, y_hi = r, self.height - r
        hit_x = (x < x_lo) | (x > x_hi)
        hit_y = (y < y_lo) | (y > y_hi)
        x = np.clip(x, x_lo, x_hi)
        y = np.clip(y, y_lo, y_hi)
        heading = np.where(hit_x, np.pi - heading, heading)
        heading = np.where(hit_y, -heading, heading)
        return x, y, wrap_angle(heading), hit_x | hit_y

    def contains(self, x: FloatArray, y: FloatArray) -> NDArray[np.bool_]:
        return (x >= 0) & (x <= self.width) & (y >= 0) & (y <= self.height)
