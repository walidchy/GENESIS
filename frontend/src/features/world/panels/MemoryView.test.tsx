import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { MemoryPlace, MemoryReport } from '../../../types/api';
import { MemoryView } from './MemoryView';

function place(overrides: Partial<MemoryPlace>): MemoryPlace {
  return {
    slot: 0,
    kind: 'food',
    x: 0,
    y: 0,
    strength: 1,
    formed: 0,
    age: 0,
    dx: 0,
    dy: 0,
    distance: 0,
    ...overrides,
  };
}

function memory(places: MemoryPlace[], overrides: Partial<MemoryReport> = {}): MemoryReport {
  return { slots: 4, radius: 30, remembers: true, places, ...overrides };
}

const TWO = memory([
  place({ slot: 2, strength: 0.82, age: 210, dx: 64, dy: 0, distance: 64 }),
  place({ slot: 0, kind: 'danger', strength: 0.31, age: 1890, dx: 0, dy: -120, distance: 120 }),
]);

describe('MemoryView', () => {
  it('lists every stored place with what happened, how far, how long ago and how strongly', () => {
    render(<MemoryView memory={TWO} sight={60} heading={0} />);
    expect(screen.getByText(/^2 of 4 slots in use\./)).toBeInTheDocument();
    const rows = within(
      screen.getByRole('list', { name: 'Remembered places, strongest first' }),
    ).getAllByRole('listitem');
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent('Ate here');
    expect(rows[0]).toHaveTextContent('64 u away, 210 ticks ago');
    expect(rows[0]).toHaveTextContent('0.82');
    expect(rows[1]).toHaveTextContent('Lost health here');
    expect(rows[1]).toHaveTextContent('120 u away, 1,890 ticks ago');
    expect(rows[1]).toHaveTextContent('0.31');
  });

  it('draws the same places on a map around the organism', () => {
    const { container } = render(<MemoryView memory={TWO} sight={60} heading={0} />);
    const map = screen.getByRole('img', { name: /Map of the 2 places it remembers/ });
    // One titled mark per place, each saying what the list says.
    const titles = [...map.querySelectorAll('title')].map((title) => title.textContent);
    expect(titles).toEqual([
      'It ate here 210 ticks ago, 64 u away. Strength 0.82.',
      'It lost health here 1,890 ticks ago, 120 u away. Strength 0.31.',
    ]);
    // The food place lies outside its own radius, so the memory sense has a bearing to show.
    expect(map.querySelectorAll('line')).toHaveLength(1);
    expect(screen.getByText('where its food memory points')).toBeInTheDocument();
    expect(container.querySelectorAll('svg[role="img"] g')).toHaveLength(2);
  });

  it('shows no bearing while the organism is at its strongest food place', () => {
    const here = memory([place({ strength: 0.9, dx: 5, dy: 5, distance: 7.1 })]);
    render(<MemoryView memory={here} sight={60} heading={1} />);
    const map = screen.getByRole('img', { name: /Map of the 1 place it remembers/ });
    expect(map.querySelectorAll('line')).toHaveLength(0);
    expect(screen.queryByText('where its food memory points')).not.toBeInTheDocument();
  });

  it('turns the organism on the map to the way it faces', () => {
    render(<MemoryView memory={TWO} sight={60} heading={Math.PI / 2} />);
    const body = screen.getByRole('img').querySelector('path[transform]');
    expect(body?.getAttribute('transform')).toBe('rotate(90 110 110)');
  });

  it('links a place on the map with its line in the list', () => {
    render(<MemoryView memory={TWO} sight={60} heading={0} />);
    const [first] = within(screen.getByRole('list', { name: /Remembered places/ })).getAllByRole(
      'listitem',
    );
    const mark = screen.getByRole('img').querySelector('g');
    if (!first || !mark) throw new Error('nothing drawn');
    expect(first.className).not.toContain('bg-abyss-600/60');
    fireEvent.pointerEnter(mark);
    expect(first.className).toContain('bg-abyss-600/60');
    fireEvent.pointerLeave(mark);
    expect(first.className).not.toContain('bg-abyss-600/60');
  });

  it('says so when nothing is stored yet, and that nothing was inherited', () => {
    render(<MemoryView memory={memory([])} sight={60} heading={0} />);
    expect(screen.getByText(/0 of 4 slots in use/)).toBeInTheDocument();
    expect(screen.getByText(/starts with empty slots/)).toBeInTheDocument();
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
  });

  it('says so when the organism belongs to the line founded without memory', () => {
    render(<MemoryView memory={memory([], { remembers: false })} sight={60} heading={0} />);
    expect(screen.getByText(/founded without memory/)).toBeInTheDocument();
    expect(screen.queryByText(/slots in use/)).not.toBeInTheDocument();
  });
});
