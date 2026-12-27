/**
 * Owns the live sessions of the lab: one world and the timelines branched from it.
 *
 * Exactly one session streams at a time. Frames arrive up to 30×/s, so they go straight to
 * listeners (the 3D scene) and into a ref; only the lighter metrics reach React state,
 * throttled, so the page never re-renders per frame. Leaving a session pauses it on the server.
 *
 * The page asks for each frame once it has dealt with the one before. A browser takes
 * everything off the socket whether or not the page keeps up, so frames sent by the clock to
 * a page that is slower than the engine wait in a queue that only grows: the page shows a
 * world further and further in the past, and a pause is seen long after it happened.
 */
import { useCallback, useEffect, useRef, useState } from 'react';

import { api, ApiError, NEXT_FRAME, streamUrl } from '../../services/api';
import type {
  ControlRequest,
  EventSpec,
  Frame,
  Preset,
  SessionSummary,
  StreamMessage,
  TimelineData,
  WorldSummary,
} from '../../types/api';

const STATE_INTERVAL = 200; // ms between React updates while frames stream
const TIMELINE_INTERVAL = 1200;
const RECONNECT_DELAY = 1500;

/** The part of a frame the panels show. */
export type LiveState = Pick<
  Frame,
  'tick' | 'metrics' | 'climate' | 'events' | 'waiting' | 'status' | 'rate' | 'new_events'
>;

export interface Simulation {
  presets: Preset[];
  /** The original world first, then every branch in the order it was made. */
  universes: SessionSummary[];
  summary: SessionSummary | null;
  world: WorldSummary | null;
  live: LiveState | null;
  timeline: TimelineData | null;
  /** The timeline a branch departed from, for comparison. */
  original: TimelineData | null;
  error: string | null;
  frameRef: React.RefObject<Frame | null>;
  onFrame: (listener: (frame: Frame) => void) => () => void;
  preset: string;
  choosePreset: (slug: string) => void;
  switchTo: (id: string) => void;
  branch: (tick: number, event?: EventSpec) => Promise<void>;
  trigger: (event: EventSpec) => void;
  restore: (file: File) => Promise<void>;
  play: () => void;
  pause: () => void;
  step: () => void;
  reset: () => void;
  setSpeed: (speed: number) => void;
  /** Leave the open world to another page: this one no longer removes it when it closes. */
  handOver: () => void;
}

function explain(cause: unknown, fallback: string): string {
  return cause instanceof ApiError && cause.status > 0 ? cause.message : fallback;
}

/** What `error` says when the engine does not answer at all. */
export const OFFLINE =
  'The engine does not answer. Start GENESIS with Start-GENESIS.bat and reload this page.';
/** What `error` says when the engine answers and no longer has the world. */
export const GONE = 'This world is no longer on the server. Choose a preset to start a new one.';

export interface SimulationOptions {
  /** Whether to keep asking for the recorded history. A page with no timeline has no use for it. */
  history?: boolean;
  /**
   * Whether the worlds are opened only to be watched. The server drops such a world once
   * nobody watches it, so a closed tab leaves nothing behind that could crowd out a lab.
   */
  ephemeral?: boolean;
  /**
   * A world another page was showing, to carry on with in place of a new one. If the engine
   * no longer has it, a new world is opened as usual.
   */
  adopt?: string;
}

