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

/** Three living organisms, listed out of birth order as a frame may list them. */
const FRAME = {
  tick: 5,
  organisms: {
    id: [40, 12, 77],
    x: [100, 200, 300],
    y: [100, 200, 300],
    heading: [0, 0, 0],
    size: [1, 1, 1],
    energy: [0.2, 0.5, 0.9],
    generation: [1, 0, 2],
    speed: [0, 0, 0],
    health: [1, 1, 1],
    species: [0, 0, 0],
    diet: [0, 0, 0],
    swift: [1, 1, 1],
  },
  food: { x: [], y: [] },
  climate: { light: 1, temperature: 0, growth: 1, season: null },
  events: [],
  waiting: [],
  world_version: 0,
  status: 'paused',
  rate: 0,
  births_at: [],
  deaths_at: [],
  new_events: [],
  metrics: {
    tick: 5,
    population: 3,
    food: 0,
    mean_energy: 0.5,
    mean_age: 5,
    mean_generation: 1,
    max_generation: 2,
    lineages: 3,
    gene_variance: 0,
    mean_pairwise_distance: 0,
    trait_means: {},
    births: 2,
    deaths: 0,
    deaths_by_cause: {},
    blocked_births: 0,
    hunters: 0,
    species: 1,
    immigrants: 0,
  },
};

function reportOf(id: number) {
  return {
    id,
    alive: true,
    born: 0,
    died: null,
    cause: null,
    generation: 0,
    parent: null,
    founder: id,
    children: 0,
    children_alive: 0,
    ancestors: [],
    species: 0,
    species_name: 'Luminora tenuis',
    body: null,
    genes: null,
    senses: null,
    action: null,
    network: null,
    learning: null,
  };
}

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

/** A backend that answers every request the page makes, with one world and no history. */
function stubBackend() {
  vi.stubGlobal('WebSocket', MockSocket);
  vi.stubGlobal(
    'fetch',
    vi.fn((input: string) => {
      const url = String(input);
      const organism = /\/organisms\/(\d+)$/.exec(url);
      const body = (() => {
        if (organism) return reportOf(Number(organism[1]));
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
}

/** Render the page against the stubbed backend and wait until its stream is open. */
async function openWorld() {
  stubBackend();
  renderPage();
  await screen.findByText('Which ways of life persist?');
  // The stream opens once the session exists, which is after the presets have arrived.
  await waitFor(() => expect(sockets[sockets.length - 1]?.onmessage).toBeTruthy());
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

  it('opens an organism from a button or the keyboard, without a click in the world', async () => {
    await openWorld();
    fireEvent.click(screen.getByRole('tab', { name: 'Organism' }));

    // Before the engine has sent a frame there is nothing to choose from.
    expect(screen.getByRole('button', { name: 'Earliest born' })).toBeDisabled();

    engineSays({ type: 'frame', data: FRAME });
    await waitFor(() => expect(screen.getByRole('button', { name: 'Most energy' })).toBeEnabled());
    fireEvent.click(screen.getByRole('button', { name: 'Most energy' }));
    expect(await screen.findByText('Organism 77')).toBeInTheDocument();

    // N goes on to the organism born next; after the last born it starts again at the first.
    fireEvent.keyDown(window, { key: 'n' });
    expect(await screen.findByText('Organism 12')).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'p' });
    expect(await screen.findByText('Organism 77')).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'p' });
    expect(await screen.findByText('Organism 40')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Latest generation' }));
    expect(await screen.findByText('Organism 77')).toBeInTheDocument();
  });

  it('keeps the tick and the measured speed apart, so they are not read as one number', async () => {
    await openWorld();
    engineSays({ type: 'frame', data: { ...FRAME, tick: 1, status: 'running', rate: 600 } });
    // As one run of text this read "tick 1600 ticks/s measured".
    const tick = await screen.findByText('tick 1');
    expect(tick.textContent).toBe('tick 1');
    expect(screen.getByText('600 ticks/s measured').textContent).toBe('600 ticks/s measured');

    // A paused world reports no speed.
    engineSays({ type: 'frame', data: { ...FRAME, tick: 2, status: 'paused', rate: 0 } });
    expect((await screen.findByText('tick 2')).textContent).toBe('tick 2');
    expect(screen.queryByText(/ticks\/s measured/)).not.toBeInTheDocument();
  });

  it('says that an event asked of a paused world waits for the next tick', async () => {
    await openWorld();
    engineSays({ type: 'frame', data: { ...FRAME, waiting: ['drought'] } });
    expect(await screen.findByText('Drought, starts with the next tick')).toBeInTheDocument();
    expect(screen.queryByText(/ticks left/)).not.toBeInTheDocument();

    // One tick later it has begun, and the header counts it down.
    const begun = { kind: 'drought', strength: 0.9, ends: 606 };
    engineSays({ type: 'frame', data: { ...FRAME, tick: 6, events: [begun] } });
    expect(await screen.findByText('Drought, 600 ticks left')).toBeInTheDocument();
    expect(screen.queryByText(/starts with the next tick/)).not.toBeInTheDocument();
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
    expect(screen.getByRole('link', { name: 'Experiments' })).toHaveAttribute(
      'href',
      '/experiments',
    );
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

  it('describes the flat map, and not the 3D controls, where 3D graphics are missing', async () => {
    // jsdom has no WebGL, as some browsers do not: the flat map stands in for the scene.
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
    vi.stubGlobal('WebSocket', MockSocket);
    renderPage();
    await screen.findByRole('img', { name: 'Live flat map of the simulated world' });
    fireEvent.keyDown(window, { key: '?' });
    expect(screen.getByText(/drawn as a flat map/)).toBeInTheDocument();
    expect(screen.queryByText(/Drag to orbit/)).not.toBeInTheDocument();
    expect(screen.queryByText(/The sea and the sky are scenery/)).not.toBeInTheDocument();
  });
});
