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
  /** Measured ticks per second, which can be lower than the requested speed. */
  rate: number;
  predation: boolean;
  /** Set for a branch: the session it came from and the tick where it departs. */
  parent: string | null;
  branch_tick: number | null;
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
  hunters: number;
  species: number;
  immigrants: number;
  /** Mean number of places an organism remembers; 0 in a world without memory. */
  memories?: number;
  /** Share of the living that belong to the marked line (1 when every founder is marked). */
  marked_share?: number;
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
  /** 0 = wet lowland, 1 = dry highland. Drawn as height; it has no effect on organisms. */
  relief: number[][];
  /** Grows when the terrain itself changes (a meteor scorched it). */
  version: number;
  /**
   * How memory is set up in this world; null where nobody remembers anything. With `share`
   * below 1 only that share of the founders, and their descendants, have memory.
   */
  memory?: { slots: number; radius: number; share: number } | null;
}

export type EventKind = 'drought' | 'bloom' | 'heatwave' | 'cold_snap' | 'meteor' | 'migration';

export interface EventSpec {
  kind: EventKind;
  duration?: number;
  strength?: number;
  x?: number;
  y?: number;
  radius?: number;
  count?: number;
}

export interface LoggedEvent extends Required<EventSpec> {
  tick: number;
  source: 'manual' | 'scheduled';
  effect: Record<string, number>;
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
    speed: number[];
    health: number[];
    species: number[];
    /** Carnivory gene: 0 = grazer, 1 = hunter. */
    diet: number[];
    /** Top speed in u/tick; shapes the body. */
    swift: number[];
    /**
     * Only in a world with memory: places each organism remembers now, and -1 for one whose
     * line was founded without memory.
     */
    memory?: number[];
  };
  food: { x: number[]; y: number[] };
  climate: { light: number; temperature: number; growth: number; season: string | null };
  events: { kind: EventKind; strength: number; ends: number }[];
  /** Events asked for that have not begun: each takes effect at the start of the next tick. */
  waiting: EventKind[];
  world_version: number;
  status: SessionStatus;
  rate: number;
  /** Births and deaths since the previous frame, where they happened. */
  births_at: [number, number][];
  deaths_at: [number, number, number][];
  new_events: LoggedEvent[];
  metrics: Metrics;
}

export type StreamMessage =
  { type: 'world'; data: WorldSummary } | { type: 'frame'; data: Frame; world?: WorldSummary };

/** Metric samples as parallel columns; every value was recorded by the engine. */
export type MetricSeries = Record<string, number[]> & { tick: number[]; population: number[] };

export interface TimelineData {
  tick: number;
  origin: number;
  keyframes: number[];
  parent: string | null;
  branch_tick: number | null;
  series: MetricSeries;
  events: LoggedEvent[];
}

export interface SpeciesNode {
  id: number;
  name: string;
  parent: number | null;
  born: number;
  extinct: number | null;
  peak: number;
  population: number;
  history: [number, number][];
  traits: Record<string, number>;
}

export interface SpeciesTree {
  tick: number;
  total: number;
  living: number;
  species: SpeciesNode[];
}

export interface GeneReport {
  name: string;
  gene: number;
  value: number;
  population: number;
  lo: number;
  hi: number;
}

export interface NetworkReport {
  inputs: string[];
  outputs: string[];
  activations: number[][];
  /** Per layer, `weights[out][in]`. */
  weights: number[][][];
}

/**
 * The table of action values an organism acts from, for the controllers that use one. Values
 * are the engine's own; `inborn` is what the organism was born with, where a table is inherited.
 */
export interface LearningReport {
  kind: 'qlearning' | 'instinct' | 'hybrid';
  /** Whether its own experience changes the values. */
  learns: boolean;
  /** Whether it was born with a table from its parent. */
  inherits: boolean;
  /** Names of the readings a situation is made of, in table order. */
  food: string[];
  energy: string[];
  other: string[];
  actions: string[];
  /** The situation of its latest tick: a row of `table`. */
  state: number;
  situation: { food: string; energy: string; other: string };
  /** The action of its latest tick: a column of `table`. */
  choice: number;
  /** Whether that action was a random try instead of the best-valued one. */
  explored: boolean;
  /** Its chance of a random try at its age. */
  epsilon: number;
  /** Reward of its latest tick; null for an organism that does not learn. */
  reward: number | null;
  /** Situations where experience has moved a value; null for one that does not learn. */
  changed: number | null;
  /** `table[situation][action]`: the values it acts on now. */
  table: number[][];
  inborn: number[][] | null;
}

/** One remembered place, exactly as the engine stores it. */
export interface MemoryPlace {
  slot: number;
  kind: 'food' | 'danger';
  x: number;
  y: number;
  /** 1 when formed or refreshed, then fading. */
  strength: number;
  formed: number;
  age: number;
  /** The shortest way from the organism to the place; in a wrapped world it may cross an edge. */
  dx: number;
  dy: number;
  distance: number;
}

export interface MemoryReport {
  slots: number;
  /** Size of a remembered place, in world units. */
  radius: number;
  /** False for an organism of the line that was founded without memory. */
  remembers: boolean;
  places: MemoryPlace[];
}

export interface OrganismReport {
  id: number;
  alive: boolean;
  born: number;
  died: number | null;
  cause: string | null;
  generation: number;
  parent: number | null;
  founder: number;
  children: number;
  children_alive: number;
  ancestors: number[];
  species: number;
  species_name: string;
  body: {
    x: number;
    y: number;
    /** Direction it faces, in radians from the +x axis towards +y. */
    heading: number;
    speed: number;
    energy: number;
    capacity: number;
    health: number;
    age: number;
    lifespan: number;
    digesting: number;
    hunter: boolean;
  } | null;
  genes: GeneReport[] | null;
  senses: Record<string, number> | null;
  action: { turn: number; throttle: number; eat: boolean } | null;
  network: NetworkReport | null;
  learning: LearningReport | null;
  /** Null in a world without memory, and for the dead. */
  memory?: MemoryReport | null;
}

export type ControlAction = 'play' | 'pause' | 'step' | 'speed' | 'reset';

export interface ControlRequest {
  action: ControlAction;
  speed?: number;
  preset?: string | null;
  config?: Record<string, unknown> | null;
}
