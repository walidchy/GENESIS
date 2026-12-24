import { render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { SimulationPage } from './SimulationPage';

const PRESETS = [{ slug: 'first-life', title: 'First life', question: 'Does it stabilise?' }];
const SUMMARY = {
  id: 'abc123',
  name: 'First life',
  status: 'paused',
  speed: 30,
  tick: 0,
  population: 120,
  births: 0,
  deaths: 0,
  max_generation: 0,
  controller: 'rule',
};
const WORLD = {
  width: 1000,
  height: 1000,
  boundary: 'closed',
  cell: 20,
  biome_palette: ['#6f9e4c'],
  biome_names: ['grassland'],
  biomes: [[0]],
  obstacles: [],
  food_colour: '#9be08a',
};

class MockSocket {
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  close() {}
}

function renderPage() {
  const router = createMemoryRouter([{ path: '/', element: <SimulationPage /> }], {
    initialEntries: ['/'],
  });
  return render(<RouterProvider router={router} />);
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('SimulationPage', () => {
  it('shows an error when the backend is offline', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
    vi.stubGlobal('WebSocket', MockSocket);
    renderPage();
    expect(await screen.findByText(/not reachable|could not load/i)).toBeInTheDocument();
    // Controls still render so the layout is usable once the backend returns.
    expect(screen.getByRole('button', { name: 'Play' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Step' })).toBeInTheDocument();
  });

  it('loads a session and its preset question when online', async () => {
    vi.stubGlobal('WebSocket', MockSocket);
    vi.stubGlobal(
      'fetch',
      vi.fn((input: string, init?: RequestInit) => {
        const url = String(input);
        const body = (() => {
          if (url.endsWith('/presets')) return PRESETS;
          if (url.endsWith('/world')) return WORLD;
          if (url.endsWith('/sessions') && init?.method === 'POST') return SUMMARY;
          return SUMMARY;
        })();
        return Promise.resolve(
          new Response(JSON.stringify(body), {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      }),
    );
    renderPage();
    expect(await screen.findByText('Does it stabilise?')).toBeInTheDocument();
    expect(await screen.findByRole('option', { name: 'First life' })).toBeInTheDocument();
  });
});
