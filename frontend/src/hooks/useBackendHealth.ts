import { useEffect, useState } from 'react';

import { api } from '../services/api';
import type { HealthResponse } from '../types/api';

export type BackendState = 'checking' | 'online' | 'degraded' | 'offline';

/** Poll the health endpoint; `offline` means the request itself failed. */
export function useBackendHealth(intervalMs = 10_000): {
  state: BackendState;
  health: HealthResponse | null;
} {
  const [state, setState] = useState<BackendState>('checking');
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    let cancelled = false;
    let controller = new AbortController();

    const check = async () => {
      controller.abort();
      controller = new AbortController();
      try {
        const result = await api.health(controller.signal);
        if (cancelled) return;
        setHealth(result);
        setState(result.status === 'ok' ? 'online' : 'degraded');
      } catch (error) {
        if (cancelled || (error instanceof DOMException && error.name === 'AbortError')) return;
        setHealth(null);
        setState('offline');
      }
    };

    void check();
    const timer = window.setInterval(() => void check(), intervalMs);
    return () => {
      cancelled = true;
      controller.abort();
      window.clearInterval(timer);
    };
  }, [intervalMs]);

  return { state, health };
}
