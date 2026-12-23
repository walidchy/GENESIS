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
