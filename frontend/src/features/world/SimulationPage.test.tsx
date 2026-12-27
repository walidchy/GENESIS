import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  asked,
  engineSays,
  FRAME,
  MockSocket,
  PRESETS,
  sockets,
  stubBackend,
  SUMMARY,
  TIMELINE,
  WORLD,
} from '../../test/engine';
import { SimulationPage } from './SimulationPage';

/** Render the page against the stubbed backend and wait until its stream is open. */
async function openWorld() {
  stubBackend();
  renderPage();
  await screen.findByText('Which ways of life persist?');
  // The stream opens once the session exists, which is after the presets have arrived.
  await waitFor(() => expect(sockets[sockets.length - 1]?.onmessage).toBeTruthy());
}

/** `state` is what the router carries to the page, as a link from another page would. */
function renderPage(state?: unknown) {
  const router = createMemoryRouter([{ path: '/', element: <SimulationPage /> }], {
    initialEntries: [{ pathname: '/', state }],
  });
  return render(<RouterProvider router={router} />);
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  sockets.length = 0;
});

describe('SimulationPage', () => {
  it('says that the engine is not running, and shows no instruments it could not fill', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
    vi.stubGlobal('WebSocket', MockSocket);
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent(/the engine does not answer/);
    expect(screen.getByRole('heading', { name: 'The engine is not running.' })).toBeInTheDocument();
    // The page used to keep its controls, which did nothing, over figures that were all zero.
    expect(screen.queryByRole('button', { name: 'Play' })).toBeNull();
    expect(screen.queryByText('Population')).toBeNull();
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Back to the home page' })).toHaveAttribute(
      'href',
      '/',
    );
  });

  it('carries on with the world the home page hands it', async () => {
    stubBackend();
    renderPage({ world: { id: 'abc123', preset: 'living-planet' } });
    await waitFor(() => expect(sockets[sockets.length - 1]?.url).toContain('/sessions/abc123/'));
    expect(asked()).toContain('POST /api/v1/sessions/abc123/keep');
    // No second world is started beside the one that came along.
    expect(asked().filter((call) => call.startsWith('POST /api/v1/sessions {'))).toEqual([]);
  });

  it('opens a new world when the one it was handed is gone', async () => {
    stubBackend({ missing: '/keep' });
    renderPage({ world: { id: 'old999', preset: 'living-planet' } });
    await waitFor(() => expect(sockets[sockets.length - 1]?.url).toContain('/sessions/abc123/'));
    expect(asked()).toContain('POST /api/v1/sessions/old999/keep');
    expect(asked()).toContain('POST /api/v1/sessions {"preset":"living-planet","ephemeral":false}');
  });

  it('opens a new world when what the router carries is not a world', async () => {
    stubBackend();
    renderPage({ world: 'abc123' });
    await waitFor(() => expect(sockets[sockets.length - 1]?.onmessage).toBeTruthy());
    expect(asked().filter((call) => call.endsWith('/keep'))).toEqual([]);
    expect(asked()).toContain('POST /api/v1/sessions {"preset":"living-planet","ephemeral":false}');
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
    await openWorld();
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

  it('answers Space with what the page shows, through one listener for all its drawings', async () => {
    const listen = vi.spyOn(window, 'addEventListener');
    await openWorld();
    const asked = () =>
      vi
        .mocked(fetch)
        .mock.calls.filter(([url]) => String(url).endsWith('/control'))
        .map(([, init]) => (JSON.parse(String(init?.body)) as { action: string }).action);

    engineSays({ type: 'frame', data: FRAME });
    fireEvent.keyDown(window, { key: ' ' });
    expect(asked()).toEqual(['play']);

    engineSays({ type: 'frame', data: { ...FRAME, status: 'running' } });
    expect(screen.getByRole('status', { name: 'State of the world' })).toHaveTextContent('running');
    fireEvent.keyDown(window, { key: ' ' });
    expect(asked()).toEqual(['play', 'pause']);

    engineSays({ type: 'frame', data: FRAME });
    fireEvent.keyDown(window, { key: ' ' });
    expect(asked()).toEqual(['play', 'pause', 'play']);

    // The browser hands a key to the window without going through React. A listener put back
    // after every drawing could still be the one of the drawing before, and answered Space
    // pressed on a page that said "paused" with another pause.
    expect(listen.mock.calls.filter(([type]) => type === 'keydown')).toHaveLength(1);
  });

  it('opens the shortcut list from the keyboard and closes it with Escape', async () => {
    await openWorld();
    expect(screen.queryByText('play or pause')).not.toBeInTheDocument();
    fireEvent.keyDown(window, { key: '?' });
    expect(screen.getByText('play or pause')).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByText('play or pause')).not.toBeInTheDocument();
  });

  it('describes the flat map, and not the 3D controls, where the scene cannot be drawn', async () => {
    // jsdom has no 3D graphics, as some browsers have none worth using: the flat map stands in.
    await openWorld();
    await screen.findByRole('img', { name: 'Live flat map of the simulated world' });
    fireEvent.keyDown(window, { key: '?' });
    expect(screen.getByText(/shown as a flat map/)).toBeInTheDocument();
    expect(screen.queryByText(/Drag to orbit/)).not.toBeInTheDocument();
    expect(screen.queryByText(/The sea and the sky are scenery/)).not.toBeInTheDocument();
  });
});
