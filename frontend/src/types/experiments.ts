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

export interface SurvivalReport {
  labels: string[];
  columns: string[];
  table: number[][];
  test: TestResult | null;
  interpretation: string;
}

export interface CompareResponse {
  outcome: string;
  declared_in_advance: boolean;
  comparison: Comparison;
  survival: SurvivalReport;
}
