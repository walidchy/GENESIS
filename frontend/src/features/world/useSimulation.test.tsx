import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  engineSays,
  FRAME,
  MockSocket,
  PRESETS,
  sockets,
  SUMMARY,
  TIMELINE,
  WORLD,
} from '../../test/engine';
import { useSimulation } from './useSimulation';

const answer = (body: unknown) =>
  new Response(JSON.stringify(body), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  });

/** An engine that answers every question at once. */
function answering() {
  vi.stubGlobal('WebSocket', MockSocket);
  vi.stubGlobal(
    'fetch',
    vi.fn((input: string) => {
      const url = String(input);
      if (url.endsWith('/presets')) return Promise.resolve(answer(PRESETS));
      return Promise.resolve(answer(url.includes('/timeline') ? TIMELINE : SUMMARY));
    }),
  );
}

describe('useSimulation', () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    sockets.length = 0;
  });

  it('asks the engine for a frame only once it has dealt with the last', async () => {
    answering();
    const drawn: number[] = [];
    const { result } = renderHook(() => useSimulation('living-planet'));
    await waitFor(() => expect(sockets).toHaveLength(1));
    const socket = sockets[0];
    result.current.onFrame((frame) => {
      // The listeners are served before the engine is asked for more.
      expect(socket?.sent).toHaveLength(drawn.length);
      drawn.push(frame.tick);
    });

    expect(socket?.url).toMatch(/\/sessions\/abc123\/stream\?paced=true$/);
    // The world is not a frame: it is told once, and nothing is asked for it.
    engineSays({ type: 'world', data: WORLD });
    expect(socket?.sent).toEqual([]);

    engineSays({ type: 'frame', data: FRAME });
    expect(socket?.sent).toEqual(['next']);
    engineSays({ type: 'frame', data: { ...FRAME, tick: 6 } });
    expect(socket?.sent).toEqual(['next', 'next']);
    expect(drawn).toEqual([5, 6]);
  });

  it('goes on asking for frames after a listener has failed on one', async () => {
    answering();
    const { result } = renderHook(() => useSimulation('living-planet'));
    await waitFor(() => expect(sockets).toHaveLength(1));
    result.current.onFrame(() => {
      throw new Error('the scene could not draw this frame');
    });
    const say = () =>
      sockets[0]?.onmessage?.({
        data: JSON.stringify({ type: 'frame', data: FRAME }),
      } as MessageEvent<string>);

    expect(say).toThrow('the scene could not draw this frame');
    // The failure is not swallowed, and the stream does not stand still for ever after it.
    expect(sockets[0]?.sent).toEqual(['next']);
  });

  it('asks for the recorded history again only once the last answer has come', async () => {
    vi.useFakeTimers();
    // An engine that answers everything at once, except the history, which it keeps waiting.
    const waiting: ((response: Response) => void)[] = [];
    vi.stubGlobal('WebSocket', MockSocket);
    vi.stubGlobal(
      'fetch',
      vi.fn((input: string) => {
        const url = String(input);
        if (url.includes('/timeline')) {
          return new Promise<Response>((resolve) => waiting.push(resolve));
        }
        return Promise.resolve(answer(url.endsWith('/presets') ? PRESETS : SUMMARY));
      }),
    );
    renderHook(() => useSimulation('living-planet'));
    await act(() => vi.advanceTimersByTimeAsync(50));
    expect(waiting).toHaveLength(1);

    // However long the answer takes, the question is not put a second time.
    await act(() => vi.advanceTimersByTimeAsync(30_000));
    expect(waiting).toHaveLength(1);

    // Once it has come, the next question follows after the usual wait.
    await act(async () => {
      waiting[0]?.(answer(TIMELINE));
      await vi.advanceTimersByTimeAsync(1_300);
    });
    expect(waiting).toHaveLength(2);
  });
});
