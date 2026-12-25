import { describe, expect, it } from 'vitest';

import type { LearningReport } from '../../types/api';
import {
  changedPreferences,
  choiceText,
  largestValue,
  preference,
  readingOf,
  situationText,
  stateIndex,
  widestMargin,
} from './learning';

const FOOD = ['no food', 'food ahead', 'food left', 'food right', 'food in reach'];
const ENERGY = ['hungry', 'fed'];
const OTHER = ['nobody', 'other ahead', 'other left', 'other right', 'other close'];
const ACTIONS = ['forward', 'turn left', 'turn right', 'eat', 'rest'];

function report(overrides: Partial<LearningReport> = {}): LearningReport {
  const empty = () => Array.from({ length: 50 }, () => [0, 0, 0, 0, 0]);
  return {
    kind: 'hybrid',
    learns: true,
    inherits: true,
    food: FOOD,
    energy: ENERGY,
    other: OTHER,
    actions: ACTIONS,
    state: 2,
    situation: { food: 'food left', energy: 'hungry', other: 'nobody' },
    choice: 1,
    explored: false,
    epsilon: 0.04,
    reward: 0.01,
    changed: 0,
    table: empty(),
    inborn: empty(),
    ...overrides,
  };
}

describe('situations', () => {
  it('counts food first, then energy, then the other organism, as the engine does', () => {
    const r = report();
    expect(stateIndex(r, { food: 0, energy: 0, other: 0 })).toBe(0);
    expect(stateIndex(r, { food: 4, energy: 0, other: 0 })).toBe(4);
    expect(stateIndex(r, { food: 0, energy: 1, other: 0 })).toBe(5);
    expect(stateIndex(r, { food: 0, energy: 0, other: 1 })).toBe(10);
    expect(stateIndex(r, { food: 4, energy: 1, other: 4 })).toBe(49);
  });

  it('reads every index back to the readings it came from', () => {
    const r = report();
    for (let state = 0; state < 50; state += 1) {
      expect(stateIndex(r, readingOf(r, state))).toBe(state);
    }
  });

  it('puts a situation in words', () => {
    expect(situationText(report(), 2)).toBe('food left, hungry, nobody');
    expect(situationText(report(), 49)).toBe('food in reach, fed, other close');
  });
});

describe('preference', () => {
  it('names the action valued above every other, and by how much', () => {
    expect(preference([0.1, 0.5, 0.2, -1, 0])).toEqual({ action: 1, margin: 0.3 });
  });

  it('reports a shared best value as no preference', () => {
    expect(preference([0, 0, 0, 0, 0])).toEqual({ action: null, margin: 0 });
    expect(preference([0.4, 0.1, 0.4, 0, 0])).toEqual({ action: null, margin: 0 });
  });

  it('takes the smallest lead as a preference, as the engine does', () => {
    const { action, margin } = preference([0.01380001, 0.0138, 0, 0, 0]);
    expect(action).toBe(0);
    expect(margin).toBeGreaterThan(0);
    expect(margin).toBeLessThan(1e-7);
  });

  it('works below zero: the least bad action is still preferred', () => {
    const { action, margin } = preference([-0.5, -0.2, -0.9, -0.4, -0.3]);
    expect(action).toBe(1);
    expect(margin).toBeCloseTo(0.1);
  });

  it('has nothing to say about an empty row', () => {
    expect(preference([])).toEqual({ action: null, margin: 0 });
    expect(preference([0.3])).toEqual({ action: null, margin: 0 });
  });

  it('finds the scales of a table', () => {
    const table = [
      [0, 0, 0],
      [0.2, -0.7, 0.1],
      [0.5, 0.1, 0.1],
    ];
    expect(widestMargin(table)).toBeCloseTo(0.4);
    expect(largestValue(table)).toBeCloseTo(0.7);
    expect(widestMargin([])).toBe(0);
  });
});

describe('what experience changed', () => {
  it('marks the situations where the preferred action is no longer the inborn one', () => {
    const table = report().table.map((row) => [...row]);
    const inborn = report().table.map((row) => [...row]);
    inborn[3] = [0, 0, 0.2, 0, 0]; // born preferring to turn right
    table[3] = [0, 0, 0.2, 0.6, 0]; // now prefers to eat
    inborn[7] = [0.3, 0, 0, 0, 0];
    table[7] = [0.9, 0, 0, 0, 0]; // stronger, but the same preference
    table[9] = [0, 0.1, 0, 0, 0]; // a preference where there was none
    expect([...changedPreferences(report({ table, inborn }))].sort()).toEqual([3, 9]);
  });

  it('compares a blank learner with having no preference at all', () => {
    const table = report().table.map((row) => [...row]);
    table[4] = [0, 0, 0, 0.5, 0];
    const changed = changedPreferences(
      report({ kind: 'qlearning', inherits: false, inborn: null, table }),
    );
    expect([...changed]).toEqual([4]);
  });

  it('marks nothing for an organism that never learns', () => {
    const table = report().table.map((row) => [...row]);
    table[4] = [0, 0, 0, 0.5, 0];
    const fixed = report({ kind: 'instinct', learns: false, table, inborn: table });
    expect(changedPreferences(fixed).size).toBe(0);
  });
});

describe('the sentence on the latest action', () => {
  it('says when the action was the best-valued one', () => {
    const table = report().table.map((row) => [...row]);
    table[2] = [0, 0.4, 0, 0, 0];
    expect(choiceText(report({ table }))).toBe(
      'It took “turn left”, the action it values most here.',
    );
  });

  it('says when it was a random try, with the rate at its age', () => {
    expect(choiceText(report({ explored: true, choice: 4, epsilon: 0.043 }))).toBe(
      'It took “rest” as a random try (it tries at random 4.3% of the time at its age).',
    );
    expect(choiceText(report({ explored: true, epsilon: 0.3 }))).toContain('30% of the time');
  });

  it('says when nothing set the actions apart', () => {
    expect(choiceText(report())).toContain('the choice between the best ones was arbitrary');
  });
});
