import { describe, expect, it } from 'vitest';

import type { LoggedEvent, SpeciesNode, TimelineData } from '../../types/api';
import { fieldNotes } from './notes';
import { layoutTree } from './tree';

function species(id: number, parent: number | null, more: Partial<SpeciesNode> = {}): SpeciesNode {
  return {
    id,
    name: `S${id}`,
    parent,
    born: id * 10,
    extinct: null,
    peak: 10,
    population: 10,
    history: [],
    traits: {},
    ...more,
  };
}

function timeline(population: number[], events: LoggedEvent[] = []): TimelineData {
  return {
    tick: population.length * 10,
    origin: 0,
    keyframes: [0],
    parent: null,
    branch_tick: null,
    series: { tick: population.map((_, i) => i * 10), population },
    events,
  };
}

const METEOR: LoggedEvent = {
  kind: 'meteor',
  tick: 40,
  duration: 1,
  strength: 1,
  x: 0,
  y: 0,
  radius: 100,
  count: 1,
  source: 'manual',
  effect: { fatal: 12, injured: 20, food_burnt: 3 },
};

describe('field notes', () => {
  it('restates recorded facts, newest first', () => {
    const notes = fieldNotes(timeline([1, 5, 9, 4, 3, 3, 3, 3, 3], [METEOR]), [
      species(0, null),
      species(1, 0, { extinct: 60, peak: 7 }),
    ]);
    expect(notes.map((n) => n.tick)).toEqual([60, 40, 20, 10]);
    expect(notes[0]?.text).toBe('S1 died out after 50 ticks; at most 7 lived at once.');
    expect(notes[1]?.text).toBe('Meteor struck: 12 killed at once, 8 more injured.');
    expect(notes[2]?.text).toBe('The population peaked at 9.');
    expect(notes[3]?.text).toBe('S1 branched off from S0.');
  });

  it('does not call a still-rising population a peak', () => {
    expect(fieldNotes(timeline([1, 2, 3, 4, 5, 6, 7, 8, 9]), [])).toEqual([]);
  });

  it('records extinction at the first empty sample', () => {
    const notes = fieldNotes(timeline([9, 8, 7, 5, 3, 1, 0, 0, 0]), []);
    expect(notes[0]).toMatchObject({ tick: 60, text: 'The last organism died.' });
  });
});

describe('species tree layout', () => {
  it('keeps every subtree contiguous and parents above children', () => {
    const { rows } = layoutTree([
      species(0, null),
      species(1, null),
      species(2, 0),
      species(3, 1),
      species(4, 2),
    ]);
    expect(rows.map((r) => r.node.id)).toEqual([0, 2, 4, 1, 3]);
    expect(rows.map((r) => r.parentLane)).toEqual([null, 0, 1, null, 3]);
  });

  it('hides small extinct leaves first and says how many', () => {
    const { rows, hidden } = layoutTree(
      [species(0, null), species(1, 0, { extinct: 30, peak: 2 }), species(2, 0, { peak: 1 })],
      2,
    );
    expect(rows.map((r) => r.node.id)).toEqual([0, 2]);
    expect(hidden).toBe(1);
  });
});
