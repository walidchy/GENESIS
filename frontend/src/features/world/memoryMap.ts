/** Where an organism's remembered places lie around it, as a small map. Pure geometry. */
import type { MemoryPlace, MemoryReport } from '../../types/api';

export interface MapPlace {
  place: MemoryPlace;
  cx: number;
  cy: number;
  /** The place's own size on the map: `radius` world units. */
  r: number;
  opacity: number;
}

export interface MemoryLayout {
  size: number;
  /** Map pixels per world unit. */
  scale: number;
  /** Radius, on the map, of the circle the organism can see within. */
  sight: number;
  places: MapPlace[];
}

const MARGIN = 6;

/** How strongly a place is drawn: a memory about to be forgotten is still visible. */
export function placeOpacity(strength: number): number {
  return 0.25 + 0.65 * Math.min(1, Math.max(0, strength));
}

/**
 * Lay the places out around the organism at the centre. The map is scaled so that the farthest
 * place and the sensing range both fit, so a place drawn outside the sight ring is one the
 * organism knows of without seeing it. A place fades on the map as its memory fades.
 */
export function layoutMemory(memory: MemoryReport, sight: number, size: number): MemoryLayout {
  const reach = Math.max(sight, ...memory.places.map((place) => place.distance + memory.radius), 1);
  const scale = (size / 2 - MARGIN) / reach;
  return {
    size,
    scale,
    sight: sight * scale,
    places: memory.places.map((place) => ({
      place,
      cx: size / 2 + place.dx * scale,
      cy: size / 2 + place.dy * scale,
      r: Math.max(2.5, memory.radius * scale),
      opacity: placeOpacity(place.strength),
    })),
  };
}

/** One line of plain words for a place, used as the map's tooltip and for screen readers. */
export function describePlace(place: MemoryPlace): string {
  const what = place.kind === 'food' ? 'It ate here' : 'It lost health here';
  const when = place.age === 0 ? 'this tick' : `${place.age.toLocaleString('en-US')} ticks ago`;
  const where = `${Math.round(place.distance).toLocaleString('en-US')} u away`;
  return `${what} ${when}, ${where}. Strength ${place.strength.toFixed(2)}.`;
}
