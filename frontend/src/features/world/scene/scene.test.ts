import { describe, expect, it } from 'vitest';

import type { Frame, MemoryPlace, WorldSummary } from '../../../types/api';
import { colorizer, NO_MEMORY_COLOR, RAMPS, rampRgb, speciesColor } from './colors';
import { buildField, heightAt, hexToRgb, reliefToHeight, surfaceAt, WATER_LEVEL } from './field';
import { markSegments, MemoryMarks } from './memoryMarks';
import { lerpAngle, MotionBuffer } from './motion';

function world(relief: number[][], biomes?: number[][]): WorldSummary {
  const rows = relief.length;
  const cols = relief[0]?.length ?? 0;
  return {
    width: cols * 20,
    height: rows * 20,
    boundary: 'closed',
    cell: 20,
    biome_palette: ['#000000', '#ffffff'],
    biome_names: ['grassland', 'volcanic'],
    biomes: biomes ?? relief.map((row) => row.map(() => 0)),
    obstacles: [],
    food_colour: '#9be08a',
    relief,
    version: 0,
  };
}

function frame(tick: number, organisms: Partial<Frame['organisms']>): Frame {
  const n = organisms.id?.length ?? 0;
  const zeros = () => new Array<number>(n).fill(0);
  return {
    tick,
    organisms: {
      id: [],
      x: zeros(),
      y: zeros(),
      heading: zeros(),
      size: zeros(),
      energy: zeros(),
      generation: zeros(),
      speed: zeros(),
      health: zeros(),
      species: zeros(),
      diet: zeros(),
      swift: zeros(),
      ...organisms,
    },
  } as Frame;
}

describe('terrain field', () => {
  it('keeps a flat world flat', () => {
    const flat = buildField(world(Array.from({ length: 6 }, () => new Array(8).fill(0.7))), 32);
    expect(Math.min(...flat.height)).toBeCloseTo(reliefToHeight(0.7), 3);
    expect(Math.max(...flat.height)).toBeCloseTo(reliefToHeight(0.7), 3);
    expect(heightAt(flat, 33, 71)).toBeCloseTo(reliefToHeight(0.7), 3);
  });

  it('never overshoots the relief it was given', () => {
    const rough = Array.from({ length: 9 }, (_, r) =>
      Array.from({ length: 9 }, (_, c) => ((r * 7 + c * 5) % 10) / 9),
    );
    const field = buildField(world(rough), 64);
    expect(Math.max(...field.height)).toBeLessThanOrEqual(reliefToHeight(1) + 1e-3);
    expect(Math.min(...field.height)).toBeGreaterThanOrEqual(reliefToHeight(0) - 1e-3);
  });

  it('floats bodies on water and keeps lookups finite outside the world', () => {
    const wet = buildField(world(Array.from({ length: 6 }, () => new Array(6).fill(0.1))), 16);
    expect(surfaceAt(wet, 50, 50)).toBeCloseTo(reliefToHeight(WATER_LEVEL));
    expect(Number.isFinite(heightAt(wet, -500, 9999))).toBe(true);
  });

  it('marks volcanic ground as hot', () => {
    const relief = Array.from({ length: 6 }, () => new Array<number>(6).fill(0.5));
    const all = buildField(
      world(
        relief,
        relief.map((row) => row.map(() => 1)),
      ),
      16,
    );
    expect(Math.min(...all.heat)).toBeCloseTo(1);
  });
});

describe('motion between frames', () => {
  it('interpolates by id even when rows move', () => {
    const buffer = new MotionBuffer();
    buffer.push(frame(1, { id: [5, 9], x: [0, 100], y: [0, 0] }), 1000);
    buffer.push(frame(2, { id: [9, 5], x: [110, 10], y: [0, 0] }), 1033);
    const state = buffer.sample(1033, 1000, 1000);
    expect([state.x[0], state.x[1]]).toEqual([100, 0]);
    const later = buffer.sample(5000, 1000, 1000);
    expect([later.x[0], later.x[1]]).toEqual([110, 10]);
  });

  it('shows newborns in place and jumps across a wrapped edge', () => {
    const buffer = new MotionBuffer();
    buffer.push(frame(1, { id: [1], x: [995], y: [5] }), 0);
    buffer.push(frame(2, { id: [1, 2], x: [3, 500], y: [5, 500] }), 33);
    const state = buffer.sample(33, 1000, 1000);
    expect([state.x[0], state.x[1]]).toEqual([3, 500]);
  });

  it('forgets the previous frame when the run is rewound', () => {
    const buffer = new MotionBuffer();
    buffer.push(frame(50, { id: [1], x: [400], y: [0] }), 0);
    buffer.push(frame(0, { id: [1], x: [100], y: [0] }), 33);
    expect(buffer.sample(33, 1000, 1000).x[0]).toBe(100);
  });

  it('turns the short way round', () => {
    expect(lerpAngle(3, -3, 0.5)).toBeCloseTo(Math.PI, 5);
    expect(lerpAngle(0, 1, 0.25)).toBeCloseTo(0.25);
  });
});

