import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { SimulationPage } from './SimulationPage';

const PRESETS = [
  { slug: 'living-planet', title: 'Living planet', question: 'Which ways of life persist?' },
];
const SUMMARY = {
  id: 'abc123',
  name: 'Living planet',
  status: 'paused',
  speed: 30,
  tick: 0,
  population: 120,
  births: 0,
  deaths: 0,
  max_generation: 0,
  controller: 'rule',
  rate: 0,
  predation: false,
  parent: null,
  branch_tick: null,
};
const WORLD = {
  width: 1000,
  height: 1000,
  boundary: 'closed',
  cell: 20,
  biome_palette: ['#6f9e4c'],
  biome_names: ['grassland'],
  biomes: [[0]],
  relief: [[0.5]],
  version: 0,
  obstacles: [],
  food_colour: '#9be08a',
};

const TIMELINE = {
  tick: 0,
  origin: 0,
  keyframes: [0],
  parent: null,
  branch_tick: null,
  series: { tick: [0], population: [120], hunters: [0] },
  events: [],
};

/** The sockets the page opened, newest last, so a test can speak as the engine. */
const sockets: MockSocket[] = [];

class MockSocket {
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  constructor() {
    sockets.push(this);
  }
  close() {}
}

function engineSays(message: object) {
  const socket = sockets[sockets.length - 1];
  act(() => socket?.onmessage?.({ data: JSON.stringify(message) } as MessageEvent<string>));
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
  sockets.length = 0;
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
          if (url.includes('/timeline')) return TIMELINE;
          if (url.endsWith('/species')) return { tick: 0, total: 0, living: 0, species: [] };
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
    expect(await screen.findByText('Which ways of life persist?')).toBeInTheDocument();
    expect(await screen.findByRole('option', { name: 'Living planet' })).toBeInTheDocument();
  });

  it('offers the memory colouring and the memory figures only in a world with memory', async () => {
    vi.stubGlobal('WebSocket', MockSocket);
    vi.stubGlobal(
      'fetch',
      vi.fn((input: string) => {
        const url = String(input);
        const body = (() => {
          if (url.endsWith('/presets')) return PRESETS;
          if (url.includes('/timeline')) return TIMELINE;
          if (url.endsWith('/species')) return { tick: 0, total: 0, living: 0, species: [] };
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
    await screen.findByText('Which ways of life persist?');
    // The stream opens once the session exists, which is after the presets have arrived.
    await waitFor(() => expect(sockets[sockets.length - 1]?.onmessage).toBeTruthy());
    const colour = screen.getByRole('combobox', { name: 'Colour' });

    engineSays({ type: 'world', data: { ...WORLD, memory: null } });
    expect(within(colour).queryByRole('option', { name: 'Memory' })).not.toBeInTheDocument();
    expect(screen.queryByText('Places held')).not.toBeInTheDocument();

    engineSays({ type: 'world', data: { ...WORLD, memory: { slots: 4, radius: 30, share: 0.5 } } });
    expect(within(colour).getByRole('option', { name: 'Memory' })).toBeInTheDocument();
    expect(screen.getByText('Places held')).toBeInTheDocument();
    expect(screen.getByText('Remembering line')).toBeInTheDocument();
    fireEvent.change(colour, { target: { value: 'memory' } });
    expect(screen.getByText('line founded without memory')).toBeInTheDocument();

    // Every founder remembers: there is no second line to tell apart or to follow.
    engineSays({ type: 'world', data: { ...WORLD, memory: { slots: 4, radius: 30, share: 1 } } });
    expect(screen.queryByText('line founded without memory')).not.toBeInTheDocument();
    expect(screen.queryByText('Remembering line')).not.toBeInTheDocument();
    expect(screen.getByText('Places held')).toBeInTheDocument();

    // Back in a world without memory the colouring falls back to species.
    engineSays({ type: 'world', data: { ...WORLD, memory: null } });
    expect(colour).toHaveValue('species');
  });

  it('offers every instrument of the laboratory by name', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
    vi.stubGlobal('WebSocket', MockSocket);
    renderPage();
    await screen.findByRole('alert');
    for (const tab of ['World', 'Tree of life', 'Organism']) {
      expect(screen.getByRole('tab', { name: tab })).toBeInTheDocument();
    }
    const tools = within(screen.getByRole('group', { name: 'Disturb the world' }));
    expect(tools.getAllByRole('button').length).toBeGreaterThanOrEqual(5);
    expect(screen.getByRole('combobox', { name: 'Speed' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Reset the camera' })).toBeInTheDocument();
  });

  it('opens the shortcut list from the keyboard and closes it with Escape', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
    vi.stubGlobal('WebSocket', MockSocket);
    renderPage();
    await screen.findByRole('alert');
    expect(screen.queryByText('play or pause')).not.toBeInTheDocument();
    fireEvent.keyDown(window, { key: '?' });
    expect(screen.getByText('play or pause')).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByText('play or pause')).not.toBeInTheDocument();
  });
});
