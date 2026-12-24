/**
 * The live laboratory: watch a founding population forage, reproduce, die and evolve. The world
 * renders authoritative frames streamed from the backend; nothing here scripts behaviour.
 */
import { Link } from 'react-router';

import { GenesisMark } from '../../components/brand/GenesisMark';
import { Badge, StatusDot, type Tone } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Panel, Stat } from '../../components/ui/Panel';
import { WorldCanvas } from './WorldCanvas';
import { useSimulation } from './useSimulation';

const SPEEDS = [30, 60, 120, 240];

const STATUS_TONE: Record<string, Tone> = {
  running: 'lumen',
  paused: 'neutral',
  stopped: 'ember',
};

export function SimulationPage() {
  const sim = useSimulation();
  const { summary, metrics, presets, preset } = sim;
  const running = summary?.status === 'running';
  const extinct = summary?.status === 'stopped' && (metrics?.population ?? 0) === 0;
  const question = presets.find((p) => p.slug === preset)?.question;

  return (
    <main className="mx-auto flex w-full max-w-[1400px] flex-1 flex-col gap-4 px-4 py-6 lg:px-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex min-w-0 items-center gap-3">
          <Link to="/" aria-label="GENESIS home" className="shrink-0">
            <GenesisMark size={34} />
          </Link>
          <div className="min-w-0">
            <p className="eyebrow">Live simulation</p>
            <h1 className="font-display text-2xl text-mist-50">
              {summary?.name ?? 'GENESIS world'}
            </h1>
            {question && <p className="mt-1 max-w-2xl text-sm text-mist-400">{question}</p>}
          </div>
        </div>
        <label className="flex items-center gap-2 text-sm text-mist-300">
          Preset
          <select
            value={preset}
            onChange={(event) => sim.choosePreset(event.target.value)}
            className="h-9 rounded-lg border border-abyss-500 bg-abyss-800 px-2 text-sm text-mist-100"
          >
            {presets.map((p) => (
              <option key={p.slug} value={p.slug}>
                {p.title}
              </option>
            ))}
          </select>
        </label>
      </header>

      {sim.error && (
        <p className="rounded-lg border border-alarm-500/40 bg-alarm-500/10 px-4 py-2 text-sm text-alarm-400">
          {sim.error}
        </p>
      )}

      <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[1fr_320px]">
        <div className="flex min-h-[380px] flex-col gap-3">
          <div className="flex-1">
            <WorldCanvas world={sim.world} frameRef={sim.frameRef} />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="primary" onClick={() => (running ? sim.pause() : sim.play())}>
              {running ? 'Pause' : 'Play'}
            </Button>
            <Button onClick={sim.step} disabled={running}>
              Step
            </Button>
            <Button variant="ghost" onClick={sim.reset}>
              Reset
            </Button>
            <label className="ml-auto flex items-center gap-2 text-xs text-mist-400">
              Speed
              <select
                value={summary?.speed ?? 30}
                onChange={(event) => sim.setSpeed(Number(event.target.value))}
                className="h-8 rounded-lg border border-abyss-500 bg-abyss-800 px-2 text-xs text-mist-100"
              >
                {SPEEDS.map((s) => (
                  <option key={s} value={s}>
                    {s}/s
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>

        <Panel
          eyebrow={`Tick ${metrics?.tick ?? summary?.tick ?? 0}`}
          title="Population"
          actions={
            <Badge
              tone={extinct ? 'alarm' : (STATUS_TONE[summary?.status ?? 'paused'] ?? 'neutral')}
            >
              <StatusDot tone={running ? 'lumen' : 'neutral'} live={running} />
              {extinct ? 'extinct' : (summary?.status ?? 'paused')}
            </Badge>
          }
          bodyClassName="p-4 grid grid-cols-2 gap-x-4 gap-y-5"
        >
          <Stat label="Population" value={metrics?.population ?? 0} />
          <Stat label="Food" value={metrics?.food ?? 0} />
          <Stat label="Births" value={metrics?.births ?? 0} tone="text-moss-400" />
          <Stat label="Deaths" value={metrics?.deaths ?? 0} tone="text-alarm-400" />
          <Stat
            label="Generation"
            value={metrics?.max_generation ?? 0}
            hint="Highest generation alive"
          />
          <Stat label="Lineages" value={metrics?.lineages ?? 0} hint="Founding lines still alive" />
          <Stat
            label="Diversity"
            value={(metrics?.mean_pairwise_distance ?? 0).toFixed(3)}
            hint="Mean pairwise genetic distance"
          />
          <Stat
            label="Mean energy"
            value={`${Math.round((metrics?.mean_energy ?? 0) * 100)}%`}
            tone="text-lumen-300"
          />
          <Stat label="Controller" value={summary?.controller ?? '—'} />
          <Stat label="Mean age" value={Math.round(metrics?.mean_age ?? 0)} unit="ticks" />
        </Panel>
      </div>
    </main>
  );
}
