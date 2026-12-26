import { describe, expect, it } from 'vitest';

import type { Frame, WorldSummary } from '../../types/api';
import { drawWorld, fitWorld, groundAt, organismAt, paintBiomes, PICK_REACH } from './render';
import { RAMPS, speciesColor } from './scene/colors';

describe('fitWorld', () => {
  it('scales to fit and centres the smaller axis', () => {
    const fit = fitWorld({ width: 1000, height: 1000 }, { width: 400, height: 800 });
    expect(fit.scale).toBeCloseTo(0.4);
    expect(fit.offsetX).toBeCloseTo(0);
    expect(fit.offsetY).toBeCloseTo(200); // (800 - 400) / 2
  });
});

describe('organismAt', () => {
  // A 1000 x 1000 world in a 400 x 800 box: 0.4 px per unit, pushed 200 px down.
  const world = { width: 1000, height: 1000 };
  const box = { width: 400, height: 800 };
  const organisms = { id: [7, 8, 9], x: [100, 500, 520], y: [100, 500, 500] };

  it('selects the organism under the click', () => {
    expect(organismAt(world, organisms, box, { x: 40, y: 240 })).toBe(7);
  });

  it('prefers the nearer of two organisms within reach', () => {
    expect(organismAt(world, organisms, box, { x: 207, y: 400 })).toBe(9);
    expect(organismAt(world, organisms, box, { x: 201, y: 400 })).toBe(8);
  });

  it('selects nothing on open ground or in the margin around the map', () => {
    expect(organismAt(world, organisms, box, { x: 40 + PICK_REACH + 1, y: 240 })).toBeNull();
    expect(organismAt(world, organisms, box, { x: 40, y: 40 })).toBeNull();
  });
});

describe('groundAt', () => {
  const world = { width: 1000, height: 1000 };
  const box = { width: 400, height: 800 };

  it('turns a point of the map into world coordinates', () => {
    const spot = groundAt(world, box, { x: 100, y: 300 });
    expect(spot?.x).toBeCloseTo(250);
    expect(spot?.y).toBeCloseTo(250);
  });

  it('has no ground in the margin around the world', () => {
    expect(groundAt(world, box, { x: 100, y: 100 })).toBeNull();
    expect(groundAt(world, box, { x: 100, y: 700 })).toBeNull();
  });
});

describe('drawWorld', () => {
  /** A 2D context that records what was filled and stroked, and with which style. */
  function recorder() {
    const fills: string[] = [];
    const circles: { style: string; radius: number }[] = [];
    let radius = 0;
    const ctx = {
      fillStyle: '',
      strokeStyle: '',
      globalAlpha: 1,
      lineWidth: 1,
      imageSmoothingEnabled: true,
      save() {},
      restore() {},
      scale() {},
      translate() {},
      clearRect() {},
      drawImage() {},
      fillRect() {},
      beginPath() {
        radius = 0;
      },
      moveTo() {},
      lineTo() {},
      arc(_x: number, _y: number, r: number) {
        radius = r;
      },
      fill() {
        fills.push(String(this.fillStyle));
      },
      stroke() {
        if (radius > 0) circles.push({ style: String(this.strokeStyle), radius });
      },
    };
    return { ctx: ctx as unknown as CanvasRenderingContext2D, fills, circles };
  }

  const world = {
    width: 100,
    height: 100,
    obstacles: [],
    food_colour: '#ffffff',
  } as unknown as WorldSummary;
  const frame = {
    organisms: {
      id: [3, 4],
      x: [20, 60],
      y: [20, 60],
      heading: [0, 0],
      size: [1, 1],
      energy: [0, 1],
      generation: [0, 0],
      speed: [0, 0],
      health: [1, 1],
      species: [0, 1],
      diet: [0, 0],
      swift: [1, 1],
    },
    food: { x: [], y: [] },
  } as unknown as Frame;
  const box = { width: 200, height: 200 };
  const css = (hex: string) => {
    const value = parseInt(hex.slice(1), 16);
    return `rgb(${(value >> 16) & 255}, ${(value >> 8) & 255}, ${value & 255})`;
  };
  const draw = (look: Parameters<typeof drawWorld>[6]) => {
    const { ctx, fills, circles } = recorder();
    drawWorld(ctx, world, frame, {} as HTMLCanvasElement, box, 1, look);
    return { fills, circles };
  };

  it('colours organisms by species unless told otherwise', () => {
    expect(draw({}).fills).toEqual([css(speciesColor(0)), css(speciesColor(1))]);
  });

  it('colours by the mode the page chose, with the ramp its legend shows', () => {
    const stops = RAMPS.energy.stops;
    expect(draw({ mode: 'energy' }).fills).toEqual([
      css(stops[0] ?? ''),
      css(stops[stops.length - 1] ?? ''),
    ]);
  });

  it('rings the selected organism and draws how far it sees', () => {
    const none = draw({ selected: null, sight: 30 }).circles;
    const picked = draw({ selected: 4, sight: 30 }).circles;
    expect(picked.length - none.length).toBe(2);
    // 2 px per world unit here: sight 30 is a circle of 60 px.
    expect(picked.map((circle) => circle.radius)).toContain(60);
  });

  it('rings nothing when the selected organism is not in the frame', () => {
    expect(draw({ selected: 99, sight: 30 }).circles).toEqual(draw({}).circles);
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
