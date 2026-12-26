/**
 * The light of the scene: the colour of the horizon and of the sky overhead, for the light and
 * the temperature of the world.
 *
 * Both inputs come from the frame. Nothing here has a clock of its own, so the sky cannot show
 * a dawn the engine has not computed: night in the picture is night in the simulation, and a
 * heatwave warms the horizon because the frame says the world is hotter.
 *
 * The sea beyond the shore and the sky above it are scenery. They show the conditions the
 * organisms live under; nothing is simulated out there.
 */
import type { RGB } from './field';

export interface SkyTones {
  /** At the horizon. The distance fades into it, so it is also the colour of the fog. */
  haze: RGB;
  /** Straight overhead. */
  zenith: RGB;
}

/**
 * The glow pass brightens whatever is brighter than this, and only living things and embers may
 * glow. The horizon is the largest bright area of the picture, so it stays below the limit.
 */
export const HAZE_LIMIT = 0.62;

const NIGHT: SkyTones = { haze: [0.05, 0.1, 0.15], zenith: [0.012, 0.026, 0.055] };
const DAY: SkyTones = { haze: [0.5, 0.65, 0.67], zenith: [0.16, 0.35, 0.5] };
const DUSK: RGB = [0.82, 0.45, 0.27]; // the horizon while the light is neither day nor night
const HOT: RGB = [0.66, 0.58, 0.43];
const COLD: RGB = [0.6, 0.74, 0.86];

const clamp01 = (value: number) => Math.min(1, Math.max(0, value));

function mix(a: RGB, b: RGB, t: number): RGB {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
}

/** Brightness as the glow pass measures it. */
export function luminance([r, g, b]: RGB): number {
  return 0.299 * r + 0.587 * g + 0.114 * b;
}

/**
 * Sky colours for `light` (0 night .. 1 day) and `warmth` (degrees above or below normal,
 * divided by 25, as the terrain uses it). Out-of-range inputs are clamped.
 */
export function skyTones(light: number, warmth: number): SkyTones {
  const l = clamp01(light);
  const w = Math.min(1, Math.max(-1, warmth));
  const day = l * l * (3 - 2 * l);
  let haze = mix(NIGHT.haze, DAY.haze, day);
  const zenith = mix(NIGHT.zenith, DAY.zenith, day);

  // Between night and day the low sun reddens the horizon; overhead it stays blue.
  haze = mix(haze, DUSK, 0.6 * 4 * l * (1 - l));
  // Heat and cold only show where there is light to show them.
  haze = mix(haze, w > 0 ? HOT : COLD, 0.4 * Math.abs(w) * (0.25 + 0.75 * day));

  const brightness = luminance(haze);
  if (brightness > HAZE_LIMIT) {
    const scale = HAZE_LIMIT / brightness;
    haze = [haze[0] * scale, haze[1] * scale, haze[2] * scale];
  }
  return { haze, zenith };
}
