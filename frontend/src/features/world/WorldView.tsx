/**
 * React shell around the 3D scene, with the flat map in its place where the browser cannot draw
 * the scene with graphics acceleration, or stops being able to. The flat map has no camera to
 * follow with and does not draw remembered places on the ground; the inspector's own memory
 * map still shows them.
 */
import { useEffect, useEffectEvent, useImperativeHandle, useRef, useState } from 'react';

import type { Frame, MemoryReport, WorldSummary } from '../../types/api';
import type { ColorMode } from './scene/colors';
import { acceleratedGraphics } from './scene/graphics';
import type { SceneStats, WorldScene } from './scene/WorldScene';
import { WorldCanvas } from './WorldCanvas';

export interface WorldViewHandle {
  resetView: () => void;
  stats: () => SceneStats | null;
}

interface WorldViewProps {
  world: WorldSummary | null;
  frameRef: React.RefObject<Frame | null>;
  /** Registers a listener for every frame; returns its unsubscribe function. */
  onFrame: (listener: (frame: Frame) => void) => () => void;
  sessionId: string | null;
  mode: ColorMode;
  selected: number | null;
  species: number | null;
  senseRadius: number;
  /** What the selected organism remembers, drawn on the ground where each place is. */
  memory: MemoryReport | null;
  following: boolean;
  placing: number | null;
  /** Pixels hidden behind panels on the right and at the bottom. */
  insets: { right: number; bottom: number };
  onSelect: (id: number | null) => void;
  onPlace: (x: number, y: number) => void;
  /** Told which picture is shown, at first and whenever it changes: true for the flat map. */
  onFlat?: (flat: boolean) => void;
  /**
   * A picture to look at and not an instrument: the scene is seen from low down with the
   * horizon in view, turns slowly, fills its box and takes no clicks.
   */
  vista?: boolean;
  /** False while nobody can see the view, so that it stops drawing. */
  drawing?: boolean;
  ref?: React.Ref<WorldViewHandle>;
}

/** How long after the browser took the 3D context away the scene is tried once more, in ms. */
const RETURN_AFTER = 4000;

function fixedLevel(): number | undefined {
  const value = new URLSearchParams(window.location.search).get('quality');
  return value !== null && /^[0-3]$/.test(value) ? Number(value) : undefined;
}

export function WorldView(props: WorldViewProps) {
  const { world, frameRef, onFrame, sessionId, mode, selected, species } = props;
  const { senseRadius, memory, following, placing, insets, onSelect, onPlace, onFlat, ref } = props;
  const { vista = false, drawing = true } = props;
  const containerRef = useRef<HTMLDivElement>(null);
  const [scene, setScene] = useState<WorldScene | null>(null);
  const [flat, setFlat] = useState(() => !acceleratedGraphics());
  // The scene is built once and outlives many renders of the page: what it reports goes to
  // the callbacks of the latest one.
  const select = useEffectEvent(onSelect);
  const place = useEffectEvent(onPlace);
  const tellFlat = useEffectEvent((now: boolean) => onFlat?.(now));
  useEffect(() => {
    tellFlat(flat);
  }, [flat]);

  // A graphics reset takes the context away in the middle of a session. The flat map takes
  // over at once, and the scene is tried again once: a reset is usually over in a moment, but
  // a browser that keeps losing its context must not flip between the two views for ever.
  const comeback = useRef({ tried: false, timer: 0 });
  useEffect(() => {
    const state = comeback.current;
    return () => window.clearTimeout(state.timer);
  }, []);

  // Three.js is large, so it is loaded only when a world is actually opened, and only by a
  // browser that is going to draw the scene with it.
  useEffect(() => {
    if (flat) return;
    let cancelled = false;
    let created: WorldScene | null = null;
    import('./scene/WorldScene')
      .then(({ WorldScene }) => {
        if (cancelled || !containerRef.current) return;
        created = new WorldScene(containerRef.current, {
          onSelect: (id) => select(id),
          onPlace: (x, y) => place(x, y),
          level: fixedLevel(),
          reducedMotion: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
          vista,
          onLost: () => {
            setFlat(true);
            const state = comeback.current;
            if (state.tried) return;
            state.tried = true;
            state.timer = window.setTimeout(() => {
              if (acceleratedGraphics()) setFlat(false);
            }, RETURN_AFTER);
          },
        });
        setScene(created);
      })
      .catch(() => {
        if (!cancelled) setFlat(true);
      });
    return () => {
      cancelled = true;
      created?.dispose();
      setScene(null);
    };
  }, [flat, vista]);

  useEffect(() => {
    scene?.clear();
  }, [scene, sessionId]);
  useEffect(() => {
    if (!scene || !world) return;
    scene.setWorld(world);
    if (frameRef.current) scene.pushFrame(frameRef.current);
  }, [scene, world, frameRef]);
  useEffect(
    () => (scene ? onFrame((frame) => scene.pushFrame(frame)) : undefined),
    [scene, onFrame],
  );
  useEffect(() => scene?.setMode(mode), [scene, mode]);
  useEffect(() => scene?.setHighlight({ selected, species }), [scene, selected, species]);
  useEffect(() => scene?.setSenseRadius(senseRadius), [scene, senseRadius]);
  useEffect(() => scene?.setMemory(memory?.places ?? null, memory?.radius ?? 0), [scene, memory]);
  useEffect(() => scene?.setFollowing(following), [scene, following]);
  useEffect(() => scene?.setPlacing(placing), [scene, placing]);
  useEffect(() => scene?.setDrawing(drawing), [scene, drawing]);
  const { right, bottom } = insets;
  useEffect(() => scene?.setInsets(right, bottom), [scene, right, bottom]);

  useImperativeHandle(
    ref,
    () => ({ resetView: () => scene?.resetView(), stats: () => scene?.stats ?? null }),
    [scene],
  );

  if (flat) {
    return (
      <WorldCanvas
        world={world}
        frameRef={frameRef}
        look={{ mode, slots: world?.memory?.slots ?? 0, selected, sight: senseRadius }}
        placing={placing !== null}
        insets={insets}
        top={vista ? 0 : undefined}
        onSelect={vista ? undefined : onSelect}
        onPlace={vista ? undefined : onPlace}
      />
    );
  }
  return (
    <div
      ref={containerRef}
      role="img"
      aria-label="Live three-dimensional view of the simulated world"
      className="absolute inset-0 overflow-hidden bg-abyss-950"
    />
  );
}
