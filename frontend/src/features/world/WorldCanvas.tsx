/**
 * Renders the authoritative world state on a 2D canvas. It reads the latest frame from a ref on
 * its own animation loop, so it keeps drawing smoothly (and interpolation could later live here)
 * without re-rendering on every frame message. The biome backdrop is painted once per world.
 */
import { useEffect, useRef } from 'react';

import type { Frame, WorldSummary } from '../../types/api';
import { drawWorld, paintBiomes } from './render';

export function WorldCanvas({
  world,
  frameRef,
}: {
  world: WorldSummary | null;
  frameRef: React.RefObject<Frame | null>;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const biomesRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    biomesRef.current = world ? paintBiomes(world) : null;
  }, [world]);

  useEffect(() => {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    let raf = 0;
    const render = () => {
      raf = requestAnimationFrame(render);
      const canvas = canvasRef.current;
      const container = containerRef.current;
      const biomes = biomesRef.current;
      const frame = frameRef.current;
      if (!canvas || !container || !world || !biomes || !frame) return;
      const box = { width: container.clientWidth, height: container.clientHeight };
      if (box.width === 0 || box.height === 0) return;
      if (canvas.width !== Math.round(box.width * dpr)) {
        canvas.width = Math.round(box.width * dpr);
        canvas.height = Math.round(box.height * dpr);
        canvas.style.width = `${box.width}px`;
        canvas.style.height = `${box.height}px`;
      }
      const ctx = canvas.getContext('2d');
      if (ctx) drawWorld(ctx, world, frame, biomes, box, dpr);
    };
    raf = requestAnimationFrame(render);
    return () => cancelAnimationFrame(raf);
  }, [world, frameRef]);

  return (
    <div
      ref={containerRef}
      className="relative size-full overflow-hidden rounded-xl bg-abyss-950 ring-1 ring-abyss-600/50"
    >
      <canvas ref={canvasRef} className="block size-full" aria-label="Live simulation world" />
      {!world && (
        <p className="absolute inset-0 grid place-items-center text-sm text-mist-400">
          Connecting to the engine…
        </p>
      )}
    </div>
  );
}
