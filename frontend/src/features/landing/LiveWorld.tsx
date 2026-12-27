/**
 * The world at the top of the home page: a real session, started when the page opens and
 * released when it closes. Everything the sentence says is read from the frames of that
 * session. It runs while somebody can see it and waits while nobody can.
 */
import {
  type MouseEvent,
  type ReactNode,
  useEffect,
  useEffectEvent,
  useRef,
  useState,
} from 'react';
import { Link } from 'react-router';

import { Button } from '../../components/ui/Button';
import { buttonClass } from '../../components/ui/buttonClass';
import { PauseIcon, PlayIcon } from '../../components/ui/icons';
import { useWatching } from '../../hooks/useWatching';
import { cx } from '../../lib/cx';
import { carrying } from '../world/carried';
import { GONE, OFFLINE, type Simulation, useSimulation } from '../world/useSimulation';
import { WorldView } from '../world/WorldView';

const PRESET = 'living-planet';
const NO_INSETS = { right: 0, bottom: 0 };
const nothing = () => undefined;
const count = (value: number) => value.toLocaleString('en-US');

function prefersStillness(): boolean {
  return (
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}

/** A click that follows the link in this tab; with a modifier it opens another tab or window. */
function staysHere(event: MouseEvent): boolean {
  return event.button === 0 && !(event.metaKey || event.ctrlKey || event.shiftKey || event.altKey);
}

function Figure({ children }: { children: string }) {
  return <strong className="font-medium text-mist-50 tabular-nums">{children}</strong>;
}

/** What is happening in the world, in words, from its latest frame. */
function Account({ sim }: { sim: Simulation }) {
  const { live, error } = sim;
  if (error === OFFLINE) {
    return (
      <p role="status">
        The engine is not running, so there is no world to show here. Start GENESIS with
        Start-GENESIS.bat and reload this page.
      </p>
    );
  }
  // A world the engine no longer has is replaced at once, so there is nothing to say of it.
  if (error && error !== GONE) return <p role="status">{error}</p>;
  if (!live) return <p role="status">Starting a world…</p>;
  const { population, births, deaths } = live.metrics;
  if (live.status === 'stopped' && population === 0) {
    return (
      <p role="status">
        This world died out at tick <Figure>{count(live.tick)}</Figure>, after{' '}
        <Figure>{count(births)}</Figure> births. Nothing kept it alive, and extinction is a result
        like any other.
      </p>
    );
  }
  return (
    <p>
      The world behind these words is a real run that began when this page opened. It is at tick{' '}
      <Figure>{count(live.tick)}</Figure>: <Figure>{count(population)}</Figure> organisms are alive,{' '}
      <Figure>{count(births)}</Figure> have been born and <Figure>{count(deaths)}</Figure> have
      died.
    </p>
  );
}

/**
 * `children` is the title. `actions` follow the link into the lab, which this component makes
 * itself: while its world lives, the lab opens on that world, at the tick it has reached.
 */
export function LiveWorld({ children, actions }: { children: ReactNode; actions: ReactNode }) {
  const sim = useSimulation(PRESET, { history: false, ephemeral: true });
  const stage = useRef<HTMLElement>(null);
  const watching = useWatching(stage);
  // What the visitor asked for. A world runs by itself unless they prefer a still page.
  const [wanted, setWanted] = useState(() => !prefersStillness());

  const status = sim.live?.status ?? sim.summary?.status ?? null;
  const play = useEffectEvent(() => sim.play());
  const pause = useEffectEvent(() => sim.pause());
  const openAnother = useEffectEvent(() => sim.choosePreset(PRESET));
  const run = wanted && watching;
  useEffect(() => {
    if (run && status === 'paused') play();
    else if (!run && status === 'running') pause();
  }, [run, status]);
  // The engine was restarted, or dropped a world nobody was watching: open another.
  const gone = sim.error === GONE;
  useEffect(() => {
    if (gone) openAnother();
  }, [gone]);

  const alive = status === 'running' || status === 'paused';
  const worldId = alive ? (sim.summary?.id ?? null) : null;
  return (
    <section
      ref={stage}
      aria-labelledby="hero-title"
      className={cx(
        'relative isolate flex flex-col justify-end overflow-hidden bg-abyss-900',
        // With no engine there is no world to give the height of the window to.
        sim.error === OFFLINE
          ? 'pt-24 md:pt-32'
          : 'h-[calc(100svh-4rem)] max-h-[62rem] min-h-[36rem]',
      )}
    >
      {sim.world && (
        <div className="absolute inset-0 -z-20 animate-arrive">
          <WorldView
            vista
            drawing={watching}
            world={sim.world}
            frameRef={sim.frameRef}
            onFrame={sim.onFrame}
            sessionId={sim.summary?.id ?? null}
            mode="species"
            selected={null}
            species={null}
            senseRadius={0}
            memory={null}
            following={false}
            placing={null}
            insets={NO_INSETS}
            onSelect={nothing}
            onPlace={nothing}
          />
        </div>
      )}
      {/* Keeps the words readable over a sea that is pale by day and dark by night. */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 bottom-0 -z-10 h-4/5 bg-linear-to-t from-abyss-900 via-abyss-900/80 via-45% to-transparent"
      />
      <div className="mx-auto w-full max-w-6xl px-5 pb-10 sm:px-6 md:pb-14">
        {children}
        <div className="mt-6 max-w-2xl text-base leading-relaxed text-mist-200 md:text-lg">
          <Account sim={sim} />
        </div>
        <div className="mt-8 flex flex-wrap items-center gap-3">
          <Link
            to="/world"
            state={worldId ? carrying({ id: worldId, preset: PRESET }) : undefined}
            className={buttonClass('primary', 'lg')}
            onClick={(event) => {
              // The lab takes the world over, so leaving this page must not remove it.
              if (worldId && staysHere(event)) sim.handOver();
            }}
          >
            {worldId ? 'Open this world in the lab' : 'Open the lab'}
          </Link>
          {actions}
          {alive && (
            <Button
              variant="ghost"
              size="lg"
              icon={wanted ? <PauseIcon /> : <PlayIcon />}
              onClick={() => setWanted((now) => !now)}
            >
              {wanted ? 'Pause this world' : 'Let this world run'}
            </Button>
          )}
        </div>
      </div>
    </section>
  );
}
