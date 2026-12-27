/**
 * The live laboratory: a full-screen world with instruments around it. The world renders
 * authoritative frames streamed from the backend; nothing here scripts behaviour.
 */
import { useCallback, useEffect, useEffectEvent, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router';

import { GenesisMark } from '../../components/brand/GenesisMark';
import { NoticePage } from '../../components/layout/NoticePage';
import { Badge, StatusDot } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { buttonClass } from '../../components/ui/buttonClass';
import { Kbd } from '../../components/ui/Stat';
import { EyeIcon, HomeIcon, OpenIcon, SaveIcon } from '../../components/ui/icons';
import { usePolling } from '../../hooks/usePolling';
import { useSize } from '../../hooks/useSize';
import { cx } from '../../lib/cx';
import { api } from '../../services/api';
import { carriedWorld } from './carried';
import { choose, neighbour, type Choice } from './choose';
import { EVENT_TOOLS, type EventTool } from './events';
import { EVENT_LABEL } from './notes';
import { OrganismPanel } from './panels/OrganismPanel';
import { SpeciesPanel } from './panels/SpeciesPanel';
import { TimelineDock } from './panels/TimelineDock';
import { VitalsPanel } from './panels/VitalsPanel';
import { NO_MEMORY_COLOR, RAMPS, type ColorMode } from './scene/colors';
import type { SceneStats } from './scene/WorldScene';
import { OFFLINE, useSimulation } from './useSimulation';
import { WorldView, type WorldViewHandle } from './WorldView';

type Tab = 'vitals' | 'species' | 'organism';
const TABS: [Tab, string][] = [
  ['vitals', 'World'],
  ['species', 'Tree of life'],
  ['organism', 'Organism'],
];
const MODES: [ColorMode, string][] = [
  ['species', 'Species'],
  ['energy', 'Energy'],
  ['diet', 'Diet'],
  ['health', 'Health'],
  ['generation', 'Generation'],
];
/** Offered only in a world where organisms have memory. */
const MEMORY_MODE: [ColorMode, string] = ['memory', 'Memory'];

function shortcuts(modes: number): [string, string][] {
  return [
    ['Space', 'play or pause'],
    ['.', 'one step'],
    [`1–${modes}`, 'colour by'],
    ['N  P', 'the organism born next, or the one before'],
    ['F', 'follow the selected organism'],
    ['R', 'reset the camera'],
    ['H', 'hide the instruments'],
    ['Esc', 'cancel or deselect'],
  ];
}

const TOOL_BUTTON =
  'grid size-9 place-items-center rounded-md text-mist-200 transition hover:bg-abyss-600/80 hover:text-lumen-200 active:scale-[0.97]';

export function SimulationPage() {
  // Coming from the home page, the lab carries on with the world that page was showing.
  const carried = carriedWorld(useLocation().state);
  const sim = useSimulation(carried?.preset, { adopt: carried?.id });
  const { live, summary, universes, presets, preset } = sim;
  const sessionId = summary?.id ?? null;
  const viewRef = useRef<WorldViewHandle>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const [tab, setTab] = useState<Tab>('vitals');
  const [mode, setMode] = useState<ColorMode>('species');
  const [selected, setSelected] = useState<number | null>(null);
  const [species, setSpecies] = useState<number | null>(null);
  const [following, setFollowing] = useState(false);
  const [placing, setPlacing] = useState<EventTool | null>(null);
  const [hidden, setHidden] = useState(false);
  const [help, setHelp] = useState(false);
  const [panelOpen, setPanelOpen] = useState(() => window.innerWidth >= 1024);
  const [dockRef, dock] = useSize<HTMLDivElement>();
  const [stats, setStats] = useState<SceneStats | null>(null);
  const [flat, setFlat] = useState(false);

  // A selection belongs to one timeline; ids mean something else in another world.
  const [seenSession, setSeenSession] = useState(sessionId);
  if (seenSession !== sessionId) {
    setSeenSession(sessionId);
    setSelected(null);
    setSpecies(null);
    setFollowing(false);
    setPlacing(null);
  }

  const tree = usePolling(
    sessionId,
    (signal) => api.species(sessionId ?? '', signal),
    tab === 'species' ? 1500 : 4000,
  );
  const report = usePolling(
    sessionId !== null && selected !== null ? `${sessionId}/${selected}` : null,
    (signal) => api.organism(sessionId ?? '', selected ?? 0, signal),
    220,
  );

  const select = useCallback((id: number | null) => {
    setSelected(id);
    if (id === null) {
      setFollowing(false);
    } else {
      setTab('organism');
      setPanelOpen(true);
    }
  }, []);

  const { frameRef } = sim;
  const pick = (choice: Choice) => {
    const frame = frameRef.current;
    if (frame) select(choose(frame.organisms, choice));
  };
  const walk = (step: 1 | -1) => {
    const frame = frameRef.current;
    const next = frame ? neighbour(frame.organisms, selected, step) : null;
    if (next !== null) select(next);
  };

  const place = (x: number, y: number) => {
    if (!placing) return;
    sim.trigger({ ...placing.spec, x, y });
    setPlacing(null);
  };

  useEffect(() => {
    const timer = window.setInterval(() => setStats(viewRef.current?.stats() ?? null), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const remembering = sim.world?.memory ?? null;
  const modes = remembering ? [...MODES, MEMORY_MODE] : MODES;
  // A world without memory has nothing to colour by it.
  const colourBy: ColorMode = mode === 'memory' && !remembering ? 'species' : mode;

  const status = live?.status ?? summary?.status ?? 'paused';
  const running = status === 'running';
  const extinct = status === 'stopped' && (live?.metrics.population ?? 0) === 0 && live !== null;

  // A key acts on what the page shows at that moment. The browser delivers it to the window
  // and not through React, so a listener put back after every render could still be the one
  // of the render before: on a busy machine, Space pressed as soon as the page said "paused"
  // was answered with another pause. An effect event is brought up to date with the page.
  const onKey = useEffectEvent((event: KeyboardEvent) => {
    const { target } = event;
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const typing = target instanceof Element && target.closest('input, select, textarea');
    if (typing) return;
    const digit = Number(event.key);
    if (event.key === ' ') {
      event.preventDefault();
      if (running) sim.pause();
      else sim.play();
    } else if (event.key === '.' && !running) sim.step();
    else if (digit >= 1 && digit <= modes.length) setMode(modes[digit - 1]?.[0] ?? 'species');
    else if (event.key === 'n' || event.key === 'N') walk(1);
    else if (event.key === 'p' || event.key === 'P') walk(-1);
    else if (event.key === 'r' || event.key === 'R') viewRef.current?.resetView();
    else if ((event.key === 'f' || event.key === 'F') && selected !== null)
      setFollowing((on) => !on);
    else if (event.key === 'h' || event.key === 'H') setHidden((on) => !on);
    else if (event.key === '?') setHelp((on) => !on);
    else if (event.key === 'Escape') {
      if (help) setHelp(false);
      else if (placing) setPlacing(null);
      else if (hidden) setHidden(false);
      else select(null);
    }
  });
  useEffect(() => {
    const listener = (event: KeyboardEvent) => onKey(event);
    window.addEventListener('keydown', listener);
    return () => window.removeEventListener('keydown', listener);
  }, []);

  const question = presets.find((p) => p.slug === preset)?.question;
  const sight = report?.genes?.find((gene) => gene.name === 'sensor_range')?.value ?? 0;
  const wide = window.innerWidth >= 900;
  const ramp = colourBy === 'species' ? null : RAMPS[colourBy];
  const climate = live?.climate;

  // No world was ever shown and none can be. Instruments full of zeros would read as data,
  // and their buttons would do nothing.
  if (sim.error === OFFLINE && !sim.world) {
    return (
      <NoticePage
        title="The engine is not running."
        actions={
          <>
            <Button variant="primary" size="lg" onClick={() => window.location.reload()}>
              Try again
            </Button>
            <Link to="/" className={buttonClass('secondary', 'lg')}>
              Back to the home page
            </Link>
          </>
        }
      >
        <p role="alert">
          The lab shows worlds that the engine computes on this machine, and the engine does not
          answer. Start GENESIS with Start-GENESIS.bat, then try again.
        </p>
      </NoticePage>
    );
  }

  return (
    <main className="fixed inset-0 overflow-hidden bg-abyss-950 select-none">
      <WorldView
        ref={viewRef}
        world={sim.world}
        frameRef={sim.frameRef}
        onFrame={sim.onFrame}
        sessionId={sessionId}
        mode={colourBy}
        selected={selected}
        species={species}
        senseRadius={report?.body ? sight : 0}
        memory={report?.body ? (report.memory ?? null) : null}
        following={following}
        placing={placing?.spec.radius ?? null}
        insets={{ right: panelOpen && !hidden && wide ? 380 : 0, bottom: hidden ? 0 : dock.height }}
        onSelect={select}
        onPlace={place}
        onFlat={setFlat}
      />

      {hidden && (
        <button
          type="button"
          onClick={() => setHidden(false)}
          className="absolute right-3 bottom-3 rounded-md bg-abyss-900/60 px-3 py-1.5 text-xs text-mist-300 hover:text-mist-50"
        >
          Show instruments
        </button>
      )}

      <div
        className={cx(
          'pointer-events-none absolute inset-0 flex flex-col gap-3 p-3',
          hidden && 'invisible',
        )}
      >
        <header className="flex flex-wrap items-start gap-3">
          <div className="panel pointer-events-auto flex min-w-0 items-center gap-3 px-3 py-2">
            <Link to="/" aria-label="GENESIS home" className="shrink-0">
              <GenesisMark size={30} />
            </Link>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h1 className="sr-only">{summary?.name ?? 'GENESIS world'}</h1>
                <select
                  aria-label="World"
                  value={preset}
                  onChange={(event) => sim.choosePreset(event.target.value)}
                  className="max-w-56 cursor-pointer rounded-md bg-abyss-850 pr-1 font-display text-lg text-mist-50"
                >
                  {preset === '' && <option value="">Restored world</option>}
                  {presets.map((p) => (
                    <option key={p.slug} value={p.slug} className="font-sans text-sm">
                      {p.title}
                    </option>
                  ))}
                </select>
                <Badge tone={extinct ? 'alarm' : running ? 'lumen' : 'neutral'}>
                  <StatusDot tone={extinct ? 'alarm' : running ? 'lumen' : 'neutral'} />
                  <span role="status" aria-label="State of the world">
                    {extinct ? 'extinct' : status}
                  </span>
                </Badge>
              </div>
              {question && (
                <p className="hidden max-w-md text-xs text-mist-300 sm:block">{question}</p>
              )}
            </div>
          </div>

          {universes.length > 1 && (
            <nav
              aria-label="Timelines"
              className="panel pointer-events-auto flex flex-wrap gap-1 p-1.5"
            >
              {universes.map((universe, i) => (
                <button
                  key={universe.id}
                  type="button"
                  aria-pressed={universe.id === sessionId}
                  onClick={() => sim.switchTo(universe.id)}
                  className={cx(
                    'rounded-md px-2.5 py-1.5 text-xs transition-colors',
                    universe.id === sessionId
                      ? 'bg-lumen-500/15 text-lumen-200'
                      : 'text-mist-300 hover:bg-abyss-600/70',
                  )}
                >
                  {i === 0 ? 'Original' : `Branch ${i}`}
                  {universe.branch_tick !== null && (
                    <span className="ml-1.5 text-mist-400">@{universe.branch_tick}</span>
                  )}
                </button>
              ))}
            </nav>
          )}

          {climate &&
            (climate.season !== null ||
              live.events.length > 0 ||
              live.waiting.length > 0 ||
              climate.light < 0.999) && (
              <div className="panel hidden items-center gap-3 px-3 py-2 text-xs text-mist-200 md:flex">
                {climate.season && <span className="capitalize">{climate.season}</span>}
                <span>
                  {climate.light > 0.75 ? 'day' : climate.light < 0.25 ? 'night' : 'twilight'}
                </span>
                {Math.abs(climate.temperature) >= 0.5 && (
                  <span>
                    {climate.temperature > 0 ? '+' : '−'}
                    {Math.abs(climate.temperature).toFixed(0)}°
                  </span>
                )}
                {live.events.map((event) => (
                  <Badge key={`${event.kind}-${event.ends}`} tone="ember">
                    {EVENT_LABEL[event.kind]}, {Math.max(0, event.ends - live.tick)} ticks left
                  </Badge>
                ))}
                {/* Asked for while the world stands still: nothing has happened yet. */}
                {live.waiting.map((kind, index) => (
                  <Badge key={`waiting-${kind}-${index}`}>
                    {EVENT_LABEL[kind]}, starts with the next tick
                  </Badge>
                ))}
              </div>
            )}

          <div className="panel pointer-events-auto ml-auto flex items-center gap-0.5 p-1">
            <button
              type="button"
              className={TOOL_BUTTON}
              title="Reset the camera (R)"
              aria-label="Reset the camera"
              onClick={() => viewRef.current?.resetView()}
            >
              <HomeIcon />
            </button>
            <button
              type="button"
              className={TOOL_BUTTON}
              title="Hide the instruments (H)"
              aria-label="Hide the instruments"
              onClick={() => setHidden(true)}
            >
              <EyeIcon />
            </button>
            {sessionId && (
              <a
                className={TOOL_BUTTON}
                title="Save this exact moment to a file"
                aria-label="Save this exact moment to a file"
                href={api.snapshotUrl(sessionId)}
                download
              >
                <SaveIcon />
              </a>
            )}
            <button
              type="button"
              className={TOOL_BUTTON}
              title="Open a saved moment"
              aria-label="Open a saved moment"
              onClick={() => fileRef.current?.click()}
            >
              <OpenIcon />
            </button>
            <input
              ref={fileRef}
              type="file"
              accept=".npz"
              hidden
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = '';
                if (file) void sim.restore(file);
              }}
            />
            <button
              type="button"
              className={TOOL_BUTTON}
              title="Keyboard shortcuts (?)"
              aria-label="Keyboard shortcuts"
              aria-expanded={help}
              onClick={() => setHelp((on) => !on)}
            >
              ?
            </button>
            <button
              type="button"
              aria-expanded={panelOpen}
              onClick={() => setPanelOpen((open) => !open)}
              className="h-9 rounded-md px-3 text-xs whitespace-nowrap text-mist-200 transition hover:bg-abyss-600/80 active:scale-[0.97]"
            >
              {panelOpen ? 'Close panel' : 'Open panel'}
            </button>
            <Link
              to="/experiments"
              title="Design experiments that repeat a world over many seeds"
              className="grid h-9 place-items-center rounded-md px-3 text-xs text-mist-200 transition hover:bg-abyss-600/80 hover:text-lumen-200 active:scale-[0.97]"
            >
              Experiments
            </Link>
          </div>
        </header>

        {sim.error && (
          <p
            role="alert"
            className="pointer-events-auto w-fit rounded-md border border-alarm-500/50 bg-abyss-900/95 px-4 py-2 text-sm text-alarm-400"
          >
            {sim.error}
          </p>
        )}
        {placing && (
          <p className="panel pointer-events-auto w-fit px-4 py-2 text-sm text-ember-300">
            {placing.label}: click the ground to choose the place, or press Esc to cancel.
          </p>
        )}
        {help && (
          <div className="panel pointer-events-auto w-fit px-4 py-3">
            <dl className="grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-1.5 text-xs text-mist-200">
              {shortcuts(modes.length).map(([key, meaning]) => (
                <div key={key} className="contents">
                  <dt>
                    <Kbd>{key}</Kbd>
                  </dt>
                  <dd>{meaning}</dd>
                </div>
              ))}
            </dl>
            <p className="mt-3 max-w-72 text-xs leading-relaxed text-mist-400">
              {flat
                ? 'The 3D view needs graphics acceleration, which this browser is not giving it, so the world is shown as a flat map. Click an organism to select it.'
                : 'Drag to orbit, right-drag to pan, scroll to zoom, click to select. Height shows how dry the ground is; it does not affect movement.'}
            </p>
            {!flat && (
              <p className="mt-2 max-w-72 text-xs leading-relaxed text-mist-400">
                The sea and the sky are scenery. The simulation ends at the line along the shore
                {sim.world?.boundary === 'wrap'
                  ? ', broken here because this world wraps round: what leaves on one side comes back on the other.'
                  : '.'}
              </p>
            )}
            {stats && (
              <p className="mt-2 text-2xs text-mist-400">
                {Math.round(stats.fps)} frames/s, {stats.drawCalls} draw calls,{' '}
                {Math.round(stats.triangles / 1000)}k triangles, quality {4 - stats.level} of 4
              </p>
            )}
          </div>
        )}

        <div className="flex min-h-0 flex-1 items-start justify-between gap-3">
          <div className="flex max-h-full flex-col gap-3 overflow-visible">
            <div
              role="group"
              aria-label="Disturb the world"
              className="panel pointer-events-auto flex w-fit flex-col gap-0.5 p-1"
            >
              {EVENT_TOOLS.map((tool) => (
                <button
                  key={tool.kind}
                  type="button"
                  aria-label={tool.label}
                  aria-pressed={placing?.kind === tool.kind}
                  title={`${tool.label}: ${tool.effect}`}
                  onClick={() => {
                    if (!tool.placed) sim.trigger(tool.spec);
                    else setPlacing(placing?.kind === tool.kind ? null : tool);
                  }}
                  className={cx(
                    TOOL_BUTTON,
                    placing?.kind === tool.kind && 'bg-ember-500/20 text-ember-300',
                  )}
                >
                  <tool.icon />
                </button>
              ))}
            </div>
            <div className="panel pointer-events-auto hidden w-48 px-3 py-2.5 text-xs sm:block">
              <label className="flex items-center justify-between gap-2 text-mist-300">
                Colour
                <select
                  value={colourBy}
                  onChange={(event) => setMode(event.target.value as ColorMode)}
                  className="h-7 rounded-md border border-abyss-500 bg-abyss-800 px-1 text-mist-100"
                >
                  {modes.map(([key, label]) => (
                    <option key={key} value={key}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              {ramp ? (
                <div className="mt-2">
                  <div
                    className="h-1.5 rounded-full"
                    style={{ background: `linear-gradient(90deg, ${ramp.stops.join(', ')})` }}
                  />
                  <div className="mt-1 flex justify-between text-2xs text-mist-300">
                    <span>{ramp.low}</span>
                    <span>{ramp.high}</span>
                  </div>
                  {colourBy === 'memory' && remembering && remembering.share < 1 && (
                    <p className="mt-1.5 flex items-center gap-1.5 text-2xs leading-snug text-mist-300">
                      <span
                        aria-hidden
                        className="size-2 shrink-0 rounded-full"
                        style={{ background: NO_MEMORY_COLOR }}
                      />
                      line founded without memory
                    </p>
                  )}
                </div>
              ) : (
                <p className="mt-1.5 text-2xs leading-snug text-mist-400">
                  One colour per genetic cluster. The tree of life names them.
                </p>
              )}
            </div>
          </div>

          {panelOpen && (
            <aside
              aria-label="Instruments"
              className="panel pointer-events-auto flex max-h-full w-[min(23rem,calc(100vw-5rem))] flex-col overflow-hidden"
            >
              <div role="tablist" className="flex shrink-0 border-b border-abyss-600/60 px-2">
                {TABS.map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    role="tab"
                    id={`tab-${key}`}
                    aria-selected={tab === key}
                    aria-controls="lab-panel"
                    onClick={() => setTab(key)}
                    className={cx(
                      '-mb-px border-b-2 px-3 py-2.5 text-xs font-medium transition-colors',
                      tab === key
                        ? 'border-lumen-400 text-mist-50'
                        : 'border-transparent text-mist-400 hover:text-mist-100',
                    )}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <div
                role="tabpanel"
                id="lab-panel"
                aria-labelledby={`tab-${tab}`}
                className="min-h-0 flex-1 overflow-y-auto"
              >
                {tab === 'vitals' && (
                  <VitalsPanel
                    live={live}
                    timeline={sim.timeline}
                    tree={tree}
                    memory={remembering}
                  />
                )}
                {tab === 'species' && (
                  <SpeciesPanel tree={tree} highlighted={species} onHighlight={setSpecies} />
                )}
                {tab === 'organism' && (
                  <OrganismPanel
                    report={report}
                    following={following}
                    populated={(live?.metrics.population ?? 0) > 0}
                    onFollow={setFollowing}
                    onSelect={select}
                    onChoose={pick}
                  />
                )}
              </div>
            </aside>
          )}
        </div>

        <div ref={dockRef}>
          <TimelineDock key={sessionId} sim={sim} />
        </div>
      </div>
    </main>
  );
}