describe('colour modes', () => {
  it('maps the ends of a ramp to its first and last stop', () => {
    const stops = RAMPS.energy.stops.map(hexToRgb);
    expect(rampRgb(stops, -1)).toEqual(stops[0]);
    expect(rampRgb(stops, 2)).toEqual(stops[stops.length - 1]);
  });

  it('reads the value the mode names', () => {
    const f = frame(1, { id: [1, 2], energy: [0, 1], generation: [4, 9], species: [0, 1] });
    expect(colorizer('energy', f)(1)).toEqual(hexToRgb('#8ff7ea'));
    expect(colorizer('generation', f)(0)).toEqual(hexToRgb('#4a3fa8'));
    expect(colorizer('species', f)(1)).toEqual(hexToRgb(speciesColor(1)));
  });

  it('colours by the places an organism holds, out of the slots it has', () => {
    const f = frame(1, { id: [1, 2, 3, 4], memory: [-1, 0, 2, 4] });
    const colour = colorizer('memory', f, 4);
    const [none, half, all] = RAMPS.memory.stops.map(hexToRgb);
    expect(colour(1)).toEqual(none);
    expect(colour(2)).toEqual(half);
    expect(colour(3)).toEqual(all);
    // An organism that cannot remember is not on the ramp: it is not "none yet".
    expect(colour(0)).toEqual(hexToRgb(NO_MEMORY_COLOR));
    expect(RAMPS.memory.stops).not.toContain(NO_MEMORY_COLOR);
  });

  it('shows nobody as remembering when the frame says nothing about memory', () => {
    const f = frame(1, { id: [1] });
    expect(colorizer('memory', f)(0)).toEqual(hexToRgb(NO_MEMORY_COLOR));
  });
});

describe('marks of remembered places', () => {
  const place = (overrides: Partial<MemoryPlace>): MemoryPlace => ({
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
  });

  it('gives the two kinds different shapes inside the same ring', () => {
    const food = markSegments('food');
    const danger = markSegments('danger');
    for (const flat of [food, danger]) {
      for (let i = 0; i < flat.length; i += 2) {
        expect(Math.hypot(flat[i] ?? 0, flat[i + 1] ?? 0)).toBeLessThanOrEqual(1 + 1e-9);
      }
    }
    // 64 segments of ring each; then a ring of 24 inside for food, two strokes for danger.
    expect(food.length).toBe((64 + 24) * 4);
    expect(danger.length).toBe(64 * 4 + 2 * 4);
    expect(danger.slice(-8)).toEqual([-0.45, -0.45, 0.45, 0.45, -0.45, 0.45, 0.45, -0.45]);
  });

  it('puts each mark where the place is, as wide as a place, fainter as it fades', () => {
    const flat = world(Array.from({ length: 10 }, () => new Array(10).fill(0.5)));
    const field = buildField(flat, 32);
    const marks = new MemoryMarks();
    expect(marks.shown).toEqual({ food: 0, danger: 0 });
    marks.show(
      [
        place({ x: 30, y: 50 }),
        place({ slot: 1, kind: 'danger', x: 150, y: 20, strength: 0.2 }),
        place({ slot: 2, x: 90, y: 90, strength: 0.6 }),
      ],
      30,
      flat,
      field,
    );
    expect(marks.shown).toEqual({ food: 2, danger: 1 });
    const drawn = marks.group.children.filter((mark) => mark.visible);
    const at = drawn.map((mark) => [mark.position.x, mark.position.z, mark.scale.x]);
    // World (x, y) maps to scene (x - W/2, y - H/2); the world here is 200 by 200.
    expect(at).toEqual([
      [-70, -50, 30],
      [-10, -10, 30],
      [50, -80, 30],
    ]);
    const opacity = drawn.map(
      (mark) => (mark as unknown as { material: { opacity: number } }).material.opacity,
    );
    expect(opacity[0]).toBeCloseTo(0.9);
    expect(opacity[1]).toBeCloseTo(0.64);
    expect(opacity[2]).toBeCloseTo(0.38);

    marks.show([place({ kind: 'danger', x: 10, y: 10 })], 30, flat, field);
    expect(marks.shown).toEqual({ food: 0, danger: 1 });
    marks.hide();
    expect(marks.shown).toEqual({ food: 0, danger: 0 });
  });

  it('never draws more places than an organism can hold', () => {
    const flat = world(Array.from({ length: 4 }, () => new Array(4).fill(0.5)));
    const many = Array.from({ length: 12 }, (_, slot) => place({ slot, x: slot, y: slot }));
    const marks = new MemoryMarks();
    marks.show(many, 30, flat, buildField(flat, 32));
    expect(marks.shown).toEqual({ food: 8, danger: 0 });
  });
});
