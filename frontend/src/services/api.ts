/**
 * Typed HTTP client for the GENESIS REST API.
 *
 * All requests go to the same origin under /api/v1; in development Vite proxies them to the
 * backend (see vite.config.ts). Errors use the backend's envelope
 * `{"error": {"code", "message", "details"}}` and surface as {@link ApiError}.
 */
import type {
  ControlRequest,
  EventSpec,
  Frame,
  HealthResponse,
  OrganismReport,
  Preset,
  SessionSummary,
  SpeciesTree,
  TimelineData,
  WorldSummary,
} from '../types/api';

export const API_BASE = '/api/v1';

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

interface ErrorEnvelope {
  error?: { code?: string; message?: string; details?: unknown };
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        Accept: 'application/json',
        ...(init.body && !(init.body instanceof FormData)
          ? { 'Content-Type': 'application/json' }
          : {}),
        ...init.headers,
      },
    });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') throw cause;
    throw new ApiError(0, 'network_error', 'The engine does not answer.', cause);
  }

  if (response.status === 204) return undefined as T;
  const text = await response.text();
  const body: unknown = text ? safeJson(text) : undefined;
  if (!response.ok) {
    const envelope = (body ?? {}) as ErrorEnvelope;
    throw new ApiError(
      response.status,
      envelope.error?.code ?? 'http_error',
      envelope.error?.message ?? `Request failed with status ${response.status}`,
      envelope.error?.details,
    );
  }
  return body as T;
}

function safeJson(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}

export const api = {
  health: (signal?: AbortSignal) => request<HealthResponse>('/health', { signal }),
  presets: (signal?: AbortSignal) => request<Preset[]>('/presets', { signal }),
  createSession: (body: {
    preset?: string;
    config?: Record<string, unknown>;
    name?: string;
    /** Opened only to be watched: the server drops it once nobody watches it. */
    ephemeral?: boolean;
  }) => request<SessionSummary>('/sessions', { method: 'POST', body: JSON.stringify(body) }),
  world: (id: string, signal?: AbortSignal) =>
    request<WorldSummary>(`/sessions/${id}/world`, { signal }),
  frame: (id: string, signal?: AbortSignal) => request<Frame>(`/sessions/${id}/frame`, { signal }),
  control: (id: string, body: ControlRequest) =>
    request<SessionSummary>(`/sessions/${id}/control`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  timeline: (id: string, signal?: AbortSignal) =>
    request<TimelineData>(`/sessions/${id}/timeline?points=360`, { signal }),
  species: (id: string, signal?: AbortSignal) =>
    request<SpeciesTree>(`/sessions/${id}/species`, { signal }),
  organism: (id: string, organism: number, signal?: AbortSignal) =>
    request<OrganismReport>(`/sessions/${id}/organisms/${organism}`, { signal }),
  trigger: (id: string, event: EventSpec) =>
    request<SessionSummary>(`/sessions/${id}/events`, {
      method: 'POST',
      body: JSON.stringify(event),
    }),
  branch: (id: string, body: { tick: number; name?: string; event?: EventSpec }) =>
    request<SessionSummary>(`/sessions/${id}/branch`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  restore: (file: Blob) =>
    request<SessionSummary>('/sessions/restore', {
      method: 'POST',
      body: file,
      headers: { 'Content-Type': 'application/octet-stream' },
    }),
  snapshotUrl: (id: string) => `${API_BASE}/sessions/${id}/snapshot`,
  /** Make a world opened only to be watched an ordinary one, for the page that carries on with it. */
  keepSession: (id: string) => request<SessionSummary>(`/sessions/${id}/keep`, { method: 'POST' }),
  deleteSession: (id: string) => request<void>(`/sessions/${id}`, { method: 'DELETE' }),
};

/**
 * WebSocket URL for a session's live stream, on the current origin. The stream is asked to go
 * at the page's pace: after the first frame the engine sends one only when it is sent
 * `NEXT_FRAME`, and then the latest.
 */
export function streamUrl(id: string): string {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${protocol}//${window.location.host}${API_BASE}/sessions/${id}/stream?paced=true`;
}

/** What the page sends on the stream once it has dealt with a frame and is ready for another. */
export const NEXT_FRAME = 'next';
