/** The research lab: design multi-seed experiments, watch them run, and read what they show. */
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router';

import { GenesisMark } from '../../components/brand/GenesisMark';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { usePolling } from '../../hooks/usePolling';
import { cx } from '../../lib/cx';
import { experimentsApi } from '../../services/experiments';
import type { ExperimentBrief, ExperimentSpec, Outcome } from '../../types/experiments';
import { Designer } from './Designer';
import { ResultView } from './ResultView';

const isActive = (experiment: ExperimentBrief) =>
  experiment.status === 'queued' || experiment.status === 'running';

export function ExperimentsPage() {
  const [selected, setSelected] = useState<number | null>(null);
  const [outcomes, setOutcomes] = useState<Outcome[]>([]);
  const [refresh, setRefresh] = useState(0);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    const abort = new AbortController();
    experimentsApi.outcomes(abort.signal).then(
      (list) => {
        setOutcomes(list);
        setOffline(false);
      },
      (cause: unknown) => {
        if (!(cause instanceof DOMException)) setOffline(true);
      },
    );
    return () => abort.abort();
  }, [refresh]);

  const list = usePolling(`list/${refresh}`, (signal) => experimentsApi.list(signal), 1500);
  const watching = (list ?? []).some(
    (experiment) => experiment.id === selected && isActive(experiment),
  );
  const detail = usePolling(
    selected === null ? null : `detail/${selected}/${refresh}`,
    (signal) => experimentsApi.get(selected ?? 0, signal),
    watching ? 900 : 15_000,
  );
  const shown = detail && detail.id === selected ? detail : null;

  const start = useCallback(async (spec: ExperimentSpec) => {
    const created = await experimentsApi.create(spec);
    setSelected(created.id);
    setRefresh((n) => n + 1);
  }, []);

  const remove = async (id: number) => {
    await experimentsApi.remove(id).catch(() => undefined);
    setSelected(null);
    setRefresh((n) => n + 1);
  };

  return (
    <div className="flex min-h-dvh flex-col bg-abyss-900">
      <header className="flex flex-wrap items-center gap-4 border-b border-abyss-600/60 px-5 py-3">
        <Link to="/" aria-label="GENESIS home" className="flex items-center gap-3">
          <GenesisMark size={28} />
          <span className="font-display text-lg text-mist-50">Experiments</span>
        </Link>
        <p className="hidden text-sm text-mist-400 md:block">
          Independent runs are the unit of evidence.
        </p>
        <Link
          to="/world"
          className="ml-auto rounded-md px-3 py-1.5 text-sm text-mist-200 hover:bg-abyss-700 hover:text-lumen-200"
        >
          Open the live world
        </Link>
      </header>

      <div className="flex min-h-0 flex-1 flex-col md:flex-row">
        <nav
          aria-label="Experiments"
          className="shrink-0 border-b border-abyss-600/60 p-3 md:w-72 md:border-r md:border-b-0"
        >
          <Button
            variant={selected === null ? 'primary' : 'secondary'}
            className="w-full"
            onClick={() => setSelected(null)}
          >
            New experiment
          </Button>
          <ul className="mt-3 flex gap-2 overflow-x-auto md:block md:space-y-1 md:overflow-visible">
            {(list ?? []).map((experiment) => (
              <li key={experiment.id} className="shrink-0">
                <button
                  type="button"
                  aria-current={experiment.id === selected}
                  onClick={() => setSelected(experiment.id)}
                  className={cx(
                    'w-56 rounded-md px-3 py-2 text-left transition-colors md:w-full',
                    experiment.id === selected
                      ? 'bg-lumen-500/12 text-mist-50'
                      : 'text-mist-200 hover:bg-abyss-700/70',
                  )}
                >
                  <span className="block truncate text-sm">{experiment.name}</span>
                  <span className="data mt-0.5 flex items-center gap-2 text-[0.68rem] text-mist-400">
                    {isActive(experiment) ? (
                      <Badge tone="lumen">
                        {experiment.runs_done}/{experiment.runs_total}
                      </Badge>
                    ) : (
                      experiment.status
                    )}
                    <span>
                      {experiment.conditions.length} × {experiment.seeds}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
          {list?.length === 0 && (
            <p className="mt-4 px-1 text-xs leading-relaxed text-mist-400">
              No experiments yet. Finished ones are kept here, with every run, until you delete
              them.
            </p>
          )}
        </nav>

        <main className="min-w-0 flex-1 overflow-y-auto">
          {offline && (
            <p
              role="alert"
              className="m-5 rounded-md border border-alarm-500/50 px-4 py-3 text-sm text-alarm-400"
            >
              The GENESIS backend is not reachable. Start it and{' '}
              <button type="button" className="underline" onClick={() => setRefresh((n) => n + 1)}>
                try again
              </button>
              .
            </p>
          )}
          {selected === null ? (
            <Designer outcomes={outcomes} onSubmit={start} />
          ) : shown ? (
            <ResultView
              key={shown.id}
              detail={shown}
              outcomes={outcomes}
              onCancel={() => void experimentsApi.cancel(shown.id).catch(() => undefined)}
              onDelete={() => void remove(shown.id)}
            />
          ) : (
            <p className="p-8 text-sm text-mist-400">Loading the experiment…</p>
          )}
        </main>
      </div>
    </div>
  );
}
