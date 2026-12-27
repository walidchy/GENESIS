/**
 * The flat map: the world on a 2D canvas, for a browser that cannot draw the 3D scene with
 * graphics acceleration. It reads the latest frame from a ref on its own animation loop, so it
 * keeps drawing without re-rendering on every frame message. The ground is painted once per
 * world. It shows positions, the chosen colour mode and the selection, and takes clicks that
 * select an organism or place an event.
 *
 * The loop looks at every refresh of the screen and draws only when the picture would differ:
 * a new frame, another look, another size. A browser that is given this map draws in software,
 * and a paused world would otherwise cost it sixty identical pictures a second.
 */
import { useEffect, useRef } from 'react';

import type { Frame, WorldSummary } from '../../types/api';
import { drawWorld, groundAt, organismAt, paintBiomes, type Look } from './render';

/** Space the page's header takes above the map, in pixels. */
const HEADER = 76;

/** What the canvas shows now, to tell whether drawing again would change anything. */
interface Drawn {
  frame: Frame;
  biomes: HTMLCanvasElement;
  look: Partial<Look> | undefined;
  width: number;
  height: number;
}

function sameLook(a: Partial<Look> | undefined, b: Partial<Look> | undefined): boolean {
  return (
    a?.mode === b?.mode &&
    a?.slots === b?.slots &&
    a?.selected === b?.selected &&
    a?.sight === b?.sight
  );
}

export function WorldCanvas({
  world,
  frameRef,
  look,
  placing = false,
  insets = { right: 0, bottom: 0 },
  top = HEADER,
  onSelect,
  onPlace,
}: {
  world: WorldSummary | null;
  frameRef: React.RefObject<Frame | null>;
  look?: Partial<Look>;
  /** Whether the next click chooses the place of an event instead of selecting an organism. */
  placing?: boolean;
  /** Pixels hidden behind panels on the right and at the bottom. */
  insets?: { right: number; bottom: number };
  /** Pixels kept free above the map; the height of the lab's header unless told otherwise. */
  top?: number;
  /** Called with the organism under a click, or null for open ground. */
  onSelect?: (id: number | null) => void;
  onPlace?: (x: number, y: number) => void;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const biomesRef = useRef<HTMLCanvasElement | null>(null);
  const lookRef = useRef(look);
  useEffect(() => {
    lookRef.current = look;
  }, [look]);

  useEffect(() => {
    biomesRef.current = world ? paintBiomes(world) : null;
  }, [world]);

  useEffect(() => {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    let raf = 0;
    let drawn: Drawn | null = null;
    const render = () => {
      raf = requestAnimationFrame(render);
      const canvas = canvasRef.current;
      const container = containerRef.current;
      const biomes = biomesRef.current;
      const frame = frameRef.current;
      if (!canvas || !container || !world || !biomes || !frame) return;
      const box = { width: container.clientWidth, height: container.clientHeight };
      if (box.width === 0 || box.height === 0) return;
      const look = lookRef.current;
      if (
        drawn &&
        drawn.frame === frame &&
        drawn.biomes === biomes &&
        drawn.width === box.width &&
        drawn.height === box.height &&
        sameLook(drawn.look, look)
      ) {
        return;
      }
      if (
        canvas.width !== Math.round(box.width * dpr) ||
        canvas.height !== Math.round(box.height * dpr)
      ) {
        canvas.width = Math.round(box.width * dpr);
        canvas.height = Math.round(box.height * dpr);
        canvas.style.width = `${box.width}px`;
        canvas.style.height = `${box.height}px`;
      }
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      drawWorld(ctx, world, frame, biomes, box, dpr, look);
      drawn = { frame, biomes, look, ...box };
    };
    raf = requestAnimationFrame(render);
    return () => cancelAnimationFrame(raf);
  }, [world, frameRef]);

  const click = (event: React.MouseEvent<HTMLCanvasElement>) => {
    const frame = frameRef.current;
    if (!world || !frame) return;
    const bounds = event.currentTarget.getBoundingClientRect();
    const at = { x: event.clientX - bounds.left, y: event.clientY - bounds.top };
    if (placing) {
      const spot = groundAt(world, bounds, at);
      if (spot) onPlace?.(spot.x, spot.y);
    } else {
      onSelect?.(organismAt(world, frame.organisms, bounds, at));
    }
  };

  return (
    <div
      ref={containerRef}
      className="absolute left-0 overflow-hidden bg-abyss-950"
      style={{ top, right: insets.right, bottom: insets.bottom }}
    >
      <canvas
        ref={canvasRef}
        className={placing ? 'block cursor-crosshair' : 'block'}
        role="img"
        aria-label="Live flat map of the simulated world"
        onClick={click}
      />
      {!world && (
        <p className="absolute inset-0 grid place-items-center text-sm text-mist-400">
          Connecting to the engine…
        </p>
      )}
    </div>
  );
}
