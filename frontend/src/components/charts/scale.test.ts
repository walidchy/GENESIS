import { describe, expect, it } from 'vitest';

import { nearestIndex, niceCeil, niceTicks } from './scale';

describe('niceTicks', () => {
  it('covers the range with round steps', () => {
    expect(niceTicks(0, 100)).toEqual([0, 20, 40, 60, 80, 100]);
    expect(niceTicks(304, 1384)).toEqual([250, 500, 750, 1000, 1250, 1500]);
    expect(niceTicks(0.12, 0.47)).toEqual([0.1, 0.2, 0.3, 0.4, 0.5]);
    expect(niceTicks(-3, 7)).toEqual([-4, -2, 0, 2, 4, 6, 8]);
  });

  it('always encloses the data, even for a single value', () => {
    for (const [low, high] of [
      [3.3, 3.3],
      [0, 0],
      [1e-6, 3e-6],
      [-250, -10],
      [999, 1001],
    ] as const) {
      const ticks = niceTicks(low, high);
      expect(ticks.length).toBeGreaterThanOrEqual(2);
      expect(ticks[0]).toBeLessThanOrEqual(low);
      expect(ticks[ticks.length - 1]).toBeGreaterThanOrEqual(high);
      const steps = ticks.slice(1).map((tick, i) => tick - (ticks[i] ?? 0));
      expect(Math.max(...steps) - Math.min(...steps)).toBeLessThan(1e-9 * Math.max(1, high));
    }
    expect(niceTicks(Number.NaN, 1)).toEqual([0, 1]);
  });
});

describe('niceCeil and nearestIndex', () => {
  it('ends an axis on a readable number', () => {
    expect(niceCeil(87)).toBe(100);
    expect(niceCeil(1236)).toBe(1500);
    expect(niceCeil(0)).toBe(1);
  });

  it('finds the closest entry of an ascending list', () => {
    const ticks = [0, 10, 20, 30];
    expect(nearestIndex(ticks, 14)).toBe(1);
    expect(nearestIndex(ticks, 16)).toBe(2);
    expect(nearestIndex(ticks, -5)).toBe(0);
    expect(nearestIndex(ticks, 99)).toBe(3);
  });
});
