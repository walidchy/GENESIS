/**
 * Owns a live session: creates one on the backend, streams its frames over a WebSocket, and
 * exposes controls. Frames arrive up to 30×/s, so the latest frame is kept in a ref (read by
 * the canvas on its own animation loop) while only the lighter metrics are pushed into React
 * state, throttled — the whole page never re-renders per frame.
 */
import { useEffect, useRef, useState } from 'react';

import { api, streamUrl } from '../../services/api';
import type {
  ControlRequest,
  Frame,
  Metrics,
  Preset,
  SessionSummary,
  StreamMessage,
  WorldSummary,
} from '../../types/api';

const METRICS_INTERVAL = 200; // ms between metrics-panel updates

export interface Simulation {
  presets: Preset[];
  summary: SessionSummary | null;
  world: WorldSummary | null;
  metrics: Metrics | null;
  error: string | null;
  frameRef: React.RefObject<Frame | null>;
  preset: string;
  choosePreset: (slug: string) => void;
  play: () => void;
  pause: () => void;
  step: () => void;
  reset: () => void;
  setSpeed: (speed: number) => void;
}

export function useSimulation(initialPreset = 'first-life'): Simulation {
  const [presets, setPresets] = useState<Preset[]>([]);
  const [summary, setSummary] = useState<SessionSummary | null>(null);
  const [world, setWorld] = useState<WorldSummary | null>(null);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [preset, setPreset] = useState(initialPreset);

  const frameRef = useRef<Frame | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const idRef = useRef<string | null>(null);
  const lastMetrics = useRef(0);

  function connect(id: string) {
    socketRef.current?.close();
    const socket = new WebSocket(streamUrl(id));
    socketRef.current = socket;
    socket.onmessage = (event: MessageEvent<string>) => {
      const message = JSON.parse(event.data) as StreamMessage;
      if (message.type === 'world') {
        setWorld(message.data);
      } else {
        frameRef.current = message.data;
        const now = performance.now();
        if (now - lastMetrics.current > METRICS_INTERVAL) {
          lastMetrics.current = now;
          setMetrics(message.data.metrics);
        }
      }
    };
  }

  async function openSession(slug: string) {
    const previous = idRef.current;
    try {
      const created = await api.createSession({ preset: slug });
      idRef.current = created.id;
      frameRef.current = null;
      const backdrop = await api.world(created.id);
      setSummary(created);
      setWorld(backdrop);
      setMetrics(null);
      setError(null);
      connect(created.id);
    } catch {
      setError('The GENESIS backend is not reachable. Start it and reload.');
    }
    if (previous) await api.deleteSession(previous).catch(() => undefined);
  }

  useEffect(() => {
    api
      .presets()
      .then(setPresets)
      .catch(() => setError('Could not load presets.'));
  }, []);

  useEffect(() => {
    let active = true;
    const init = async () => {
      try {
        const created = await api.createSession({ preset: initialPreset });
        const backdrop = await api.world(created.id);
        if (!active) {
          await api.deleteSession(created.id).catch(() => undefined);
          return;
        }
        idRef.current = created.id;
        setSummary(created);
        setWorld(backdrop);
        connect(created.id);
      } catch {
        if (active) setError('The GENESIS backend is not reachable. Start it and reload.');
      }
    };
    void init();
    return () => {
      active = false;
      socketRef.current?.close();
      const id = idRef.current;
      idRef.current = null;
      if (id) void api.deleteSession(id).catch(() => undefined);
    };
  }, [initialPreset]);

  function control(body: ControlRequest) {
    const id = idRef.current;
    if (!id) return;
    api
      .control(id, body)
      .then(setSummary)
      .catch(() => setError('Control failed; the backend may be offline.'));
  }

  function choosePreset(slug: string) {
    setPreset(slug);
    void openSession(slug);
  }

  return {
    presets,
    summary,
    world,
    metrics,
    error,
    frameRef,
    preset,
    choosePreset,
    play: () => control({ action: 'play' }),
    pause: () => control({ action: 'pause' }),
    step: () => control({ action: 'step' }),
    reset: () => control({ action: 'reset' }),
    setSpeed: (speed: number) => control({ action: 'speed', speed }),
  };
}
