/**
 * The experiment form as plain data, and its translation into the spec the server validates.
 *
 * The form builds a single-factor design: one parameter takes a different value in each
 * condition and everything else is held equal, so a difference in the outcome can be attributed
 * to that parameter.
 */
import type {
  ExperimentResult,
  ExperimentSpec,
  Outcome,
  Parameter,
  ParameterValue,
} from '../../types/experiments';

export const MAX_TOTAL_TICKS = 6_000_000;
export const MAX_CONDITIONS = 8;
export const MAX_SEEDS = 64;

/** Fixed order; validated for colour-blind separation and contrast on the abyss-850 surface. */
export const CONDITION_COLORS = [
  '#1fa99b',
  '#e0703a',
  '#8b7cf6',
  '#b8901a',
  '#4c8fd6',
  '#d0619f',
  '#62a646',
  '#a8623c',
] as const;

export function conditionColor(index: number): string {
  return CONDITION_COLORS[index % CONDITION_COLORS.length] ?? CONDITION_COLORS[0];
}

export interface Draft {
  name: string;
  question: string;
  hypothesis: string;
  preset: string;
  factor: string; // dotted path of the parameter that differs between conditions
  levels: string[]; // one raw input per condition
  control: number | null; // index of the control condition, if the design has one
  replicates: number;
  firstSeed: number;
  ticks: number;
  primaryOutcome: string;
}

export const EMPTY_DRAFT: Draft = {
  name: '',
  question: '',
  hypothesis: '',
  preset: 'first-life',
  factor: 'resources.regen_rate',
  levels: ['', ''],
  control: null,
  replicates: 8,
  firstSeed: 1,
  ticks: 2000,
  primaryOutcome: 'mean_population',
};

/** `organisms.reproduction.gene_mutation_rate` → `gene mutation rate`. */
export function parameterName(path: string): string {
  return (path.split('.').pop() ?? path).replace(/_/g, ' ');
}

/** Read one level as the parameter's own type, or explain why it is not acceptable. */
export function parseLevel(
  raw: string,
  parameter: Parameter,
): { value: ParameterValue } | { error: string } {
  const text = raw.trim();
  if (text === '') return { error: 'Enter a value.' };
  if (parameter.kind === 'boolean') {
    if (text === 'true' || text === 'false') return { value: text === 'true' };
    return { error: 'Choose true or false.' };
  }
  if (parameter.kind === 'choice') {
    if (parameter.choices?.includes(text)) return { value: text };
    return { error: `Choose one of: ${(parameter.choices ?? []).join(', ')}.` };
  }
  const value = Number(text);
  if (!Number.isFinite(value)) return { error: 'Enter a number.' };
  if (parameter.kind === 'integer' && !Number.isInteger(value))
    return { error: 'Enter a whole number.' };
  if (parameter.minimum !== null && value < parameter.minimum)
    return { error: `At least ${parameter.minimum}.` };
  if (parameter.maximum !== null && value > parameter.maximum)
    return { error: `At most ${parameter.maximum}.` };
  return { value };
}

export interface DraftCheck {
  spec: ExperimentSpec | null;
  /** One message per level input, `null` where the level is fine. */
  levelErrors: (string | null)[];
  /** Problems with the design as a whole. */
  problems: string[];
  /** Which of the three numbers of the design a problem is about. */
  invalid: Record<'replicates' | 'firstSeed' | 'ticks', boolean>;
  runs: number;
  totalTicks: number;
}

