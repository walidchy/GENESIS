/**
 * Pure rendering helpers for the world canvas — kept out of the component so they can be unit
 * tested. Colour encodes an organism's energy: starving organisms glow warm (alarm → ember),
 * thriving ones glow cool (lumen), matching the design system's meaning for those hues.
 */
import type { Frame, WorldSummary } from '../../types/api';

type RGB = [number, number, number];
interface Stop {
  at: number;
  rgb: RGB;
}

// Stops along the energy axis, low → high, taken from the GENESIS palette.
const ENERGY_STOPS: Stop[] = [
  { at: 0.0, rgb: [0xff, 0x4d, 0x6d] }, // alarm-500 — starving
  { at: 0.35, rgb: [0xff, 0x8a, 0x3d] }, // ember-500
  { at: 0.7, rgb: [0x8f, 0xe3, 0x88] }, // moss-400
  { at: 1.0, rgb: [0x4f, 0xe9, 0xd8] }, // lumen-400 — thriving
];
const FALLBACK: Stop = { at: 0, rgb: [255, 255, 255] };

export function energyColor(energy: number): string {
  const e = Math.max(0, Math.min(1, energy));
  let lo: Stop = ENERGY_STOPS[0] ?? FALLBACK;
  let hi: Stop = ENERGY_STOPS[ENERGY_STOPS.length - 1] ?? FALLBACK;
  for (let i = 0; i < ENERGY_STOPS.length - 1; i++) {
    const a = ENERGY_STOPS[i];
    const b = ENERGY_STOPS[i + 1];
    if (a && b && e >= a.at && e <= b.at) {
      lo = a;
      hi = b;
      break;
    }
  }
  const span = hi.at - lo.at || 1;
  const t = (e - lo.at) / span;
  const mix = (c: number, d: number) => Math.round(c + (d - c) * t);
  return `rgb(${mix(lo.rgb[0], hi.rgb[0])}, ${mix(lo.rgb[1], hi.rgb[1])}, ${mix(lo.rgb[2], hi.rgb[2])})`;
}

/** Fit a world of (width × height) into a box, returning scale and centering offsets. */
export function fitWorld(
  world: Pick<WorldSummary, 'width' | 'height'>,
  box: { width: number; height: number },
): { scale: number; offsetX: number; offsetY: number } {
  const scale = Math.min(box.width / world.width, box.height / world.height);
  return {
    scale,
    offsetX: (box.width - world.width * scale) / 2,
    offsetY: (box.height - world.height * scale) / 2,
  };
}

/** Render the biome grid onto an offscreen canvas once per world (cheap to blit afterwards). */
export function paintBiomes(world: WorldSummary): HTMLCanvasElement {
  const firstRow = world.biomes[0] ?? [];
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, firstRow.length);
  canvas.height = Math.max(1, world.biomes.length);
  const ctx = canvas.getContext('2d');
  if (ctx) {
    for (let row = 0; row < world.biomes.length; row++) {
      const cells = world.biomes[row];
      if (!cells) continue;
      for (let col = 0; col < cells.length; col++) {
        ctx.fillStyle = world.biome_palette[cells[col] ?? 0] ?? '#101010';
        ctx.fillRect(col, row, 1, 1);
      }
    }
  }
  return canvas;
}

/** Draw one frame of the authoritative world state onto a 2D context. */
export function drawWorld(
  ctx: CanvasRenderingContext2D,
  world: WorldSummary,
  frame: Frame,
  biomes: HTMLCanvasElement,
  box: { width: number; height: number },
  dpr = 1,
): void {
  const { scale, offsetX, offsetY } = fitWorld(world, box);
  ctx.save();
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, box.width, box.height);
  ctx.translate(offsetX, offsetY);

  ctx.imageSmoothingEnabled = true;
  ctx.globalAlpha = 0.5;
  ctx.drawImage(biomes, 0, 0, world.width * scale, world.height * scale);
  ctx.globalAlpha = 1;

  ctx.fillStyle = '#0a111b';
  ctx.strokeStyle = 'rgba(60,80,104,0.6)';
  for (const rock of world.obstacles) {
    ctx.beginPath();
    ctx.arc(rock.x * scale, rock.y * scale, rock.r * scale, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }

  ctx.fillStyle = world.food_colour;
  const fx = frame.food.x;
  const fy = frame.food.y;
  for (let i = 0; i < fx.length; i++) {
    ctx.fillRect((fx[i] ?? 0) * scale - 1, (fy[i] ?? 0) * scale - 1, 2, 2);
  }

  const o = frame.organisms;
  for (let i = 0; i < o.x.length; i++) {
    const px = (o.x[i] ?? 0) * scale;
    const py = (o.y[i] ?? 0) * scale;
    const heading = o.heading[i] ?? 0;
    const radius = Math.max(1.5, (o.size[i] ?? 1) * 2.4 * scale);
    const colour = energyColor(o.energy[i] ?? 0);
    ctx.fillStyle = colour;
    ctx.beginPath();
    ctx.arc(px, py, radius, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = colour;
    ctx.globalAlpha = 0.7;
    ctx.beginPath();
    ctx.moveTo(px, py);
    ctx.lineTo(px + Math.cos(heading) * radius * 2, py + Math.sin(heading) * radius * 2);
    ctx.stroke();
    ctx.globalAlpha = 1;
  }
  ctx.restore();
}