export function useSimulation(
  initialPreset = 'living-planet',
  { history = true, ephemeral = false, adopt }: SimulationOptions = {},
): Simulation {
  const [presets, setPresets] = useState<Preset[]>([]);
  const [universes, setUniverses] = useState<SessionSummary[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [world, setWorld] = useState<WorldSummary | null>(null);
  const [live, setLive] = useState<LiveState | null>(null);
  const [timeline, setTimeline] = useState<TimelineData | null>(null);
  const [original, setOriginal] = useState<TimelineData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [preset, setPreset] = useState(initialPreset);

  const frameRef = useRef<Frame | null>(null);
  const listeners = useRef(new Set<(frame: Frame) => void>());
  const socketRef = useRef<WebSocket | null>(null);
  const ownedRef = useRef<string[]>([]); // every session this page created
  const lastState = useRef(0);
  // Monotonic token: every action that opens a world claims the next value and commits its
  // result only while it is still the latest, so a slow open can never replace a newer one.
  const requestRef = useRef(0);

  const onFrame = useCallback((listener: (frame: Frame) => void) => {
    listeners.current.add(listener);
    return () => {
      listeners.current.delete(listener);
    };
  }, []);

  const receive = useCallback((frame: Frame) => {
    const before = frameRef.current;
    frameRef.current = frame;
    listeners.current.forEach((listener) => listener(frame));
    const now = performance.now();
    const urgent =
      !before ||
      before.status !== frame.status ||
      frame.tick < before.tick ||
      frame.new_events.length > 0 ||
      frame.status !== 'running';
    if (urgent || now - lastState.current > STATE_INTERVAL) {
      lastState.current = now;
      const { tick, metrics, climate, events, waiting, status, rate, new_events } = frame;
      setLive({ tick, metrics, climate, events, waiting, status, rate, new_events });
    }
  }, []);

  // One socket for the active session; it reconnects if the connection drops.
  useEffect(() => {
    if (!activeId) return;
    let closed = false;
    let retry = 0;
    const connect = () => {
      const socket = new WebSocket(streamUrl(activeId));
      socketRef.current = socket;
      socket.onmessage = (event: MessageEvent<string>) => {
        if (closed) return;
        const message = JSON.parse(event.data) as StreamMessage;
        if (message.type === 'world') {
          setWorld(message.data);
          setError(null);
        } else {
          if (message.world) setWorld(message.world);
          try {
            receive(message.data);
          } finally {
            socket.send(NEXT_FRAME);
          }
        }
      };
      socket.onclose = (event: CloseEvent) => {
        if (closed) return;
        if (event.code === 4404) {
          setError(GONE);
          return;
        }
        setError('Connection to the engine lost. Reconnecting…');
        retry = window.setTimeout(connect, RECONNECT_DELAY);
      };
    };
    connect();
    return () => {
      closed = true;
      window.clearTimeout(retry);
      socketRef.current?.close();
    };
  }, [activeId, receive]);

  const refreshTimeline = useCallback(async (id: string, signal?: AbortSignal) => {
    const data = await api.timeline(id, signal);
    if (!signal?.aborted) setTimeline(data);
  }, []);

  // Read the recorded history again and again while the page is visible. The next request
  // waits for the answer to the last: sent by the clock, requests to a slow engine pile up,
  // and the browser then makes a click on Pause queue behind them.
  useEffect(() => {
    if (!activeId || !history) return;
    const abort = new AbortController();
    let timer = 0;
    const poll = async () => {
      if (!document.hidden) await refreshTimeline(activeId, abort.signal).catch(() => undefined);
      if (!abort.signal.aborted) timer = window.setTimeout(() => void poll(), TIMELINE_INTERVAL);
    };
    void poll();
    return () => {
      abort.abort();
      window.clearTimeout(timer);
    };
  }, [activeId, history, refreshTimeline]);

  const summary = universes.find((u) => u.id === activeId) ?? null;
  const parentId = summary?.parent ?? null;
  useEffect(() => {
    if (!parentId) return;
    const abort = new AbortController();
    api
      .timeline(parentId, abort.signal)
      .then(setOriginal)
      .catch(() => undefined);
    return () => {
      abort.abort();
      setOriginal(null);
    };
  }, [parentId]);

  const activate = useCallback((next: SessionSummary) => {
    frameRef.current = null;
    setLive(null);
    setTimeline(null);
    setActiveId(next.id);
  }, []);

  /** Replace everything with a new world and release the old sessions. */
  const open = useCallback(
    async (create: () => Promise<SessionSummary>) => {
      const token = (requestRef.current += 1);
      const created = await create();
      if (token !== requestRef.current) {
        // A world carried over from another page is asked for again by the request that
        // replaced this one, so it is not this one's to remove.
        if (created.id !== adopt) await api.deleteSession(created.id).catch(() => undefined);
        return;
      }
      const replaced = ownedRef.current;
      ownedRef.current = [created.id];
      setUniverses([created]);
      setError(null);
      activate(created);
      await Promise.all(replaced.map((id) => api.deleteSession(id).catch(() => undefined)));
    },
    [activate, adopt],
  );

  useEffect(() => {
    api
      .presets()
      .then(setPresets)
      .catch(() => setError(OFFLINE));
  }, []);

  useEffect(() => {
    const fresh = () => api.createSession({ preset: initialPreset, ephemeral });
    open(adopt ? () => api.keepSession(adopt).catch(fresh) : fresh).catch((cause: unknown) =>
      setError(explain(cause, OFFLINE)),
    );
    return () => {
      requestRef.current += 1; // invalidate any open still in flight
      const owned = ownedRef.current;
      ownedRef.current = [];
      for (const id of owned) void api.deleteSession(id).catch(() => undefined);
    };
  }, [initialPreset, ephemeral, adopt, open]);

  const merge = useCallback((next: SessionSummary) => {
    setUniverses((all) => all.map((u) => (u.id === next.id ? next : u)));
  }, []);

  const control = useCallback(
    (body: ControlRequest) => {
      if (!activeId) return;
      api
        .control(activeId, body)
        .then(merge)
        .catch((cause: unknown) =>
          setError(explain(cause, 'The engine did not take that. It may have stopped.')),
        );
    },
    [activeId, merge],
  );

  return {
    presets,
    universes,
    summary,
    world,
    live,
    timeline,
    original: parentId ? original : null,
    error,
    frameRef,
    onFrame,
    preset,
    choosePreset: (slug) => {
      setPreset(slug);
      open(() => api.createSession({ preset: slug, ephemeral })).catch((cause: unknown) =>
        setError(explain(cause, OFFLINE)),
      );
    },
    switchTo: (id) => {
      const next = universes.find((u) => u.id === id);
      if (next && id !== activeId) activate(next);
    },
    branch: async (tick, event) => {
      if (!activeId) return;
      try {
        const created = await api.branch(activeId, { tick, event });
        ownedRef.current.push(created.id);
        setUniverses((all) => [...all, created]);
        activate(created);
      } catch (cause) {
        setError(explain(cause, 'The timeline could not be branched.'));
      }
    },
    trigger: (event) => {
      if (!activeId) return;
      api
        .trigger(activeId, event)
        .then(merge)
        .catch((cause: unknown) => setError(explain(cause, 'The event could not be started.')));
    },
    restore: async (file) => {
      try {
        await open(() => api.restore(file));
        setPreset('');
      } catch (cause) {
        setError(explain(cause, 'The file could not be opened.'));
      }
    },
    play: () => control({ action: 'play' }),
    pause: () => control({ action: 'pause' }),
    step: () => control({ action: 'step' }),
    reset: () => control({ action: 'reset' }),
    setSpeed: (speed) => control({ action: 'speed', speed }),
    handOver: () => {
      ownedRef.current = ownedRef.current.filter((id) => id !== activeId);
    },
  };
}
