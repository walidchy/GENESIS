/** One experiment: its progress while it runs, then the runs, the statistics and their meaning. */
import { useState } from 'react';

import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { buttonClass } from '../../components/ui/buttonClass';
import { usePolling } from '../../hooks/usePolling';
import { experimentsApi } from '../../services/experiments';
import type { Assumption, Band, ExperimentDetail, TestResult } from '../../types/experiments';
import { BandChart } from './BandChart';
import { conditionColor, formatP, formatValue, measuredOutcomes } from './design';
import { StripPlot } from './StripPlot';
import { SurvivalChart } from './SurvivalChart';

const SERIES: [string, string][] = [
  ['population', 'Population'],
  ['hunters', 'Hunters'],
  ['food', 'Food pellets'],
  ['mean_pairwise_distance', 'Genetic diversity'],
  ['size', 'Mean body size'],
  ['max_speed', 'Mean top speed'],
  ['sensor_range', 'Mean sight'],
  ['metabolic_efficiency', 'Mean metabolic efficiency'],
  ['lifespan', 'Mean inherited lifespan'],
  ['thermal_tolerance', 'Mean thermal tolerance'],
  ['carnivory', 'Mean carnivory'],
];
const STATUS_TONE = {
  queued: 'neutral',
  running: 'lumen',
  finished: 'moss',
  failed: 'alarm',
  cancelled: 'neutral',
  interrupted: 'ember',
} as const;
const ASSUMPTION_TONE: Record<Assumption['status'], 'neutral' | 'moss' | 'ember' | 'alarm'> = {
  required: 'ember',
  unverified: 'neutral',
  plausible: 'moss',
  violated: 'alarm',
  'not required': 'neutral',
};
const SELECT =
  'h-9 rounded-md border border-abyss-500 bg-abyss-800 px-2 text-sm text-mist-50 hover:border-abyss-400';

const ASKING = 'flex basis-full flex-wrap items-center gap-2 text-xs text-mist-200';

function testLine(test: TestResult): string {
  const df = test.df.length ? `(${test.df.map((d) => formatValue(d)).join(', ')})` : '';
  const effect =
    test.effect && test.effect_size !== null
      ? `, ${test.effect} = ${formatValue(test.effect_size)}`
      : '';
  return `${test.test}${df ? ` ${df}` : ''}: statistic ${formatValue(test.statistic)}, ${formatP(test.p_value)}${effect}`;
}

