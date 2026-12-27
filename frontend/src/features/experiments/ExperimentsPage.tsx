/** The research lab: design multi-seed experiments, watch them run, and read what they show. */
import { useCallback, useEffect, useState } from 'react';

import { SiteHeader } from '../../components/layout/SiteHeader';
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
    <div className="flex min-h-dvh flex-col">
      <SiteHeader />
      <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col md:flex-row">
        <nav
          aria-label="Experiments"
          className="shrink-0 border-b border-abyss-600/60 px-5 py-8 sm:px-6 md:w-72 md:border-r md:border-b-0"
        >
          <h1 className="font-display text-2xl text-mist-50">Experiments</h1>
          <p className="mt-1 text-sm leading-relaxed text-mist-400">
            Independent runs are the unit of evidence.
          </p>
          <Button
            variant={selected === null ? 'primary' : 'secondary'}
            className="mt-5 w-full"
            onClick={() => setSelected(null)}
          >
            New experiment
          </Button>
          <ul className="-mx-3 mt-4 flex gap-2 overflow-x-auto md:block md:space-y-1 md:overflow-visible">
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
                  <span className="mt-0.5 flex items-center gap-2 text-xs text-mist-400">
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
            <p className="mt-4 text-sm leading-relaxed text-mist-400">
              No experiments yet. Finished ones are kept here, with every run, until you delete
              them.
            </p>
          )}
        </nav>

        <main id="content" className="min-w-0 flex-1">
          {offline ? (
            <div role="alert" className="max-w-3xl px-5 py-8 sm:px-8">
              <h2 className="font-display text-2xl text-mist-50">The engine is not running.</h2>
              <p className="mt-2 text-sm leading-relaxed text-mist-300">
                Experiments are run and kept by the engine on this machine, and it does not answer.
                Start GENESIS with Start-GENESIS.bat, then try again.
              </p>
              <Button className="mt-5" onClick={() => setRefresh((n) => n + 1)}>
                Try again
              </Button>
            </div>
          ) : selected === null ? (
            <Designer outcomes={outcomes} onSubmit={start} />
          ) : shown ? (
            <ResultView
              key={shown.id}
              detail={shown}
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
