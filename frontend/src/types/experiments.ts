/** Shapes of the experiment API (`/api/v1/experiments`, `/outcomes`, `/parameters`). */

export interface Outcome {
  key: string;
  label: string;
  unit: string;
  description: string;
}

export interface Parameter {
  path: string;
  group: string;
  kind: 'number' | 'integer' | 'boolean' | 'choice';
  value: number | boolean | string;
  minimum: number | null;
  maximum: number | null;
  choices: string[] | null;
  description: string;
}

export type ParameterValue = number | boolean | string;

export interface Condition {
  label: string;
  overrides: Record<string, unknown>;
}

export interface ExperimentSpec {
  name: string;
  question: string;
  hypothesis: string;
  preset: string | null;
  base: Record<string, unknown>;
  conditions: Condition[];
  /** Label of the control condition: the others are compared with it and with nothing else. */
  control?: string | null;
  seeds: number[];
  ticks: number;
  series_points?: number;
  primary_outcome: string;
}

export type ExperimentStatus =
  'queued' | 'running' | 'finished' | 'failed' | 'cancelled' | 'interrupted';

export interface ExperimentBrief {
  id: number;
  name: string;
  question: string;
  status: ExperimentStatus;
  error: string | null;
  conditions: string[];
  seeds: number;
  ticks: number;
  primary_outcome: string;
  created_at: string;
  runs_done: number;
  runs_total: number;
}

export interface Summary {
  n: number;
  mean: number;
  median: number;
  variance: number;
  sd: number;
  sem: number;
  minimum: number;
  q1: number;
  q3: number;
  maximum: number;
  ci_low: number;
  ci_high: number;
  confidence: number;
}

export interface Band {
  mean: (number | null)[];
  low: (number | null)[];
  high: (number | null)[];
}

export interface ConditionResult {
  label: string;
  overrides: Record<string, unknown>;
  runs: number;
  extinctions: number;
  capped: number;
  outcomes: Record<string, Summary>;
  series: { tick: number[] } & Record<string, Band | number[]>;
}

export interface RunResult {
  condition: string;
  seed: number;
  ticks: number;
  ticks_run: number;
  extinct_at: number | null;
  state_hash: string;
  seconds: number;
  outcomes: Record<string, number>;
}

export interface Provenance {
  engine_version: string;
  python: string;
  numpy: string;
  platform: string;
  git_commit: string | null;
  /** Whether the engine's code differed from that commit. Absent in results stored earlier. */
  source_modified?: boolean | null;
  workers: number;
  started_at: string;
  finished_at: string;
  wall_seconds: number;
  run_seconds: number;
}

export interface ExperimentResult {
  result_version: number;
  outcomes: Record<string, Omit<Outcome, 'key'>>;
  conditions: ConditionResult[];
  runs: RunResult[];
  provenance: Provenance;
}

export interface ExperimentDetail extends ExperimentBrief {
  spec: ExperimentSpec;
  result?: ExperimentResult;
}

export interface TestResult {
  test: string;
  statistic: number;
  p_value: number;
  df: number[];
  effect: string;
  effect_size: number | null;
  estimate: number | null;
  ci_low: number | null;
  ci_high: number | null;
  n: number[];
  notes: string[];
}

export interface Assumption {
  name: string;
  status: 'required' | 'unverified' | 'plausible' | 'violated' | 'not required';
  detail: string;
}

export interface PairwiseResult {
  a: string;
  b: string;
  difference: number;
  ci_low: number;
  ci_high: number;
  effect_size: number;
  p_value: number;
  p_adjusted: number;
  significant: boolean;
}

export interface Comparison {
  outcome: string;
  alpha: number;
  paired: boolean;
  groups: Record<string, Summary>;
  hypotheses: { null: string; alternative: string };
  assumptions: Assumption[];
  primary: TestResult;
  check: TestResult | null;
  variance_check: TestResult | null;
  pairwise: PairwiseResult[];
  decision: string;
  significant: boolean;
  interpretation: string;
  cautions: string[];
}

/** A Kaplan–Meier estimate: one entry per tick at which a run went extinct. */
export interface SurvivalCurve {
  time: number[];
  at_risk: number[];
  events: number[];
  survival: number[];
  n: number;
  observed: number;
  median: number | null;
  /** Mean ticks alive, counted no further than the length of a run. */
  restricted_mean: number;
}

export interface SurvivalReport {
  labels: string[];
  columns: string[];
  table: number[][];
  horizon: number;
  curves: Record<string, SurvivalCurve>;
  /** Chi-square test on how many runs went extinct. */
  test: TestResult | null;
  /** Log-rank test on when they did. */
  time_test: TestResult | null;
  interpretation: string;
}

/** Hunters and grazers of one condition against the Lotka–Volterra model, counted in runs. */
export interface DynamicsCondition {
  label: string;
  runs: number;
  coexisted: number;
  grazers_lost: number;
  hunters_lost: number;
  fitted: number;
  consistent: number;
  median_r2_grazers: number | null;
  median_r2_hunters: number | null;
  cycles: number;
}

export interface DynamicsReport {
  skip: number;
  conditions: DynamicsCondition[];
  interpretation: string;
  cautions: string[];
}

export interface CompareResponse {
  outcome: string;
  declared_in_advance: boolean;
  comparison: Comparison;
  survival: SurvivalReport;
  /** `null` when no run had hunters. */
  dynamics: DynamicsReport | null;
}
