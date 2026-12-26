import { describe, expect, it } from 'vitest';

import type { Frame } from '../../types/api';
import { choose, neighbour } from './choose';

function organisms(
  rows: { id: number; generation?: number; energy?: number }[],
): Frame['organisms'] {
  const column = (value: (row: (typeof rows)[number]) => number) => rows.map(value);
  return {
    id: column((row) => row.id),
    generation: column((row) => row.generation ?? 0),
    energy: column((row) => row.energy ?? 0),
    x: column(() => 0),
    y: column(() => 0),
    heading: column(() => 0),
    size: column(() => 1),
    speed: column(() => 0),
    health: column(() => 1),
    species: column(() => 0),
    diet: column(() => 0),
    swift: column(() => 1),
  };
}

describe('choose', () => {
  const living = organisms([
    { id: 40, generation: 2, energy: 0.3 },
    { id: 12, generation: 1, energy: 0.9 },
    { id: 77, generation: 5, energy: 0.9 },
    { id: 63, generation: 5, energy: 0.1 },
  ]);

  it('finds the organism born before the rest, whatever the order of the frame', () => {
    expect(choose(living, 'earliest')).toBe(12);
  });

  it('finds the latest generation and gives a tie to the earlier born', () => {
    expect(choose(living, 'generation')).toBe(63);
  });

  it('finds the fullest reserve and gives a tie to the earlier born', () => {
    expect(choose(living, 'energy')).toBe(12);
  });

  it('has no answer in an empty world', () => {
    expect(choose(organisms([]), 'earliest')).toBeNull();
    expect(choose(organisms([]), 'energy')).toBeNull();
  });
});

describe('neighbour', () => {
  const living = organisms([{ id: 40 }, { id: 12 }, { id: 77 }, { id: 63 }]);

  it('steps to the next born and to the one before', () => {
    expect(neighbour(living, 40, 1)).toBe(63);
    expect(neighbour(living, 40, -1)).toBe(12);
  });

  it('goes round at both ends', () => {
    expect(neighbour(living, 77, 1)).toBe(12);
    expect(neighbour(living, 12, -1)).toBe(77);
  });

  it('starts at an end when nothing is selected', () => {
    expect(neighbour(living, null, 1)).toBe(12);
    expect(neighbour(living, null, -1)).toBe(77);
  });

  it('carries on from where a dead organism was', () => {
    expect(neighbour(living, 50, 1)).toBe(63);
    expect(neighbour(living, 50, -1)).toBe(40);
  });

  it('stays on the only organism there is, and has no answer in an empty world', () => {
    expect(neighbour(organisms([{ id: 5 }]), 5, 1)).toBe(5);
    expect(neighbour(organisms([]), 5, 1)).toBeNull();
  });
});
