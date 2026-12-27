import { render, screen } from '@testing-library/react';

import type { SpeciesNode, SpeciesTree } from '../../../types/api';
import { SpeciesPanel } from './SpeciesPanel';

/** jsdom lays nothing out, so the panel is told a width the way a browser would tell it. */
class Measured {
  constructor(private readonly report: ResizeObserverCallback) {}
  observe() {
    const entry = { contentRect: { width: 336, height: 0 } } as ResizeObserverEntry;
    this.report([entry], this as unknown as ResizeObserver);
  }
  disconnect() {}
  unobserve() {}
}

function species(id: number, name: string, parent: number | null, born: number): SpeciesNode {
  return {
    id,
    name,
    parent,
    born,
    extinct: null,
    peak: 40,
    population: 30,
    history: [
      [born, 10],
      [900, 30],
    ],
    traits: {},
  };
}

const TREE: SpeciesTree = {
  tick: 900,
  total: 3,
  living: 3,
  species: [
    species(1, 'Luminora tenuis', null, 0),
    species(2, 'Zephoxicrea profunda', 1, 860),
    species(3, 'Velophistra arida', 1, 880),
  ],
};

beforeEach(() => {
  vi.stubGlobal('ResizeObserver', Measured);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('SpeciesPanel', () => {
  it('names every species of the tree and says how many live', () => {
    render(<SpeciesPanel tree={TREE} highlighted={null} onHighlight={() => undefined} />);
    for (const node of TREE.species) {
      expect(
        screen.getByRole('button', { name: `${node.name}: 30 living, peak 40` }),
      ).toBeInTheDocument();
    }
    expect(screen.getByText(/that ever formed/)).toHaveTextContent('3 living of 3');
  });

  it('draws the line down to a later species under every name, never across one', () => {
    render(<SpeciesPanel tree={TREE} highlighted={null} onHighlight={() => undefined} />);
    const tree = screen.getByRole('group', { name: 'Tree of simulated species over time' });
    const lines = tree.querySelectorAll('g[aria-hidden] > path');
    expect(lines).toHaveLength(2);
    const firstName = tree.querySelector('text');
    expect(firstName).not.toBeNull();
    for (const line of lines) {
      expect(line.compareDocumentPosition(firstName as Element)).toBe(
        Node.DOCUMENT_POSITION_FOLLOWING,
      );
    }
  });

  it('dims the line of a species with the species when another is singled out', () => {
    render(<SpeciesPanel tree={TREE} highlighted={2} onHighlight={() => undefined} />);
    const tree = screen.getByRole('group', { name: 'Tree of simulated species over time' });
    const [second, third] = [...tree.querySelectorAll('g[aria-hidden] > path')];
    expect(Number(second?.getAttribute('stroke-opacity'))).toBeGreaterThan(
      Number(third?.getAttribute('stroke-opacity')),
    );
  });
});
