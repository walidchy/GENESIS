/**
 * Smooth motion between authoritative frames.
 *
 * Frames arrive about 30 times a second and the screen may refresh faster, so positions are
 * interpolated between the two latest frames: the picture is always slightly in the past and
 * never extrapolates, so it cannot show a place the engine did not compute a path between.
 * Organisms are matched by id. One that is new appears where it is; one that crosses the edge
 * of a wrap-around world jumps instead of sweeping across the map.
 */
import type { Frame } from '../../../types/api';

export interface MotionState {
  count: number;
  id: Int32Array;
  x: Float32Array;
  y: Float32Array;
  heading: Float32Array;
}

const TWO_PI = Math.PI * 2;

/** Shortest way round from one angle to another. */
export function lerpAngle(from: number, to: number, t: number): number {
  let delta = (to - from) % TWO_PI;
  if (delta > Math.PI) delta -= TWO_PI;
  if (delta < -Math.PI) delta += TWO_PI;
  return from + delta * t;
}

export class MotionBuffer {
  private from: Frame | null = null;
  private to: Frame | null = null;
  private previousRow = new Int32Array(0); // row in `from` for each row in `to`, or -1
  private arrived = 0;
  private interval = 1000 / 30;
  private state: MotionState = MotionBuffer.allocate(256);

  private static allocate(capacity: number): MotionState {
    return {
      count: 0,
      id: new Int32Array(capacity),
      x: new Float32Array(capacity),
      y: new Float32Array(capacity),
      heading: new Float32Array(capacity),
    };
  }

  get latest(): Frame | null {
    return this.to;
  }

  /** Row of an organism in the latest frame, or -1. */
  rowOf(id: number): number {
    return this.to ? this.to.organisms.id.indexOf(id) : -1;
  }

  push(frame: Frame, now: number): void {
    const rewound = this.to !== null && frame.tick < this.to.tick;
    if (this.to) {
      // Follow the real arrival rhythm; ignore pauses, which are not a rhythm.
      const gap = now - this.arrived;
      if (gap < 500) this.interval += 0.15 * (Math.max(gap, 8) - this.interval);
    }
    this.from = rewound ? null : this.to;
    this.to = frame;
    this.arrived = now;
    const rows = new Map<number, number>();
    this.from?.organisms.id.forEach((id, row) => rows.set(id, row));
    this.previousRow = Int32Array.from(frame.organisms.id, (id) => rows.get(id) ?? -1);
  }

  clear(): void {
    this.from = this.to = null;
    this.state.count = 0;
  }

  /** Interpolated positions at `now`. The returned arrays are reused by the next call. */
  sample(now: number, width: number, height: number): MotionState {
    const to = this.to?.organisms;
    if (!to) return this.state;
    const n = to.id.length;
    if (this.state.id.length < n) this.state = MotionBuffer.allocate(Math.ceil(n * 1.5));
    const { state } = this;
    const from = this.from?.organisms;
    const t = Math.min(1, Math.max(0, (now - this.arrived) / this.interval));
    for (let i = 0; i < n; i++) {
      const x = to.x[i] ?? 0;
      const y = to.y[i] ?? 0;
      const heading = to.heading[i] ?? 0;
      const row = this.previousRow[i] ?? -1;
      state.id[i] = to.id[i] ?? -1;
      const px = from?.x[row] ?? x;
      const py = from?.y[row] ?? y;
      const jumped = Math.abs(x - px) > width / 2 || Math.abs(y - py) > height / 2;
      if (row < 0 || !from || jumped) {
        state.x[i] = x;
        state.y[i] = y;
        state.heading[i] = heading;
      } else {
        state.x[i] = px + (x - px) * t;
        state.y[i] = py + (y - py) * t;
        state.heading[i] = lerpAngle(from.heading[row] ?? heading, heading, t);
      }
    }
    state.count = n;
    return state;
  }
}
