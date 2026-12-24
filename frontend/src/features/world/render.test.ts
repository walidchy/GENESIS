import { describe, expect, it } from 'vitest';

import type { WorldSummary } from '../../types/api';
import { energyColor, fitWorld, paintBiomes } from './render';

describe('energyColor', () => {
  it('clamps out-of-range energy', () => {
    expect(energyColor(-1)).toBe(energyColor(0));
    expect(energyColor(2)).toBe(energyColor(1));
  });

  it('moves from warm (starving) to cool (thriving)', () => {
    const [, lowG, lowB] = parse(energyColor(0));
    const [, highG, highB] = parse(energyColor(1));
    // Thriving organisms are the cyan lumen end: more green+blue than the alarm-red low end.
    expect(highG + highB).toBeGreaterThan(lowG + lowB);
  });

  it('is a valid rgb string', () => {
    expect(energyColor(0.5)).toMatch(/^rgb\(\d+, \d+, \d+\)$/);
  });
});

describe('fitWorld', () => {
  it('scales to fit and centres the smaller axis', () => {
    const fit = fitWorld({ width: 1000, height: 1000 }, { width: 400, height: 800 });
    expect(fit.scale).toBeCloseTo(0.4);
    expect(fit.offsetX).toBeCloseTo(0);
    expect(fit.offsetY).toBeCloseTo(200); // (800 - 400) / 2
  });
});

describe('paintBiomes', () => {
  it('sizes the offscreen canvas to the biome grid', () => {
    const world = {
      biomes: [
        [0, 1, 2],
        [3, 4, 5],
      ],
      biome_palette: ['#000', '#111', '#222', '#333', '#444', '#555'],
    } as unknown as WorldSummary;
    const canvas = paintBiomes(world);
    expect(canvas.width).toBe(3);
    expect(canvas.height).toBe(2);
  });
});

function parse(rgb: string): [number, number, number] {
  const match = rgb.match(/\d+/g) ?? [];
  return [Number(match[0]), Number(match[1]), Number(match[2])];
}
