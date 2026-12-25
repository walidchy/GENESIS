import { describe, expect, it } from 'vitest';

import type { Frame, WorldSummary } from '../../../types/api';
import { colorizer, RAMPS, rampRgb, speciesColor } from './colors';
import { buildField, heightAt, hexToRgb, reliefToHeight, surfaceAt, WATER_LEVEL } from './field';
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
});
