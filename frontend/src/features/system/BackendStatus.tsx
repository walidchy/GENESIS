import { StatusDot, type Tone } from '../../components/ui/Badge';
import { type BackendState, useBackendHealth } from '../../hooks/useBackendHealth';

const LABEL: Record<BackendState, string> = {
  checking: 'connecting',
  online: 'engine online',
  degraded: 'engine degraded',
  offline: 'engine offline',
};

const TONE: Record<BackendState, Tone> = {
  checking: 'neutral',
  online: 'lumen',
  degraded: 'ember',
  offline: 'alarm',
};

export function BackendStatus() {
  const { state, health } = useBackendHealth();
  const title = health
    ? `GENESIS ${health.version} · engine ${health.engine_version} · ${health.database_backend} ${health.database} · Python ${health.python} · NumPy ${health.numpy}`
    : state === 'offline'
      ? 'The backend is not reachable. Start it with Start-GENESIS.bat.'
      : 'Contacting the backend…';

  return (
    <span
      role="status"
      title={title}
      className="inline-flex items-center gap-2 rounded-full border border-abyss-600 bg-abyss-850/80 px-3 py-1 font-mono text-[0.7rem] text-mist-300"
    >
      <StatusDot tone={TONE[state]} live={state === 'online'} />
      {LABEL[state]}
      {health && <span className="text-mist-500">v{health.engine_version}</span>}
    </span>
  );
}
