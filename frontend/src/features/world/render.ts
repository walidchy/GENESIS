/**
 * Pure rendering helpers for the flat map, the view of the world in a browser that cannot draw
 * the 3D scene with graphics acceleration.
 * They are kept out of the component so they can be unit tested. Colour means what the page's
 * legend says: both come from the same definition in `scene/colors`.
 */
import type { Frame, WorldSummary } from '../../types/api';
import { colorizer, type ColorMode } from './scene/colors';
import { ABYSS_400, ABYSS_850, ABYSS_950, MIST_50 } from '../../styles/tokens';

/** What the page asks the flat map to show beyond positions. */
export interface Look {
  /** What an organism's colour encodes. */
  mode: ColorMode;
  /** Places an organism of this world can remember: the top of the memory ramp. */
  slots: number;
  selected: number | null;
  /** How far the selected organism sees, in world units; 0 draws no circle. */
  sight: number;
}

const DEFAULT_LOOK: Look = { mode: 'species', slots: 0, selected: null, sight: 0 };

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

/** How far from an organism a click on the flat map may land and still select it, in pixels. */
export const PICK_REACH = 14;
const SELECTION_COLOR = MIST_50;

/** World coordinates under a point of the flat map, or null in the margin around the world. */
export function groundAt(
  world: Pick<WorldSummary, 'width' | 'height'>,
  box: { width: number; height: number },
  at: { x: number; y: number },
): { x: number; y: number } | null {
  const { scale, offsetX, offsetY } = fitWorld(world, box);
  const x = (at.x - offsetX) / scale;
  const y = (at.y - offsetY) / scale;
  return x >= 0 && y >= 0 && x <= world.width && y <= world.height ? { x, y } : null;
}

/**
 * The organism drawn nearest to a point of the flat map, or null when the click lands on open
 * ground. `at` is measured in CSS pixels from the top left of the box the map is fitted in. O(n).
 */
export function organismAt(
  world: Pick<WorldSummary, 'width' | 'height'>,
  organisms: Pick<Frame['organisms'], 'id' | 'x' | 'y'>,
  box: { width: number; height: number },
  at: { x: number; y: number },
  reach = PICK_REACH,
): number | null {
  const { scale, offsetX, offsetY } = fitWorld(world, box);
  let best: number | null = null;
  let nearest = reach;
  for (let i = 0; i < organisms.id.length; i++) {
    const distance = Math.hypot(
      (organisms.x[i] ?? 0) * scale + offsetX - at.x,
      (organisms.y[i] ?? 0) * scale + offsetY - at.y,
    );
    if (distance <= nearest) {
      nearest = distance;
      best = organisms.id[i] ?? null;
    }
  }
  return best;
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
        ctx.fillStyle = world.biome_palette[cells[col] ?? 0] ?? ABYSS_950;
        ctx.fillRect(col, row, 1, 1);
      }
    }
  }
  return canvas;
}

/**
 * Draw one frame of the authoritative world state onto a 2D context: ground, rocks, food, then
 * every organism in the colour of the chosen mode, with a ring around the selected one and a
 * faint circle as wide as its sight. O(organisms + food).
 */
export function drawWorld(
  ctx: CanvasRenderingContext2D,
  world: WorldSummary,
  frame: Frame,
  biomes: HTMLCanvasElement,
  box: { width: number; height: number },
  dpr = 1,
  look: Partial<Look> = {},
): void {
  const { mode, slots, selected, sight } = { ...DEFAULT_LOOK, ...look };
  const { scale, offsetX, offsetY } = fitWorld(world, box);
  ctx.save();
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, box.width, box.height);
  ctx.translate(offsetX, offsetY);

  ctx.imageSmoothingEnabled = true;
  ctx.globalAlpha = 0.5;
  ctx.drawImage(biomes, 0, 0, world.width * scale, world.height * scale);
  ctx.globalAlpha = 1;

  ctx.fillStyle = ABYSS_850;
  ctx.strokeStyle = `${ABYSS_400}99`;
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
  const colourOf = colorizer(mode, frame, slots);
  for (let i = 0; i < o.x.length; i++) {
    const px = (o.x[i] ?? 0) * scale;
    const py = (o.y[i] ?? 0) * scale;
    const heading = o.heading[i] ?? 0;
    const radius = Math.max(1.5, (o.size[i] ?? 1) * 2.4 * scale);
    const [red, green, blue] = colourOf(i);
    const colour = `rgb(${Math.round(red * 255)}, ${Math.round(green * 255)}, ${Math.round(blue * 255)})`;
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
    if (o.id[i] === selected) {
      ctx.strokeStyle = SELECTION_COLOR;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(px, py, radius + 5, 0, Math.PI * 2);
      ctx.stroke();
      ctx.lineWidth = 1;
      if (sight > 0) {
        ctx.globalAlpha = 0.35;
        ctx.beginPath();
        ctx.arc(px, py, sight * scale, 0, Math.PI * 2);
        ctx.stroke();
        ctx.globalAlpha = 1;
      }
    }
  }
  ctx.restore();
}