export function checkDraft(draft: Draft, parameter: Parameter | undefined): DraftCheck {
  const problems: string[] = [];
  const runs = draft.levels.length * draft.replicates;
  const totalTicks = runs * draft.ticks;
  const parsed = draft.levels.map((raw) =>
    parameter ? parseLevel(raw, parameter) : { error: 'Choose a parameter first.' },
  );
  const levelErrors = parsed.map((level) => ('error' in level ? level.error : null));
  const values = parsed.flatMap((level) => ('value' in level ? [level.value] : []));
  if (values.length === parsed.length) {
    values.forEach((value, i) => {
      if (values.indexOf(value) !== i) levelErrors[i] = 'This value is already a condition.';
    });
  }
  if (draft.name.trim() === '') problems.push('Give the experiment a name.');
  if (draft.question.trim() === '') problems.push('State the question the experiment asks.');
  if (draft.levels.length < 2) problems.push('Compare at least two conditions.');
  const invalid = {
    replicates:
      !Number.isInteger(draft.replicates) || draft.replicates < 2 || draft.replicates > MAX_SEEDS,
    ticks: !Number.isInteger(draft.ticks) || draft.ticks < 10 || draft.ticks > 100_000,
    firstSeed: !Number.isInteger(draft.firstSeed) || draft.firstSeed < 0,
  };
  if (invalid.replicates) problems.push(`Use between 2 and ${MAX_SEEDS} seeds per condition.`);
  if (invalid.ticks) problems.push('A run lasts between 10 and 100,000 ticks.');
  if (invalid.firstSeed) problems.push('The first seed is a whole number from 0.');
  if (totalTicks > MAX_TOTAL_TICKS)
    problems.push(
      `${totalTicks.toLocaleString('en')} ticks in total is over the limit of ` +
        `${MAX_TOTAL_TICKS.toLocaleString('en')}: use fewer seeds or shorter runs.`,
    );
  const valid = problems.length === 0 && levelErrors.every((error) => error === null);
  if (!valid || !parameter) {
    return { spec: null, levelErrors, problems, invalid, runs, totalTicks };
  }
  const name = parameterName(parameter.path);
  return {
    levelErrors,
    problems,
    invalid,
    runs,
    totalTicks,
    spec: {
      name: draft.name.trim(),
      question: draft.question.trim(),
      hypothesis: draft.hypothesis.trim(),
      preset: draft.preset || null,
      base: {},
      conditions: values.map((value) => ({
        label: `${name} ${String(value)}`,
        overrides: { [parameter.path]: value },
      })),
      control:
        draft.control !== null && draft.control < values.length
          ? `${name} ${String(values[draft.control])}`
          : null,
      seeds: Array.from({ length: draft.replicates }, (_, i) => draft.firstSeed + i),
      ticks: draft.ticks,
      primary_outcome: draft.primaryOutcome,
    },
  };
}

/** A design file (the CLI's format) is accepted as is; the server validates the details. */
export function readSpecFile(text: string): ExperimentSpec {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error('The file is not valid JSON.');
  }
  const spec = data as Partial<ExperimentSpec> | null;
  if (
    !spec ||
    typeof spec !== 'object' ||
    typeof spec.name !== 'string' ||
    !Array.isArray(spec.conditions) ||
    !Array.isArray(spec.seeds) ||
    typeof spec.ticks !== 'number'
  ) {
    throw new Error(
      'The file is not an experiment design: name, conditions, seeds and ticks are required.',
    );
  }
  return spec as ExperimentSpec;
}

/**
 * The outcomes a finished result holds, in its own words.
 *
 * A stored result keeps the label, unit and description its engine gave to each outcome. A later
 * engine may measure more, or give a name another meaning, so a result is read with its own
 * vocabulary and never with today's list.
 */
export function measuredOutcomes(result: Pick<ExperimentResult, 'outcomes'>): Outcome[] {
  return Object.entries(result.outcomes).map(([key, described]) => ({ key, ...described }));
}

export function formatValue(value: number): string {
  if (!Number.isFinite(value)) return '–';
  const size = Math.abs(value);
  if (size !== 0 && (size < 0.001 || size >= 1e6)) return value.toExponential(2);
  return value.toLocaleString('en', { maximumSignificantDigits: 4 });
}

export function formatP(p: number): string {
  return p < 0.001 ? 'p < 0.001' : `p = ${p.toFixed(3)}`;
}

/** Estimated share of runs alive just after `tick`: 1 before the first extinction. */
export function survivalAt(curve: { time: number[]; survival: number[] }, tick: number): number {
  let share = 1;
  for (let i = 0; i < curve.time.length && curve.time[i]! <= tick; i += 1) {
    share = curve.survival[i]!;
  }
  return share;
}
