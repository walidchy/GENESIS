import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { createMemoryRouter, RouterProvider, useLocation } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  asked,
  engineSays,
  FRAME,
  MockSocket,
  sockets,
  stubBackend,
  WORLD,
} from '../../test/engine';
import { FINDINGS } from './findings';
import { LandingPage } from './LandingPage';
import { PHASES } from './phases';

/** Stands where another page would: says where the visitor arrived and what came along. */
function Arrived() {
  const { pathname, state } = useLocation();
  return (
    <p>
      arrived at {pathname} with {JSON.stringify(state)}
    </p>
  );
}

function renderPage() {
  const router = createMemoryRouter(
    [
      { path: '/', element: <LandingPage /> },
      { path: '*', element: <Arrived /> },
    ],
    { initialEntries: ['/'] },
  );
  return render(<RouterProvider router={router} />);
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  sockets.length = 0;
});

describe('LandingPage', () => {
  it('says that there is no world to show while the engine is not running', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
    vi.stubGlobal('WebSocket', MockSocket);
    renderPage();
    expect(await screen.findByText(/The engine is not running/)).toBeInTheDocument();
    // Nothing stands in for the world: no picture, and no figures.
    expect(screen.queryByRole('img', { name: /view of the simulated world|flat map/ })).toBeNull();
    expect(screen.queryByText(/organisms are alive/)).toBeNull();
    // The way into the application is there all the same.
    expect(screen.getByRole('link', { name: 'Open the lab' })).toHaveAttribute('href', '/world');
    expect(screen.getByRole('link', { name: 'Design an experiment' })).toHaveAttribute(
      'href',
      '/experiments',
    );
  });

  it('starts a world, lets it run, and reports it in the figures of its frames', async () => {
    stubBackend();
    renderPage();
    expect(screen.getByText('Starting a world…')).toBeInTheDocument();
    await waitFor(() => expect(sockets[sockets.length - 1]?.onmessage).toBeTruthy());
    // The world is asked to run without anybody pressing anything.
    await waitFor(() =>
      expect(asked().some((call) => /POST .*\/control .*"play"/.test(call))).toBe(true),
    );

    engineSays({ type: 'world', data: WORLD });
    engineSays({
      type: 'frame',
      data: {
        ...FRAME,
        tick: 1204,
        status: 'running',
        metrics: { ...FRAME.metrics, population: 318, births: 1102, deaths: 984 },
      },
    });
    const account = await screen.findByText(/organisms are alive/);
    expect(account).toHaveTextContent(
      'It is at tick 1,204: 318 organisms are alive, 1,102 have been born and 984 have died.',
    );
    expect(screen.getByRole('button', { name: 'Pause this world' })).toBeInTheDocument();
  });

  it('pauses the world when asked, and lets it run again', async () => {
    stubBackend();
    renderPage();
    await waitFor(() => expect(sockets[sockets.length - 1]?.onmessage).toBeTruthy());
    engineSays({ type: 'world', data: WORLD });
    engineSays({ type: 'frame', data: { ...FRAME, status: 'running' } });

    (await screen.findByRole('button', { name: 'Pause this world' })).click();
    await waitFor(() =>
      expect(asked().some((call) => /POST .*\/control .*"pause"/.test(call))).toBe(true),
    );
    engineSays({ type: 'frame', data: { ...FRAME, status: 'paused' } });
    const resume = await screen.findByRole('button', { name: 'Let this world run' });

    const before = asked().filter((call) => /"play"/.test(call)).length;
    resume.click();
    await waitFor(() =>
      expect(asked().filter((call) => /"play"/.test(call)).length).toBe(before + 1),
    );
  });

  it('says so when the world dies out', async () => {
    stubBackend();
    renderPage();
    await waitFor(() => expect(sockets[sockets.length - 1]?.onmessage).toBeTruthy());
    engineSays({ type: 'world', data: WORLD });
    engineSays({
      type: 'frame',
      data: {
        ...FRAME,
        tick: 3120,
        status: 'stopped',
        metrics: { ...FRAME.metrics, population: 0, births: 2210, deaths: 2410 },
      },
    });
    expect(await screen.findByText(/This world died out at tick/)).toHaveTextContent(
      'This world died out at tick 3,120, after 2,210 births.',
    );
    expect(screen.queryByRole('button', { name: /this world/ })).toBeNull();
  });

  it('hands its world to the lab, which opens on it', async () => {
    stubBackend();
    renderPage();
    await waitFor(() => expect(sockets[sockets.length - 1]?.onmessage).toBeTruthy());
    engineSays({ type: 'world', data: WORLD });
    engineSays({ type: 'frame', data: { ...FRAME, status: 'running' } });

    const link = await screen.findByRole('link', { name: 'Open this world in the lab' });
    expect(link).toHaveAttribute('href', '/world');
    fireEvent.click(link);
    expect(
      await screen.findByText(
        'arrived at /world with {"world":{"id":"abc123","preset":"living-planet"}}',
      ),
    ).toBeInTheDocument();
    // The world goes with the visitor: the page they left does not remove it.
    expect(asked().filter((call) => call.startsWith('DELETE'))).toEqual([]);
  });

  it('gives its world back when the visitor leaves by another way', async () => {
    stubBackend();
    renderPage();
    await screen.findByRole('link', { name: 'Open this world in the lab' });
    fireEvent.click(screen.getByRole('link', { name: 'Design an experiment' }));
    expect(await screen.findByText('arrived at /experiments with null')).toBeInTheDocument();
    await waitFor(() => expect(asked()).toContain('DELETE /api/v1/sessions/abc123'));
  });

  it('keeps its world when the link to the lab is opened in another tab', async () => {
    stubBackend();
    const { unmount } = renderPage();
    const link = await screen.findByRole('link', { name: 'Open this world in the lab' });
    // A control-click leaves this page where it is, still showing the world it owns.
    link.addEventListener('click', (event) => event.preventDefault());
    fireEvent.click(link, { ctrlKey: true });
    unmount();
    await waitFor(() => expect(asked()).toContain('DELETE /api/v1/sessions/abc123'));
  });

  it('opens its world only to be watched, so that the server may drop it', async () => {
    stubBackend();
    renderPage();
    await waitFor(() =>
      expect(asked()).toContain(
        'POST /api/v1/sessions {"preset":"living-planet","ephemeral":true}',
      ),
    );
  });

  it('opens another world when the engine no longer has the first', async () => {
    stubBackend();
    renderPage();
    await waitFor(() => expect(sockets[sockets.length - 1]?.onclose).toBeTruthy());
    const opened = () => asked().filter((call) => call.startsWith('POST /api/v1/sessions {'));
    expect(opened()).toHaveLength(1);
    act(() => sockets[sockets.length - 1]?.onclose?.({ code: 4404 } as CloseEvent));
    await waitFor(() => expect(opened()).toHaveLength(2));
    expect(screen.queryByText(/no longer on the server/)).toBeNull();
  });

  it('lists every finding with its note, and every phase of a tick in order', () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
    vi.stubGlobal('WebSocket', MockSocket);
    renderPage();
    const measured = screen.getByRole('region', { name: 'What has been measured' });
    for (const finding of FINDINGS) {
      expect(within(measured).getByRole('heading', { name: finding.question })).toBeInTheDocument();
    }
    // Each link says which note it opens: a list of links read out as seven times
    // "Read the note" tells nobody where any of them leads.
    for (const finding of FINDINGS) {
      expect(
        within(measured).getByRole('link', { name: `Read the note: ${finding.question}` }),
      ).toHaveAttribute(
        'href',
        `https://github.com/walidchy/GENESIS/blob/main/docs/research/${finding.slug}.md`,
      );
    }

    const tick = screen.getByRole('region', { name: 'One tick of the world' });
    const steps = within(tick).getAllByRole('listitem');
    expect(steps).toHaveLength(PHASES.length);
    expect(steps[0]).toHaveTextContent('events');
    expect(steps[13]).toHaveTextContent('regrow');
  });
});
