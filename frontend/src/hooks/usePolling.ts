import { useEffect, useRef, useState } from 'react';

/**
 * Fetch something repeatedly while `key` is set. The next request starts only after the previous
 * one finished, and nothing is fetched while the page is hidden. Results are tagged with their
 * key, so a late answer for an old key is never shown for a new one.
 */
export function usePolling<T>(
  key: string | null,
  fetcher: (signal: AbortSignal) => Promise<T>,
  interval: number,
): T | null {
  const [result, setResult] = useState<{ key: string; value: T } | null>(null);
  const latest = useRef(fetcher);
  useEffect(() => {
    latest.current = fetcher;
  });
  useEffect(() => {
    if (key === null) return;
    const abort = new AbortController();
    let timer = 0;
    const poll = async () => {
      if (!document.hidden) {
        try {
          const value = await latest.current(abort.signal);
          if (!abort.signal.aborted) setResult({ key, value });
        } catch {
          // Keep the last good result; the connection banner reports outages.
        }
      }
      if (!abort.signal.aborted) timer = window.setTimeout(() => void poll(), interval);
    };
    void poll();
    return () => {
      abort.abort();
      window.clearTimeout(timer);
    };
  }, [key, interval]);
  return result?.key === key ? result.value : null;
}
