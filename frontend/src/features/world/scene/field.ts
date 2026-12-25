/**
 * The terrain as smooth, sampleable fields.
 *
 * The engine sends one relief value and one biome per coarse cell. Drawing those directly would
 * give stair steps, so both are smoothed onto a finer grid with a cubic B-spline (C² continuous,
 * and it never overshoots its inputs). The mesh and every organism read the *same* fine grid, so
 * nothing floats above or sinks into the ground.
 *
 * Height only shows how dry the ground is. It has no effect on the simulation (ADR-0002).
 */
import type { WorldSummary } from '../../../types/api';

export const RELIEF_HEIGHT = 110; // world units between the wettest and driest possible ground
export const WATER_LEVEL = 0.32; // relief under water, chosen close to the engine's wetland limit

export type RGB = [number, number, number];

export interface TerrainField {
  /** Grid points per side and spacing in world units. */
  nx: number;
  ny: number;
  stepX: number;
  stepY: number;
  height: Float32Array;
  color: Float32Array; // RGB triples in 0..1
  heat: Float32Array; // share of volcanic ground, 0..1
  waterHeight: number;
}

export function hexToRgb(hex: string): RGB {
  const value = parseInt(hex.replace('#', ''), 16);
  return [((value >> 16) & 255) / 255, ((value >> 8) & 255) / 255, (value & 255) / 255];
}

export function reliefToHeight(relief: number): number {
  return (relief - 0.5) * RELIEF_HEIGHT;
}

/** The four uniform cubic B-spline weights for a fractional offset. */
function splineWeights(t: number): [number, number, number, number] {
  const u = 1 - t;
  return [
    (u * u * u) / 6,
    (3 * t * t * t - 6 * t * t + 4) / 6,
    (-3 * t * t * t + 3 * t * t + 3 * t + 1) / 6,
    (t * t * t) / 6,
  ];
}

export function buildField(world: WorldSummary, resolution = 192): TerrainField {
  const rows = world.relief.length;
  const cols = world.relief[0]?.length ?? 0;
  const longest = Math.max(world.width, world.height);
  const nx = Math.max(2, Math.round((resolution * world.width) / longest) + 1);
  const ny = Math.max(2, Math.round((resolution * world.height) / longest) + 1);
  const field: TerrainField = {
    nx,
    ny,
    stepX: world.width / (nx - 1),
    stepY: world.height / (ny - 1),
    height: new Float32Array(nx * ny),
    color: new Float32Array(nx * ny * 3),
    heat: new Float32Array(nx * ny),
    waterHeight: reliefToHeight(WATER_LEVEL),
  };
  const palette = world.biome_palette.map(hexToRgb);
  const volcanic = world.biome_names.indexOf('volcanic');
  const clamp = (value: number, count: number) => Math.min(count - 1, Math.max(0, value));

  for (let j = 0; j < ny; j++) {
    const v = (j * field.stepY) / world.cell - 0.5;
    const row = Math.floor(v);
    const wy = splineWeights(v - row);
    for (let i = 0; i < nx; i++) {
      const u = (i * field.stepX) / world.cell - 0.5;
      const col = Math.floor(u);
      const wx = splineWeights(u - col);
      const at = j * nx + i;
      let relief = 0;
      let heat = 0;
      const rgb: RGB = [0, 0, 0];
      for (let a = 0; a < 4; a++) {
        const r = clamp(row + a - 1, rows);
        for (let b = 0; b < 4; b++) {
          const c = clamp(col + b - 1, cols);
          const weight = (wy[a] ?? 0) * (wx[b] ?? 0);
          relief += weight * (world.relief[r]?.[c] ?? 0.5);
          const biome = world.biomes[r]?.[c] ?? 0;
          const tone = palette[biome];
          if (tone) {
            rgb[0] += weight * tone[0];
            rgb[1] += weight * tone[1];
            rgb[2] += weight * tone[2];
          }
          if (biome === volcanic) heat += weight;
        }
      }
      // Scorched ground sinks into a shallow bowl, so a crater reads as one.
      field.height[at] = reliefToHeight(relief) - 14 * heat;
      field.heat[at] = heat;
      field.color.set(rgb, at * 3);
    }
  }
  return field;
}

/** Ground height at a world position (bilinear on the fine grid, clamped at the edges). */
export function heightAt(field: TerrainField, x: number, y: number): number {
  const u = Math.min(field.nx - 1.001, Math.max(0, x / field.stepX));
  const v = Math.min(field.ny - 1.001, Math.max(0, y / field.stepY));
  const i = Math.floor(u);
  const j = Math.floor(v);
  const fx = u - i;
  const fy = v - j;
  const at = j * field.nx + i;
  const h = field.height;
  const top = (h[at] ?? 0) * (1 - fx) + (h[at + 1] ?? 0) * fx;
  const bottom = (h[at + field.nx] ?? 0) * (1 - fx) + (h[at + field.nx + 1] ?? 0) * fx;
  return top * (1 - fy) + bottom * fy;
}

/** Where a body rests: on the ground, or on the water where the ground is below it. */
export function surfaceAt(field: TerrainField, x: number, y: number): number {
  return Math.max(heightAt(field, x, y), field.waterHeight);
}
