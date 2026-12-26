import { act, renderHook } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { MockSocket, PRESETS, SUMMARY, TIMELINE } from '../../test/engine';
import { useSimulation } from './useSimulation';

const answer = (body: unknown) =>
  new Response(JSON.stringify(body), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  });

describe('useSimulation', () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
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
