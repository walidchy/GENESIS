/**
 * What an organism's colour means. Every mode reads one authoritative value from the frame, and
 * the legend shown next to the world is built from the same definition.
 */
import type { Frame } from '../../../types/api';
import { hexToRgb, type RGB } from './field';

export type ColorMode = 'species' | 'energy' | 'diet' | 'health' | 'generation';

interface Ramp {
  label: string;
  low: string;
  high: string;
  stops: string[];
}

/** Magnitudes use an ordered ramp that also brightens, so order survives colour blindness. */
export const RAMPS: Record<Exclude<ColorMode, 'species'>, Ramp> = {
  energy: {
    label: 'Energy',
    low: 'starving',
    high: 'full',
    stops: ['#a3213f', '#ff8a3d', '#c8ee8a', '#8ff7ea'],
  },
  diet: {
    label: 'Diet (carnivory gene)',
    low: 'grazer',
    high: 'hunter',
    stops: ['#4fe9d8', '#cfc9b4', '#ff6a3d'],
  },
  health: {
    label: 'Health',
    low: 'dying',
    high: 'healthy',
    stops: ['#8f1d38', '#ff7a90', '#f2f7fb'],
  },
  generation: {
    label: 'Generation (within the living)',
    low: 'oldest line',
    high: 'newest line',
    stops: ['#4a3fa8', '#a99bff', '#f5f0ff'],
  },
};

/** Identity hues for species, in fixed order. They repeat after ten, so species are also named. */
const SPECIES_HUES = [
  '#4fe9d8',
  '#ff8a3d',
  '#a99bff',
  '#8fe388',
  '#ff7a90',
  '#5db4ff',
  '#ffd29a',
  '#e58bff',
  '#c6f06b',
  '#ff5fb0',
];

export function speciesColor(species: number): string {
  if (species < 0) return '#8597ab';
  return SPECIES_HUES[species % SPECIES_HUES.length] ?? '#8597ab';
}

const SPECIES_RGB = SPECIES_HUES.map(hexToRgb);
const UNKNOWN = hexToRgb('#8597ab');

export function rampRgb(stops: RGB[], value: number): RGB {
  const at = Math.min(1, Math.max(0, value)) * (stops.length - 1);
  const i = Math.min(stops.length - 2, Math.floor(at));
  const a = stops[i] ?? UNKNOWN;
  const b = stops[i + 1] ?? a;
  const t = at - i;
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
}

const RAMP_RGB = Object.fromEntries(
  Object.entries(RAMPS).map(([mode, ramp]) => [mode, ramp.stops.map(hexToRgb)]),
) as Record<Exclude<ColorMode, 'species'>, RGB[]>;

/** A function giving each row's colour for a frame. */
export function colorizer(mode: ColorMode, frame: Frame): (row: number) => RGB {
  const o = frame.organisms;
  if (mode === 'species') {
    return (row) => SPECIES_RGB[(o.species[row] ?? 0) % SPECIES_RGB.length] ?? UNKNOWN;
  }
  const stops = RAMP_RGB[mode];
  if (mode === 'generation') {
    let lo = Infinity;
    let hi = -Infinity;
    for (const g of o.generation) {
      lo = Math.min(lo, g);
      hi = Math.max(hi, g);
    }
    const span = Math.max(1, hi - lo);
    return (row) => rampRgb(stops, ((o.generation[row] ?? lo) - lo) / span);
  }
  const values = o[mode];
  return (row) => rampRgb(stops, values[row] ?? 0);
}
