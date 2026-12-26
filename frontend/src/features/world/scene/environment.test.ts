import * as THREE from 'three';
import { describe, expect, it } from 'vitest';

import type { WorldSummary } from '../../../types/api';
import { buildEnvironment, createUniforms, lightSky } from './environment';
import { buildField } from './field';
import { skyTones } from './sky';

function world(boundary: WorldSummary['boundary']): WorldSummary {
  // Dry on the left, a lake on the right that reaches the edge.
  const relief = Array.from({ length: 10 }, () =>
    Array.from({ length: 16 }, (_, column) => (column < 10 ? 0.8 : 0.1)),
  );
  return {
    width: 320,
    height: 200,
    boundary,
    cell: 20,
    biome_palette: ['#000000'],
    biome_names: ['grassland'],
    biomes: relief.map((row) => row.map(() => 0)),
    obstacles: [],
    food_colour: '#9be08a',
    relief,
    version: 0,
  };
}

function built(boundary: WorldSummary['boundary'] = 'closed') {
  const summary = world(boundary);
  const field = buildField(summary, 32);
  const group = buildEnvironment(summary, field, createUniforms());
  const named = <T extends THREE.Object3D>(name: string) => group.getObjectByName(name) as T;
  return { summary, field, sea: named<THREE.Mesh>('sea'), shore: named<THREE.Line>('shoreline') };
}

describe('the surroundings of the island', () => {
  it('lays one sheet of water at the height of the lakes, far beyond the island', () => {
    const { summary, field, sea } = built();
    expect(sea.position.y).toBe(field.waterHeight);
    sea.geometry.computeBoundingBox();
    const size = sea.geometry.boundingBox?.getSize(new THREE.Vector3());
    expect(size?.x).toBeGreaterThan(10 * summary.width);
    expect(size?.z).toBeGreaterThan(10 * summary.width);
    expect(size?.y).toBeCloseTo(0, 6);
  });

  it('draws the line that ends the simulation along the edge of the world, closed', () => {
    const { summary, field, shore } = built();
    const at = shore.geometry.getAttribute('position');
    const point = (k: number) => new THREE.Vector3().fromBufferAttribute(at, k);
    expect(point(0).distanceTo(point(at.count - 1))).toBeCloseTo(0, 6);
    shore.geometry.computeBoundingBox();
    const box = shore.geometry.boundingBox;
    expect(box?.min.x).toBeCloseTo(-summary.width / 2, 3);
    expect(box?.max.x).toBeCloseTo(summary.width / 2, 3);
    expect(box?.min.z).toBeCloseTo(-summary.height / 2, 3);
    expect(box?.max.z).toBeCloseTo(summary.height / 2, 3);
    // It runs on the ground, and on the water where a lake reaches the edge: never under it.
    expect(box?.min.y).toBeGreaterThan(field.waterHeight);
  });

  it('breaks the line only where the world wraps round', () => {
    expect(built('closed').shore.material).toBeInstanceOf(THREE.LineBasicMaterial);
    expect(built('closed').shore.material).not.toBeInstanceOf(THREE.LineDashedMaterial);
    const wrapped = built('wrap').shore;
    expect(wrapped.material).toBeInstanceOf(THREE.LineDashedMaterial);
    expect(wrapped.geometry.getAttribute('lineDistance')).toBeDefined();
  });

  it('takes the colours of the sky from the light and warmth of the world, and nothing else', () => {
    const uniforms = createUniforms();
    for (const [light, warmth] of [
      [0, 0],
      [0.5, 0],
      [1, 0.8],
      [1, -0.8],
    ] as const) {
      uniforms.uLight.value = light;
      uniforms.uWarmth.value = warmth;
      lightSky(uniforms);
      const { haze, zenith } = skyTones(light, warmth);
      expect(uniforms.uFog.value.toArray()).toEqual(haze);
      expect(uniforms.uSky.value.toArray()).toEqual(zenith);
    }
  });
});
