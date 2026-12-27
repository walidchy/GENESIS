import { describe, expect, it } from 'vitest';

import type { Parameter } from '../../types/experiments';
import {
  checkDraft,
  CONDITION_COLORS,
  conditionColor,
  EMPTY_DRAFT,
  formatP,
  formatValue,
  measuredOutcomes,
  parameterName,
  parseLevel,
  readSpecFile,
  survivalAt,
  type Draft,
} from './design';

const RATE: Parameter = {
  path: 'organisms.reproduction.gene_mutation_rate',
  group: 'organisms',
  kind: 'number',
  value: 0.12,
  minimum: 0,
  maximum: 1,
  choices: null,
  description: 'Probability each trait gene mutates when inherited.',
};
const COUNT: Parameter = { ...RATE, path: 'resources.max_food', kind: 'integer', maximum: 50000 };
const FLAG: Parameter = { ...RATE, path: 'predation.enabled', kind: 'boolean', value: false };
const EDGE: Parameter = {
  ...RATE,
  path: 'world.boundary',
  kind: 'choice',
  value: 'closed',
  choices: ['closed', 'wrap'],
};

const draft = (changes: Partial<Draft> = {}): Draft => ({
  ...EMPTY_DRAFT,
  name: 'Mutation rate',
  question: 'Does a higher mutation rate help?',
  factor: RATE.path,
  levels: ['0.02', '0.12', '0.5'],
  replicates: 4,
  firstSeed: 10,
  ticks: 500,
  ...changes,
});

describe('parseLevel', () => {
  it('reads a level as the type of its parameter', () => {
    expect(parseLevel(' 0.25 ', RATE)).toEqual({ value: 0.25 });
    expect(parseLevel('300', COUNT)).toEqual({ value: 300 });
    expect(parseLevel('true', FLAG)).toEqual({ value: true });
    expect(parseLevel('wrap', EDGE)).toEqual({ value: 'wrap' });
  });

  it('explains what is wrong with a level', () => {
    expect(parseLevel('', RATE)).toEqual({ error: 'Enter a value.' });
    expect(parseLevel('fast', RATE)).toEqual({ error: 'Enter a number.' });
    expect(parseLevel('1.5', RATE)).toEqual({ error: 'At most 1.' });
    expect(parseLevel('-0.1', RATE)).toEqual({ error: 'At least 0.' });
    expect(parseLevel('2.5', COUNT)).toEqual({ error: 'Enter a whole number.' });
    expect(parseLevel('yes', FLAG)).toEqual({ error: 'Choose true or false.' });
    expect(parseLevel('torus', EDGE)).toEqual({ error: 'Choose one of: closed, wrap.' });
  });
});

describe('checkDraft', () => {
  it('turns a valid form into a single-factor design', () => {
    const check = checkDraft(draft(), RATE);
    expect(check.problems).toEqual([]);
    expect(check.runs).toBe(12);
    expect(check.totalTicks).toBe(6000);
    expect(check.spec).toMatchObject({
      name: 'Mutation rate',
      preset: 'first-life',
      seeds: [10, 11, 12, 13],
      ticks: 500,
      primary_outcome: 'mean_population',
    });
    expect(check.spec?.conditions).toEqual([
      { label: 'gene mutation rate 0.02', overrides: { [RATE.path]: 0.02 } },
      { label: 'gene mutation rate 0.12', overrides: { [RATE.path]: 0.12 } },
      { label: 'gene mutation rate 0.5', overrides: { [RATE.path]: 0.5 } },
    ]);
  });

  it('marks the level that is wrong and builds no design', () => {
    const check = checkDraft(draft({ levels: ['0.02', 'x', '0.5'] }), RATE);
    expect(check.spec).toBeNull();
    expect(check.levelErrors).toEqual([null, 'Enter a number.', null]);
  });

  it('refuses the same value twice: it would be one condition, not two', () => {
    const check = checkDraft(draft({ levels: ['0.1', '0.10'] }), RATE);
    expect(check.levelErrors).toEqual([null, 'This value is already a condition.']);
    expect(check.spec).toBeNull();
  });

  it('lists every problem with the design as a whole', () => {
    const check = checkDraft(
      draft({ name: ' ', question: '', levels: ['0.1'], replicates: 1, ticks: 5 }),
      RATE,
    );
    expect(check.problems).toEqual([
      'Give the experiment a name.',
      'State the question the experiment asks.',
      'Compare at least two conditions.',
      'Use between 2 and 64 seeds per condition.',
      'A run lasts between 10 and 100,000 ticks.',
    ]);
    expect(check.invalid).toEqual({ replicates: true, ticks: true, firstSeed: false });
  });

  it('keeps the whole design under the tick budget', () => {
    const check = checkDraft(draft({ replicates: 64, ticks: 100_000 }), RATE);
    expect(check.problems[0]).toMatch(/19,200,000 ticks in total is over the limit of 6,000,000/);
    expect(checkDraft(draft(), undefined).spec).toBeNull();
  });
});

