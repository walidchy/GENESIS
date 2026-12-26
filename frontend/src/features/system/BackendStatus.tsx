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
      className="inline-flex items-center gap-2 rounded-full border border-abyss-600 bg-abyss-850/80 px-2.5 py-1 font-mono text-[0.7rem] whitespace-nowrap text-mist-300 sm:px-3"
    >
      <StatusDot tone={TONE[state]} live={state === 'online'} />
      <span className="sr-only sm:not-sr-only">{LABEL[state]}</span>
      {health && <span className="hidden text-mist-500 md:inline">v{health.engine_version}</span>}
    </span>
  );
}
