import { describe, expect, it } from 'vitest';

import type { MemoryPlace, MemoryReport } from '../../types/api';
import { describePlace, layoutMemory } from './memoryMap';

function place(overrides: Partial<MemoryPlace>): MemoryPlace {
  return {
    slot: 0,
    kind: 'food',
    x: 0,
    y: 0,
    strength: 1,
    formed: 0,
    age: 0,
    dx: 0,
    dy: 0,
    distance: 0,
    ...overrides,
  };
}

function memory(places: MemoryPlace[]): MemoryReport {
  return { slots: 4, radius: 30, remembers: true, places };
}

describe('layoutMemory', () => {
  it('puts the organism at the centre and each place where it lies from it', () => {
    const layout = layoutMemory(
      memory([
        place({ dx: 120, dy: 0, distance: 120 }),
        place({ slot: 1, kind: 'danger', dx: 0, dy: -60, distance: 60, strength: 0.4 }),
      ]),
      60,
      200,
    );
    // The farthest place plus its own size (150 u) spans the half-width less the margin.
    expect(layout.scale).toBeCloseTo(94 / 150);
    const [east, north] = layout.places;
    expect(east?.cx).toBeCloseTo(100 + 120 * layout.scale);
    expect(east?.cy).toBeCloseTo(100);
    expect(north?.cx).toBeCloseTo(100);
    expect(north?.cy).toBeCloseTo(100 - 60 * layout.scale);
    expect(east?.r).toBeCloseTo(30 * layout.scale);
    expect(layout.sight).toBeCloseTo(60 * layout.scale);
  });

  it('never draws outside the map, however far a place is', () => {
    const far = memory([place({ dx: -900, dy: 700, distance: Math.hypot(900, 700) })]);
    const { places, size } = layoutMemory(far, 60, 160);
    const only = places[0];
    if (!only) throw new Error('no place');
    expect(only.cx - only.r).toBeGreaterThanOrEqual(0);
    expect(only.cy + only.r).toBeLessThanOrEqual(size);
  });

  it('scales to the sensing range when nothing is remembered beyond it', () => {
    const near = layoutMemory(memory([place({ dx: 5, dy: 5, distance: 7.1 })]), 80, 200);
    expect(near.sight).toBeCloseTo(94);
    expect(layoutMemory(memory([]), 80, 200).places).toEqual([]);
  });

  it('draws a fading memory fainter, and a tiny place still visibly', () => {
    const layout = layoutMemory(
      memory([
        place({ strength: 1 }),
        place({ slot: 1, strength: 0.05, dx: 2000, distance: 2000 }),
      ]),
      60,
      200,
    );
    const [fresh, faint] = layout.places;
    expect(fresh?.opacity).toBeCloseTo(0.9);
    expect(faint?.opacity).toBeCloseTo(0.2825);
    expect(faint?.r).toBe(2.5);
  });
});

describe('describePlace', () => {
  it('says what happened there, when, how far and how strongly it is held', () => {
    expect(describePlace(place({ age: 213, distance: 124.4, strength: 0.653 }))).toBe(
      'It ate here 213 ticks ago, 124 u away. Strength 0.65.',
    );
    expect(describePlace(place({ kind: 'danger', age: 0, distance: 3, strength: 1 }))).toBe(
      'It lost health here this tick, 3 u away. Strength 1.00.',
    );
  });
});