describe('helpers', () => {
  it('names parameters, formats numbers and cycles colours in a fixed order', () => {
    expect(parameterName('organisms.reproduction.gene_mutation_rate')).toBe('gene mutation rate');
    expect(formatValue(1234.5678)).toBe('1,235');
    expect(formatValue(0.012345)).toBe('0.01235');
    expect(formatValue(0.00001234)).toBe('1.23e-5');
    expect(formatValue(Number.NaN)).toBe('–');
    expect(formatP(0.0004)).toBe('p < 0.001');
    expect(formatP(0.0312)).toBe('p = 0.031');
    expect(conditionColor(0)).toBe(CONDITION_COLORS[0]);
    expect(conditionColor(9)).toBe(CONDITION_COLORS[1]);
    expect(new Set(CONDITION_COLORS).size).toBe(8);
  });

  it('accepts a design file and rejects anything else', () => {
    const spec = { name: 'x', conditions: [{ label: 'a' }], seeds: [1], ticks: 100 };
    expect(readSpecFile(JSON.stringify(spec))).toEqual(spec);
    expect(() => readSpecFile('{nope')).toThrow('not valid JSON');
    expect(() => readSpecFile('{"name": "x"}')).toThrow('not an experiment design');
    expect(() => readSpecFile('null')).toThrow('not an experiment design');
  });

  it('names the control condition by its label', () => {
    const parameter = {
      path: 'resources.regen_rate',
      group: 'resources',
      kind: 'number' as const,
      value: 3,
      minimum: 0,
      maximum: 500,
      choices: null,
      description: '',
    };
    const draft: Draft = {
      ...EMPTY_DRAFT,
      name: 'Food',
      question: 'More food?',
      levels: ['1', '3', '6'],
      control: 1,
    };
    expect(checkDraft(draft, parameter).spec?.control).toBe('regen rate 3');
    expect(checkDraft({ ...draft, control: null }, parameter).spec?.control).toBeNull();
    // a control that points past the last condition (a level was removed) is dropped
    expect(
      checkDraft({ ...draft, levels: ['1', '3'], control: 2 }, parameter).spec?.control,
    ).toBeNull();
  });

  it('reads a result with the outcomes that result holds, in its own words', () => {
    const population = { label: 'Mean population', unit: 'organisms', description: 'Average.' };
    const lifespan = { label: 'Mean lifespan', unit: 'ticks', description: 'Mean age at death.' };
    expect(
      measuredOutcomes({ outcomes: { mean_population: population, mean_lifespan: lifespan } }),
    ).toEqual([
      { key: 'mean_population', ...population },
      { key: 'mean_lifespan', ...lifespan },
    ]);
    expect(measuredOutcomes({ outcomes: {} })).toEqual([]);
  });

  it('reads a survival curve as steps', () => {
    const curve = { time: [40, 70], survival: [2 / 3, 1 / 3] };
    expect(survivalAt(curve, 0)).toBe(1);
    expect(survivalAt(curve, 39.9)).toBe(1);
    expect(survivalAt(curve, 40)).toBeCloseTo(2 / 3);
    expect(survivalAt(curve, 69)).toBeCloseTo(2 / 3);
    expect(survivalAt(curve, 500)).toBeCloseTo(1 / 3);
    expect(survivalAt({ time: [], survival: [] }, 500)).toBe(1);
  });
});
