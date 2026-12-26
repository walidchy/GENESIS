/** Transport controls and the recorded past: pick a moment and branch a new timeline from it. */
import { useState } from 'react';

import { ChartLegend, TimeChart, type TimeSeries } from '../../../components/charts/TimeChart';
import { Button } from '../../../components/ui/Button';
import { BranchIcon, PauseIcon, PlayIcon, ResetIcon, StepIcon } from '../../../components/ui/icons';
import type { EventKind, EventSpec, TimelineData } from '../../../types/api';
import { GRAZER_COLOR, HUNTER_COLOR } from '../chartColors';
import { EVENT_TOOLS } from '../events';
import { EVENT_LABEL } from '../notes';
import type { Simulation } from '../useSimulation';

const SPEEDS = [10, 30, 60, 120, 240, 480];

function populationSeries(timeline: TimelineData, split: boolean, original: boolean): TimeSeries[] {
  const { tick, population, hunters = [] } = timeline.series;
  const suffix = original ? ' (original)' : '';
  const key = original ? 'original-' : '';
  if (!split) {
    return [
      {
        key: `${key}population`,
        label: `Population${suffix}`,
        color: GRAZER_COLOR,
        ticks: tick,
        values: population,
        reference: original,
      },
    ];
  }
  return [
    {
      key: `${key}grazers`,
      label: `Grazers${suffix}`,
      color: GRAZER_COLOR,
      ticks: tick,
      values: population.map((n, i) => n - (hunters[i] ?? 0)),
      reference: original,
    },
    {
      key: `${key}hunters`,
      label: `Hunters${suffix}`,
      color: HUNTER_COLOR,
      ticks: tick,
      values: hunters,
      reference: original,
    },
  ];
}

export function TimelineDock({ sim }: { sim: Simulation }) {
  const { live, timeline, original, summary } = sim;
  const [cursor, setCursor] = useState<number | null>(null);
  const [twist, setTwist] = useState<EventKind | ''>('');
  const [branching, setBranching] = useState(false);
  const running = (live?.status ?? summary?.status) === 'running';
  const split = summary?.predation ?? false;
  const series = [
    ...(original ? populationSeries(original, split, true) : []),
    ...(timeline ? populationSeries(timeline, split, false) : []),
  ];
  const marks = (timeline?.events ?? []).map((event) => ({
    tick: event.tick,
    label: `${EVENT_LABEL[event.kind]} at tick ${event.tick.toLocaleString('en-US')}`,
  }));
  const latest = timeline?.tick ?? 0;
  const picked = cursor === null ? null : Math.min(cursor, latest);

  const branch = async () => {
    if (picked === null) return;
    const tool = EVENT_TOOLS.find((t) => t.kind === twist);
    const event: EventSpec | undefined = tool?.spec;
    setBranching(true);
    await sim.branch(picked, event);
    setBranching(false);
    setCursor(null);
    setTwist('');
  };

  return (
    <section
      aria-label="Time"
      className="panel pointer-events-auto flex flex-col gap-2 px-3 py-2.5"
    >
      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant="primary"
          size="sm"
          icon={running ? <PauseIcon size={16} /> : <PlayIcon size={16} />}
          onClick={running ? sim.pause : sim.play}
        >
          {running ? 'Pause' : 'Play'}
        </Button>
        <Button size="sm" icon={<StepIcon size={16} />} onClick={sim.step} disabled={running}>
          Step
        </Button>
        <Button size="sm" variant="ghost" icon={<ResetIcon size={16} />} onClick={sim.reset}>
          Reset
        </Button>
        <label className="flex items-center gap-1.5 text-xs text-mist-300">
          <span className="sr-only sm:not-sr-only">Speed</span>
          <select
            value={summary?.speed ?? 30}
            onChange={(event) => sim.setSpeed(Number(event.target.value))}
            className="h-8 rounded-lg border border-abyss-500 bg-abyss-800 px-1.5 text-xs text-mist-100"
          >
            {SPEEDS.map((speed) => (
              <option key={speed} value={speed}>
                {speed} ticks/s
              </option>
            ))}
          </select>
        </label>
        {/* Two elements, not one: read as one run of text, "tick 1" and "600 ticks/s" became
            "tick 1600 ticks/s" for a screen reader and for anything copied from the page. */}
        <p className="data text-xs text-mist-300">
          tick {(live?.tick ?? summary?.tick ?? 0).toLocaleString('en-US')}
        </p>
        {running && live && live.rate > 0 && (
          <p className="data text-xs text-mist-400">{Math.round(live.rate)} ticks/s measured</p>
        )}
        <div className="ml-auto hidden md:block">
          <ChartLegend series={series} />
        </div>
      </div>

      <TimeChart
        className="h-24"
        label="Population over time. Click to pick a past moment."
        series={series}
        marks={marks}
        cursor={picked}
        onPick={(tick) => setCursor(Math.min(tick, latest))}
      />

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <label className="flex min-w-40 flex-1 items-center gap-2 text-mist-300">
          <span className="sr-only">Moment to branch from</span>
          <input
            type="range"
            min={timeline?.origin ?? 0}
            max={Math.max(1, latest)}
            value={picked ?? latest}
            disabled={!timeline || latest === 0}
            onChange={(event) => setCursor(Number(event.target.value))}
            className="h-1 w-full accent-lumen-400"
          />
        </label>
        {picked === null ? (
          <p className="text-mist-400">Pick a past moment to branch a new timeline from it.</p>
        ) : (
          <>
            <label className="flex items-center gap-1.5 text-mist-200">
              From tick <span className="data text-mist-50">{picked.toLocaleString('en-US')}</span>,
              with
              <select
                value={twist}
                onChange={(event) => setTwist(event.target.value as EventKind | '')}
                className="h-8 rounded-lg border border-abyss-500 bg-abyss-800 px-1.5 text-xs text-mist-100"
              >
                <option value="">nothing changed</option>
                {EVENT_TOOLS.map((tool) => (
                  <option key={tool.kind} value={tool.kind}>
                    a {tool.label.toLowerCase()}
                  </option>
                ))}
              </select>
            </label>
            <Button
              size="sm"
              variant="primary"
              icon={<BranchIcon size={15} />}
              disabled={branching}
              onClick={() => void branch()}
            >
              {branching ? 'Rebuilding…' : 'Branch'}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setCursor(null)}>
              Cancel
            </Button>
          </>
        )}
      </div>
    </section>
  );
}
