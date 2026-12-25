import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { LearningReport } from '../../../types/api';
import { ValueTable } from './ValueTable';

const empty = () => Array.from({ length: 50 }, () => [0, 0, 0, 0, 0]);

/** A hybrid organism facing food on its left, hungry, alone (situation 2). */
function report(overrides: Partial<LearningReport> = {}): LearningReport {
  const inborn = empty();
  inborn[2] = [0.1, 0, 0.3, 0, 0]; // born preferring to turn right
  inborn[4] = [0, 0, 0, 0.2, 0]; // and to eat what it touches
  const table = inborn.map((row) => [...row]);
  table[2] = [0.1, 0.5, -0.25, 0, 0]; // experience: turn left, and turning right costs
  return {
    kind: 'hybrid',
    learns: true,
    inherits: true,
    food: ['no food', 'food ahead', 'food left', 'food right', 'food in reach'],
    energy: ['hungry', 'fed'],
    other: ['nobody', 'other ahead', 'other left', 'other right', 'other close'],
    actions: ['forward', 'turn left', 'turn right', 'eat', 'rest'],
    state: 2,
    situation: { food: 'food left', energy: 'hungry', other: 'nobody' },
    choice: 1,
    explored: false,
    epsilon: 0.05,
    reward: -0.0012,
    changed: 1,
    table,
    inborn,
    ...overrides,
  };
}

/** The situation the bars describe (the same words also head a row of the numbers table). */
function situation(): string {
  return screen.getByTestId('situation').textContent ?? '';
}

/** The value printed beside an action in the bars. */
function valueOf(action: string): string {
  const label = screen.getAllByText(action, { selector: 'span' })[0];
  const row = label?.closest('div');
  if (!row) throw new Error(`no row for ${action}`);
  return row.querySelector('.data')?.textContent ?? '';
}

describe('ValueTable', () => {
  it('shows the situation of the latest tick, the value of each action and the one taken', () => {
    render(<ValueTable learning={report()} />);
    expect(screen.getByText('Its situation now')).toBeInTheDocument();
    expect(situation()).toBe('food left, hungry, nobody');
    expect(valueOf('turn left')).toBe('+0.5000');
    expect(valueOf('turn right')).toBe('−0.2500');
    expect(valueOf('rest')).toBe('0.0000');
    const taken = screen.getByText('taken');
    expect(taken.parentElement).toHaveTextContent('turn left');
    expect(
      screen.getByText('It took “turn left”, the action it values most here.'),
    ).toBeInTheDocument();
    expect(screen.queryByText('random try')).not.toBeInTheDocument();
  });

  it('says so when the action was a random try', () => {
    render(<ValueTable learning={report({ explored: true, choice: 4 })} />);
    expect(screen.getByText('random try')).toBeInTheDocument();
    expect(screen.getByText(/as a random try/)).toBeInTheDocument();
  });

  it('reports the last reward and how much experience has changed', () => {
    render(<ValueTable learning={report()} />);
    expect(screen.getByText('Reward of its last tick').nextSibling).toHaveTextContent('−0.0012');
    expect(screen.getByText('Situations it has learned in').nextSibling).toHaveTextContent(
      '1 of 50',
    );
  });

  it('names the preferred action of every situation, and leaves the others empty', () => {
    render(<ValueTable learning={report()} />);
    expect(
      screen.getByRole('img', { name: 'food left, hungry, nobody: prefers turn left' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('img', { name: 'food in reach, hungry, nobody: prefers eat' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('img', { name: 'no food, fed, other close: no action stands out' }),
    ).toBeInTheDocument();
    expect(screen.getAllByRole('img', { name: /prefers/ })).toHaveLength(2);
    expect(screen.getAllByRole('img', { name: /no action stands out/ })).toHaveLength(48);
  });

  it('shows the table the organism was born with on request', () => {
    render(<ValueTable learning={report()} />);
    expect(screen.getByText(/An orange dot marks a preference/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'At birth' }));
    expect(screen.getByRole('button', { name: 'At birth' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(valueOf('turn left')).toBe('0.0000');
    expect(valueOf('turn right')).toBe('+0.3000');
    expect(
      screen.getByRole('img', { name: 'food left, hungry, nobody: prefers turn right' }),
    ).toBeInTheDocument();
    expect(screen.getByText(/The values it was born with/)).toBeInTheDocument();
    // The choice was made on the current table, so it is not shown against the inborn one.
    expect(screen.queryByText('taken')).not.toBeInTheDocument();
    expect(screen.queryByText(/An orange dot marks/)).not.toBeInTheDocument();
  });

  it('shows the values of the situation under the pointer, then the organism’s own again', () => {
    render(<ValueTable learning={report()} />);
    const cell = screen.getByRole('img', { name: 'food in reach, hungry, nobody: prefers eat' });
    fireEvent.pointerEnter(cell);
    expect(screen.getByText('Situation under the pointer')).toBeInTheDocument();
    expect(situation()).toBe('food in reach, hungry, nobody');
    expect(valueOf('eat')).toBe('+0.2000');
    expect(screen.queryByText('taken')).not.toBeInTheDocument();
    expect(screen.getByText(/in the situation under the pointer/)).toBeInTheDocument();
    fireEvent.pointerLeave(screen.getByRole('group', { name: /preferred action/ }));
    expect(screen.getByText('Its situation now')).toBeInTheDocument();
    expect(situation()).toBe('food left, hungry, nobody');
    expect(valueOf('turn left')).toBe('+0.5000');
  });

  it('offers no birth table and no reward for an organism that never learns', () => {
    const table = report().inborn ?? empty();
    render(
      <ValueTable
        learning={report({
          kind: 'instinct',
          learns: false,
          table,
          inborn: table,
          reward: null,
          changed: null,
          epsilon: 0,
          choice: 2,
        })}
      />,
    );
    expect(screen.getByText(/Nothing it experiences changes it/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'At birth' })).not.toBeInTheDocument();
    expect(screen.queryByText('Reward of its last tick')).not.toBeInTheDocument();
    expect(screen.queryByText(/An orange dot marks/)).not.toBeInTheDocument();
    expect(valueOf('turn right')).toBe('+0.3000');
  });

  it('shows a learner born with nothing as an empty map', () => {
    render(
      <ValueTable
        learning={report({ kind: 'qlearning', inherits: false, inborn: null, table: empty() })}
      />,
    );
    expect(screen.getByText(/Born with an empty table/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'At birth' })).not.toBeInTheDocument();
    expect(screen.getAllByRole('img', { name: /no action stands out/ })).toHaveLength(50);
    expect(screen.getByText(/the choice between the best ones was arbitrary/)).toBeInTheDocument();
  });

  it('gives every value as a number in a table', () => {
    render(<ValueTable learning={report()} />);
    const table = screen.getByRole('table');
    const groups = table.querySelectorAll('tbody');
    expect(groups).toHaveLength(50);
    const third = groups[2];
    if (!third) throw new Error('missing group');
    expect(third.querySelector('th')).toHaveTextContent('food left, hungry, nobody');
    expect([...third.querySelectorAll('td')].map((cell) => cell.textContent)).toEqual([
      '0.1000',
      '0.5000',
      '-0.2500',
      '0.0000',
      '0.0000',
    ]);
    expect(
      within(table)
        .getAllByRole('columnheader')
        .slice(0, 5)
        .map((cell) => cell.textContent),
    ).toEqual(['forward', 'left', 'right', 'eat', 'rest']);
  });
});
