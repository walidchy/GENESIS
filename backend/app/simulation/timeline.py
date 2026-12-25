"""Rewinding a run: keyframes plus deterministic re-simulation.

Storing every tick would need gigabytes. Because the engine is deterministic, it is enough to
keep an exact snapshot (a *keyframe*) every ``interval`` ticks. Any past tick is then rebuilt by
loading the keyframe before it and running the engine forward, re-applying the interventions
that were made by hand at the ticks the event log recorded.

Memory is bounded: when the keyframes outgrow ``max_bytes`` or ``max_keyframes``, the interval
doubles and every keyframe off the new grid is dropped. A longer run costs a longer rewind,
never more memory. The first keyframe always stays.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.simulation import snapshot
from app.simulation.config import EventSpec

if TYPE_CHECKING:
    from app.simulation.engine import Engine


class Timeline:
    """Keyframes of one run, oldest first."""

    def __init__(
        self,
        engine: Engine,
        interval: int = 100,
        max_keyframes: int = 48,
        max_bytes: int = 64 * 1024 * 1024,
    ) -> None:
        self.interval = interval
        self.max_keyframes = max_keyframes
        self.max_bytes = max_bytes
        self.origin = engine.tick
        self._frames: dict[int, bytes] = {engine.tick: snapshot.save(engine)}

    @property
    def ticks(self) -> list[int]:
        return list(self._frames)

    @property
    def size(self) -> int:
        return sum(len(data) for data in self._frames.values())

    def observe(self, engine: Engine) -> None:
        """Call after every step: stores a keyframe when one is due."""
        if engine.tick % self.interval == 0 and engine.tick not in self._frames:
            self._frames[engine.tick] = snapshot.save(engine)
            while len(self._frames) > 2 and (
                len(self._frames) > self.max_keyframes or self.size > self.max_bytes
            ):
                self._thin()

    def rebuild(self, tick: int, event_log: list[dict]) -> Engine:
        """An independent engine in exactly the state the run had at ``tick``.

        Runs at most one interval of ticks, so it costs O(interval) steps.
        """
        start = max((t for t in self._frames if t <= tick), default=None)
        if start is None:
            raise ValueError(f"tick {tick} is before the start of this timeline")
        engine = snapshot.load(self._frames[start])
        by_hand: dict[int, list[EventSpec]] = {}
        for entry in event_log:
            if entry["source"] == "manual" and start <= entry["tick"] < tick:
                spec = {k: v for k, v in entry.items() if k not in ("source", "effect")}
                by_hand.setdefault(entry["tick"], []).append(EventSpec.model_validate(spec))
        while engine.tick < tick:
            for spec in by_hand.get(engine.tick, ()):
                engine.trigger(spec)
            engine.step()
        return engine

    def fork(self, engine: Engine) -> Timeline:
        """The timeline of a branch: shares the past up to the branch point."""
        branch = Timeline(engine, self.interval, self.max_keyframes, self.max_bytes)
        shared = {t: data for t, data in self._frames.items() if t < engine.tick}
        branch._frames = shared | branch._frames
        branch.origin = self.origin
        return branch

    def _thin(self) -> None:
        self.interval *= 2
        first, last = self.ticks[0], self.ticks[-1]
        self._frames = {
            t: data
            for t, data in self._frames.items()
            if t in (first, last) or t % self.interval == 0
        }
        if len(self._frames) > 2 and last % self.interval:
            del self._frames[last]  # keep the grid regular once other keyframes remain
