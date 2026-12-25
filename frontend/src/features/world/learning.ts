/**
 * Reading a table of action values: which situation a cell stands for, and what the table
 * prefers there. These are plain derivations of the numbers the engine reports, which arrive
 * unrounded, so "valued most" means here exactly what it means to the engine. A tie is
 * reported as "no preference", never broken for display.
 */
import type { LearningReport } from '../../types/api';

export interface Reading {
  food: number;
  energy: number;
  other: number;
}

/** The index of a situation in the table: food first, then energy, then the other organism. */
export function stateIndex(report: LearningReport, reading: Reading): number {
  const foods = report.food.length;
  return reading.food + foods * reading.energy + foods * report.energy.length * reading.other;
}

/** The three readings behind a state index. */
export function readingOf(report: LearningReport, state: number): Reading {
  const foods = report.food.length;
  const rest = Math.floor(state / foods);
  return {
    food: state % foods,
    energy: rest % report.energy.length,
    other: Math.floor(rest / report.energy.length),
  };
}

/** "food left, hungry, nobody". */
export function situationText(report: LearningReport, state: number): string {
  const reading = readingOf(report, state);
  return [
    report.food[reading.food],
    report.energy[reading.energy],
    report.other[reading.other],
  ].join(', ');
}

export interface Preference {
  /** The action valued above every other, or null when the best value is shared. */
  action: number | null;
  /** How far the best value stands above the next one (0 for a tie). */
  margin: number;
}

/** What a row of action values prefers. Complexity: O(actions). */
export function preference(values: readonly number[]): Preference {
  let best = -Infinity;
  let second = -Infinity;
  let action = -1;
  values.forEach((value, index) => {
    if (value > best) {
      second = best;
      best = value;
      action = index;
    } else if (value > second) {
      second = value;
    }
  });
  const margin = best - second;
  if (action < 0 || !Number.isFinite(margin) || margin <= 0) return { action: null, margin: 0 };
  return { action, margin };
}

/** The largest margin of a table, for scaling the strength of every preference to it. */
export function widestMargin(table: readonly (readonly number[])[]): number {
  return table.reduce((widest, row) => Math.max(widest, preference(row).margin), 0);
}

/** The largest absolute value of a table. */
export function largestValue(table: readonly (readonly number[])[]): number {
  return table.reduce(
    (largest, row) => row.reduce((m, value) => Math.max(m, Math.abs(value)), largest),
    0,
  );
}

/** Situations where what the organism prefers now is not what it preferred at birth. */
export function changedPreferences(report: LearningReport): Set<number> {
  const changed = new Set<number>();
  if (!report.learns) return changed;
  report.table.forEach((row, state) => {
    const before = report.inborn ? preference(report.inborn[state] ?? []).action : null;
    if (preference(row).action !== before) changed.add(state);
  });
  return changed;
}

/** A sentence on the action of the latest tick and why it was taken. */
export function choiceText(report: LearningReport): string {
  const name = report.actions[report.choice] ?? 'an action';
  if (report.explored) {
    return `It took “${name}” as a random try (it tries at random ${percent(report.epsilon)} of the time at its age).`;
  }
  const row = report.table[report.state] ?? [];
  if (preference(row).action === null) {
    return `It took “${name}”. No action is valued above the others here, so the choice between the best ones was arbitrary.`;
  }
  return `It took “${name}”, the action it values most here.`;
}

function percent(share: number): string {
  const value = share * 100;
  return `${value >= 10 ? Math.round(value) : value.toFixed(1)}%`;
}
