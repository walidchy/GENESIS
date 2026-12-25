/** Client for the experiment API. */
import type {
  CompareResponse,
  ExperimentBrief,
  ExperimentDetail,
  ExperimentSpec,
  Outcome,
  Parameter,
} from '../types/experiments';
import { API_BASE, request } from './api';

export const experimentsApi = {
  outcomes: (signal?: AbortSignal) => request<Outcome[]>('/outcomes', { signal }),
  parameters: (preset: string | null, signal?: AbortSignal) =>
    request<Parameter[]>(
      preset ? `/parameters?preset=${encodeURIComponent(preset)}` : '/parameters',
      { signal },
    ),
  list: (signal?: AbortSignal) => request<ExperimentBrief[]>('/experiments', { signal }),
  get: (id: number, signal?: AbortSignal) =>
    request<ExperimentDetail>(`/experiments/${id}`, { signal }),
  create: (spec: ExperimentSpec) =>
    request<ExperimentBrief>('/experiments', { method: 'POST', body: JSON.stringify(spec) }),
  compare: (
    id: number,
    options: { outcome: string; alpha: number; paired: boolean },
    signal?: AbortSignal,
  ) =>
    request<CompareResponse>(
      `/experiments/${id}/compare?outcome=${encodeURIComponent(options.outcome)}` +
        `&alpha=${options.alpha}&paired=${options.paired}`,
      { signal },
    ),
  cancel: (id: number) => request<unknown>(`/experiments/${id}/cancel`, { method: 'POST' }),
  remove: (id: number) => request<void>(`/experiments/${id}`, { method: 'DELETE' }),
  exportUrl: (id: number, format: 'json' | 'csv') =>
    `${API_BASE}/experiments/${id}/export?format=${format}`,
  /** The printable research report, with the same test settings as the page. */
  reportUrl: (id: number, alpha: number, paired: boolean) =>
    `${API_BASE}/experiments/${id}/report?alpha=${alpha}&paired=${paired}`,
};