export function ResultView({
  detail,
  onCancel,
  onDelete,
}: {
  detail: ExperimentDetail;
  onCancel: () => void;
  onDelete: () => void;
}) {
  const { spec, result } = detail;
  const [outcomeKey, setOutcomeKey] = useState(spec.primary_outcome);
  const [alpha, setAlpha] = useState(0.05);
  const [paired, setPaired] = useState(false);
  const [seriesKey, setSeriesKey] = useState('population');
  // Deleting is asked twice, in place: one click used to remove an experiment and every run.
  const [asking, setAsking] = useState(false);
  const canCompare = Boolean(result) && spec.conditions.length > 1 && spec.seeds.length > 1;
  const pairable = spec.conditions.length === 2;
  const report = usePolling(
    canCompare ? `${detail.id}/${outcomeKey}/${alpha}/${paired && pairable}` : null,
    (signal) =>
      experimentsApi.compare(
        detail.id,
        { outcome: outcomeKey, alpha, paired: paired && pairable },
        signal,
      ),
    120_000,
  );
  // A result is read with the outcomes its own engine measured and described, not today's list.
  const measured = result ? measuredOutcomes(result) : [];
  const outcome = measured.find((o) => o.key === outcomeKey);
  const active = detail.status === 'queued' || detail.status === 'running';
  const share = detail.runs_total ? detail.runs_done / detail.runs_total : 0;
  const comparison = report?.comparison;
  const anyExtinct = report?.survival.table.some((row) => (row[1] ?? 0) > 0) ?? false;

  return (
    <article className="space-y-8 px-5 py-8 sm:px-8">
      <header className="space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="font-display text-2xl text-mist-50">{detail.name}</h2>
          <Badge tone={STATUS_TONE[detail.status]}>{detail.status}</Badge>
        </div>
        {spec.question && <p className="max-w-3xl text-base text-mist-100">{spec.question}</p>}
        {spec.hypothesis && (
          <p className="max-w-3xl text-sm text-mist-300">
            <span className="text-mist-400">Hypothesis, written before the runs: </span>
            {spec.hypothesis}
          </p>
        )}
        <p className="text-xs text-mist-400">
          {spec.conditions.length} conditions × {spec.seeds.length} seeds ×{' '}
          {spec.ticks.toLocaleString('en')} ticks
          {spec.preset ? `, starting from ${spec.preset}` : ''}
        </p>
      </header>

      {active && (
        <section className="panel space-y-3 p-5">
          <div className="flex items-center justify-between gap-3 text-sm text-mist-100">
            <span>
              {detail.status === 'queued' ? 'Waiting for its turn' : 'Running'}: {detail.runs_done}{' '}
              of {detail.runs_total} runs finished
            </span>
            <Button size="sm" variant="danger" onClick={onCancel}>
              Cancel
            </Button>
          </div>
          <div
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={detail.runs_total}
            aria-valuenow={detail.runs_done}
            className="h-1.5 overflow-hidden rounded-full bg-abyss-600"
          >
            <div
              className="h-full origin-left bg-lumen-400 transition-transform duration-300"
              style={{ transform: `scaleX(${share})` }}
            />
          </div>
          <p className="text-xs text-mist-400">
            Every run is a separate headless world in its own process. You can leave this page.
          </p>
        </section>
      )}

      {!active && !result && (
        <section className="panel space-y-3 p-5 text-sm text-mist-200">
          <p>
            {detail.status === 'cancelled'
              ? 'This experiment was cancelled before it finished, so it has no result.'
              : (detail.error ?? 'This experiment has no result.')}
          </p>
          <Button size="sm" variant="danger" onClick={onDelete}>
            Delete
          </Button>
        </section>
      )}

      {result && (
        <>
          <section className="space-y-4">
            <div className="flex flex-wrap items-end gap-3">
              <label className="text-xs text-mist-300">
                <span className="mb-1 block">Outcome</span>
                <select
                  className={SELECT}
                  value={outcomeKey}
                  onChange={(event) => setOutcomeKey(event.target.value)}
                >
                  {measured.map((o) => (
                    <option key={o.key} value={o.key}>
                      {o.label}
                      {o.key === spec.primary_outcome ? ' (declared)' : ''}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-xs text-mist-300">
                <span className="mb-1 block">Significance level α</span>
                <select
                  className={SELECT}
                  value={alpha}
                  onChange={(event) => setAlpha(Number(event.target.value))}
                >
                  {[0.1, 0.05, 0.01, 0.001].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              {pairable && (
                <label className="flex h-9 items-center gap-2 text-xs text-mist-200">
                  <input
                    type="checkbox"
                    checked={paired}
                    onChange={(event) => setPaired(event.target.checked)}
                  />
                  Compare seed by seed (paired)
                </label>
              )}
            </div>
            {outcome && <p className="text-xs text-mist-300">{outcome.description}</p>}
            {outcomeKey !== spec.primary_outcome && (
              <p className="text-xs text-ember-300">
                This is not the outcome declared before the runs. Looking at many outcomes and
                reporting the one that differs inflates false positives: treat it as exploration.
              </p>
            )}
            <div className="panel p-4">
              <StripPlot
                label={`${outcome?.label ?? outcomeKey} of every run, by condition`}
                unit={outcome?.unit ?? ''}
                rows={result.conditions.flatMap((condition, i) => {
                  // Only what was recorded is drawn: a missing value is left out, never a zero.
                  const summary = condition.outcomes[outcomeKey];
                  if (!summary) return [];
                  const runs = result.runs.flatMap((run) => {
                    const value = run.outcomes[outcomeKey];
                    return run.condition === condition.label && value !== undefined
                      ? [{ seed: run.seed, value }]
                      : [];
                  });
                  return [{ label: condition.label, color: conditionColor(i), summary, runs }];
                })}
              />
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[34rem] text-left text-sm">
                <thead className="label">
                  <tr>
                    {['Condition', 'Runs', 'Mean', '95% CI', 'SD', 'Median', 'Extinct'].map((h) => (
                      <th key={h} className="px-2 py-2 font-normal">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="text-mist-100">
                  {result.conditions.map((condition) => {
                    const s = condition.outcomes[outcomeKey];
                    if (!s) return null;
                    return (
                      <tr key={condition.label} className="border-t border-abyss-600/60">
                        <td className="px-2 py-2 font-sans">{condition.label}</td>
                        <td className="px-2 py-2">{s.n}</td>
                        <td className="px-2 py-2">{formatValue(s.mean)}</td>
                        <td className="px-2 py-2">
                          {formatValue(s.ci_low)} to {formatValue(s.ci_high)}
                        </td>
                        <td className="px-2 py-2">{formatValue(s.sd)}</td>
                        <td className="px-2 py-2">{formatValue(s.median)}</td>
                        <td className="px-2 py-2">
                          {condition.extinctions} of {condition.runs}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {comparison && report && (
            <section className="panel space-y-5 p-5">
              <h3 className="section-title">What the runs show</h3>
              <p className="text-base leading-relaxed text-mist-50">{comparison.interpretation}</p>
              {comparison.cautions.length > 0 && (
                <ul className="space-y-1.5 rounded-md border border-ember-500/40 bg-ember-500/10 px-3.5 py-2.5 text-sm text-ember-300">
                  {comparison.cautions.map((caution) => (
                    <li key={caution}>{caution}</li>
                  ))}
                </ul>
              )}
              <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-[9rem_1fr]">
                <dt className="text-mist-400">Null hypothesis</dt>
                <dd className="text-mist-100">{comparison.hypotheses.null}</dd>
                <dt className="text-mist-400">Alternative</dt>
                <dd className="text-mist-100">{comparison.hypotheses.alternative}</dd>
                <dt className="text-mist-400">Decision at α = {comparison.alpha}</dt>
                <dd className="text-mist-100">{comparison.decision}</dd>
                <dt className="text-mist-400">Test</dt>
                <dd className="text-xs leading-relaxed text-mist-100">
                  {testLine(comparison.primary)}
                  {comparison.primary.estimate !== null && comparison.primary.ci_low !== null && (
                    <>
                      <br />
                      difference {formatValue(comparison.primary.estimate)}, 95% CI{' '}
                      {formatValue(comparison.primary.ci_low)} to{' '}
                      {formatValue(comparison.primary.ci_high ?? 0)}
                    </>
                  )}
                </dd>
                {comparison.check && (
                  <>
                    <dt className="text-mist-400">Rank-based check</dt>
                    <dd className="text-xs text-mist-100">{testLine(comparison.check)}</dd>
                  </>
                )}
                {!anyExtinct && (
                  <>
                    <dt className="text-mist-400">Survival</dt>
                    <dd className="text-mist-100">{report.survival.interpretation}</dd>
                  </>
                )}
              </dl>
              <div>
                <h4 className="mb-2 text-xs font-medium text-mist-300">Assumptions</h4>
                <ul className="space-y-2 text-sm">
                  {comparison.assumptions.map((assumption) => (
                    <li key={assumption.name} className="flex flex-wrap items-baseline gap-x-2">
                      <Badge tone={ASSUMPTION_TONE[assumption.status]}>{assumption.status}</Badge>
                      <span className="text-mist-100">{assumption.name}.</span>
                      <span className="text-mist-400">{assumption.detail}</span>
                    </li>
                  ))}
                </ul>
              </div>
              {comparison.pairwise.length > 0 && (
                <div className="overflow-x-auto">
                  <h4 className="mb-2 text-xs font-medium text-mist-300">
                    Every pair, Welch&apos;s t-test with Holm&apos;s correction
                  </h4>
                  <table className="w-full min-w-[30rem] text-left text-sm">
                    <thead className="label">
                      <tr>
                        {['Pair', 'Difference', '95% CI', "Hedges' g", 'Adjusted p'].map((h) => (
                          <th key={h} className="px-2 py-1.5 font-normal">
                            {h}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="text-mist-100">
                      {comparison.pairwise.map((pair) => (
                        <tr key={`${pair.a}-${pair.b}`} className="border-t border-abyss-600/60">
                          <td className="px-2 py-1.5 font-sans">
                            {pair.a} vs {pair.b}
                          </td>
                          <td className="px-2 py-1.5">{formatValue(pair.difference)}</td>
                          <td className="px-2 py-1.5">
                            {formatValue(pair.ci_low)} to {formatValue(pair.ci_high)}
                          </td>
                          <td className="px-2 py-1.5">{formatValue(pair.effect_size)}</td>
                          <td className="px-2 py-1.5">
                            {formatP(pair.p_adjusted).replace(/^p (= )?/, '')}
                            {pair.significant ? ' *' : ''}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}

          {report && anyExtinct && (
            <section className="panel space-y-4 p-5">
              <div>
                <h3 className="section-title">Survival of the runs</h3>
                <p className="mt-2 text-sm text-mist-100">{report.survival.interpretation}</p>
              </div>
              <SurvivalChart
                horizon={report.survival.horizon}
                series={report.survival.labels.flatMap((label, i) => {
                  const curve = report.survival.curves[label];
                  return curve ? [{ label, color: conditionColor(i), curve }] : [];
                })}
              />
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs text-mist-400">
                    <tr>
                      <th className="py-1.5 pr-4 font-normal">Condition</th>
                      <th className="py-1.5 pr-4 text-right font-normal">Runs extinct</th>
                      <th className="py-1.5 pr-4 text-right font-normal">Median tick</th>
                      <th className="py-1.5 text-right font-normal">Mean ticks alive</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.survival.labels.map((label) => {
                      const curve = report.survival.curves[label];
                      if (!curve) return null;
                      return (
                        <tr key={label} className="border-t border-abyss-600/60">
                          <td className="py-1.5 pr-4 text-mist-100">{label}</td>
                          <td className="py-1.5 pr-4 text-right text-mist-100">
                            {curve.observed} of {curve.n}
                          </td>
                          <td className="py-1.5 pr-4 text-right text-mist-100">
                            {curve.median === null
                              ? 'over half survived'
                              : formatValue(curve.median)}
                          </td>
                          <td className="py-1.5 text-right text-mist-100">
                            {formatValue(curve.restricted_mean)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <p className="text-xs text-mist-400">
                Kaplan–Meier estimate. A run that was still alive at its last tick counts as lasting
                at least that long, not as an extinction.
              </p>
            </section>
          )}

          {report?.dynamics && (
            <section className="panel space-y-4 p-5">
              <div>
                <h3 className="section-title">
                  Hunters and grazers against the Lotka–Volterra model
                </h3>
                <p className="mt-2 text-sm text-mist-100">{report.dynamics.interpretation}</p>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs text-mist-400">
                    <tr>
                      <th className="py-1.5 pr-4 font-normal">Condition</th>
                      <th className="py-1.5 pr-4 text-right font-normal">Both alive at the end</th>
                      <th className="py-1.5 pr-4 text-right font-normal">Grazers lost</th>
                      <th className="py-1.5 pr-4 text-right font-normal">Hunters lost</th>
                      <th className="py-1.5 pr-4 text-right font-normal">Model&rsquo;s signs</th>
                      <th className="py-1.5 pr-4 text-right font-normal">R² grazers</th>
                      <th className="py-1.5 pr-4 text-right font-normal">R² hunters</th>
                      <th className="py-1.5 text-right font-normal">Cycles</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.dynamics.conditions.map((c) => (
                      <tr key={c.label} className="border-t border-abyss-600/60">
                        <td className="py-1.5 pr-4 text-mist-100">{c.label}</td>
                        <td className="py-1.5 pr-4 text-right text-mist-100">
                          {c.coexisted} of {c.runs}
                        </td>
                        <td className="py-1.5 pr-4 text-right text-mist-100">{c.grazers_lost}</td>
                        <td className="py-1.5 pr-4 text-right text-mist-100">{c.hunters_lost}</td>
                        <td className="py-1.5 pr-4 text-right text-mist-100">
                          {c.consistent} of {c.fitted}
                        </td>
                        <td className="py-1.5 pr-4 text-right text-mist-100">
                          {c.median_r2_grazers === null ? '–' : formatValue(c.median_r2_grazers)}
                        </td>
                        <td className="py-1.5 pr-4 text-right text-mist-100">
                          {c.median_r2_hunters === null ? '–' : formatValue(c.median_r2_hunters)}
                        </td>
                        <td className="py-1.5 text-right text-mist-100">{c.cycles}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <ul className="list-disc space-y-1 pl-5 text-xs text-mist-400">
                {report.dynamics.cautions.map((caution) => (
                  <li key={caution}>{caution}</li>
                ))}
              </ul>
            </section>
          )}

          <section className="space-y-3">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <h3 className="section-title">Over time</h3>
              <select
                aria-label="Quantity over time"
                className={SELECT}
                value={seriesKey}
                onChange={(event) => setSeriesKey(event.target.value)}
              >
                {/* A result stored by an earlier engine may lack a series recorded since. */}
                {SERIES.filter(([key]) => key in (result.conditions[0]?.series ?? {})).map(
                  ([key, label]) => (
                    <option key={key} value={key}>
                      {label}
                    </option>
                  ),
                )}
              </select>
            </div>
            <div className="panel p-4">
              <BandChart
                label={`${SERIES.find(([key]) => key === seriesKey)?.[1] ?? seriesKey} over time, mean of each condition`}
                ticks={result.conditions[0]?.series.tick ?? []}
                series={result.conditions.map((condition, i) => ({
                  label: condition.label,
                  color: conditionColor(i),
                  band: condition.series[seriesKey] as Band,
                }))}
              />
            </div>
          </section>

          <footer className="space-y-3 border-t border-abyss-600/60 pt-5">
            <p className="text-xs leading-relaxed text-mist-400">
              engine {result.provenance.engine_version}
              {result.provenance.git_commit
                ? `, commit ${result.provenance.git_commit.slice(0, 7)}`
                : ''}
              {result.provenance.source_modified ? ' with uncommitted changes' : ''}, NumPy{' '}
              {result.provenance.numpy}, Python {result.provenance.python},{' '}
              {result.provenance.workers} workers, {formatValue(result.provenance.wall_seconds)} s,
              finished {result.provenance.finished_at.replace('T', ' ').slice(0, 16)} UTC
            </p>
            <div className="flex flex-wrap gap-2">
              <a
                className={buttonClass('secondary', 'sm')}
                href={experimentsApi.reportUrl(detail.id, alpha, paired && pairable)}
                target="_blank"
                rel="noreferrer"
              >
                Printable report
              </a>
              <a
                className={buttonClass('secondary', 'sm')}
                href={experimentsApi.exportUrl(detail.id, 'csv')}
                download
              >
                One row per run (CSV)
              </a>
              <a
                className={buttonClass('secondary', 'sm')}
                href={experimentsApi.exportUrl(detail.id, 'json')}
                download
              >
                Full record (JSON)
              </a>
              {asking ? (
                <p role="group" aria-label="Delete this experiment" className={ASKING}>
                  Delete this experiment and its {detail.runs_total} runs? They cannot be brought
                  back.
                  <Button size="sm" variant="danger" onClick={onDelete}>
                    Delete it
                  </Button>
                  <Button size="sm" variant="ghost" autoFocus onClick={() => setAsking(false)}>
                    Keep it
                  </Button>
                </p>
              ) : (
                <Button size="sm" variant="danger" onClick={() => setAsking(true)}>
                  Delete
                </Button>
              )}
            </div>
          </footer>
        </>
      )}
    </article>
  );
}
