/** Response types mirroring the backend's Pydantic models. */

export interface HealthResponse {
  status: 'ok' | 'degraded';
  service: string;
  version: string;
  engine_version: string;
  environment: string;
  database: 'ok' | 'unavailable';
  database_backend: string;
  python: string;
  numpy: string;
  time: string;
}

/** A curated starting world and the question it explores. */
export interface Preset {
  slug: string;
  title: string;
  question: string;
}

export type SessionStatus = 'paused' | 'running' | 'stopped';

export interface SessionSummary {
  id: string;
  name: string;
  status: SessionStatus;
  speed: number;
  tick: number;
  population: number;
  births: number;
  deaths: number;
  max_generation: number;
  controller: string;
}

/** Population metrics sampled by the engine (see app/analytics/metrics.py). */
export interface Metrics {
  tick: number;
  population: number;
  food: number;
  mean_energy: number;
  mean_age: number;
  mean_generation: number;
  max_generation: number;
  lineages: number;
  gene_variance: number;
  mean_pairwise_distance: number;
  trait_means: Record<string, number>;
  births: number;
  deaths: number;
  deaths_by_cause: Record<string, number>;
  blocked_births: number;
}

/** The static backdrop, sent once per session. */
export interface WorldSummary {
  width: number;
  height: number;
  boundary: 'closed' | 'wrap';
  cell: number;
  biome_palette: string[];
  biome_names: string[];
  biomes: number[][];
  obstacles: { x: number; y: number; r: number }[];
  food_colour: string;
}

/** One tick of dynamic state. */
export interface Frame {
  tick: number;
  organisms: {
    id: number[];
    x: number[];
    y: number[];
    heading: number[];
    size: number[];
    energy: number[];
    generation: number[];
  };
  food: { x: number[]; y: number[] };
  metrics: Metrics;
}

export type StreamMessage = { type: 'world'; data: WorldSummary } | { type: 'frame'; data: Frame };

export type ControlAction = 'play' | 'pause' | 'step' | 'speed' | 'reset';

export interface ControlRequest {
  action: ControlAction;
  speed?: number;
  preset?: string | null;
  config?: Record<string, unknown> | null;
}
