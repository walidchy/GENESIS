/**
 * Marks on the ground at the places the selected organism remembers. Each sits where the engine
 * stored it and has the size a place has in the engine; nothing here is estimated.
 */
import * as THREE from 'three';

import type { MemoryPlace, WorldSummary } from '../../../types/api';
import { placeOpacity } from '../memoryMap';
import { surfaceAt, type TerrainField } from './field';
import { EMBER_500, LUMEN_400 } from '../../../styles/tokens';

const COLOR: Record<MemoryPlace['kind'], string> = { food: LUMEN_400, danger: EMBER_500 };
/** The most places one organism can hold: the engine's upper bound on slots. */
const MOST = 8;

/**
 * The line segments of a mark inside the unit circle, as flat (x, z) pairs of end points: a
 * ring, with a smaller ring inside where the organism ate and a cross where it lost health.
 * The shape tells the two kinds apart where colour cannot.
 */
export function markSegments(kind: MemoryPlace['kind']): number[] {
  const out: number[] = [];
  const ring = (radius: number, steps: number) => {
    for (let i = 0; i < steps; i++) {
      const a = (i / steps) * Math.PI * 2;
      const b = ((i + 1) / steps) * Math.PI * 2;
      out.push(Math.cos(a) * radius, Math.sin(a) * radius);
      out.push(Math.cos(b) * radius, Math.sin(b) * radius);
    }
  };
  ring(1, 64);
  if (kind === 'food') ring(0.3, 24);
  else out.push(-0.45, -0.45, 0.45, 0.45, -0.45, 0.45, 0.45, -0.45);
  return out;
}

export class MemoryMarks {
  readonly group = new THREE.Group();
  private readonly marks: Record<MemoryPlace['kind'], THREE.LineSegments[]>;

  constructor() {
    this.marks = { food: this.pool('food'), danger: this.pool('danger') };
  }

  private pool(kind: MemoryPlace['kind']): THREE.LineSegments[] {
    const flat = markSegments(kind);
    const points = new Float32Array((flat.length / 2) * 3);
    for (let i = 0; i < flat.length / 2; i++) {
      points[i * 3] = flat[i * 2] ?? 0;
      points[i * 3 + 2] = flat[i * 2 + 1] ?? 0;
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(points, 3));
    return Array.from({ length: MOST }, () => {
      const mark = new THREE.LineSegments(
        geometry,
        new THREE.LineBasicMaterial({ color: COLOR[kind], transparent: true, depthTest: false }),
      );
      mark.visible = false;
      mark.renderOrder = 6;
      this.group.add(mark);
      return mark;
    });
  }

  /** Draw every place where it is; a fading memory is drawn fainter. */
  show(
    places: readonly MemoryPlace[],
    radius: number,
    world: WorldSummary,
    field: TerrainField,
  ): void {
    const used = { food: 0, danger: 0 };
    for (const place of places) {
      const mark = this.marks[place.kind][used[place.kind]];
      if (!mark) continue;
      used[place.kind] += 1;
      mark.position.set(
        place.x - world.width / 2,
        surfaceAt(field, place.x, place.y) + 1.5,
        place.y - world.height / 2,
      );
      mark.scale.setScalar(Math.max(1, radius));
      (mark.material as THREE.LineBasicMaterial).opacity = placeOpacity(place.strength);
      mark.visible = true;
    }
    for (const kind of ['food', 'danger'] as const) {
      this.marks[kind].slice(used[kind]).forEach((mark) => (mark.visible = false));
    }
  }

  hide(): void {
    this.group.children.forEach((mark) => (mark.visible = false));
  }

  /** How many marks are drawn now, by kind. */
  get shown(): Record<MemoryPlace['kind'], number> {
    const count = (kind: MemoryPlace['kind']) =>
      this.marks[kind].filter((mark) => mark.visible).length;
    return { food: count('food'), danger: count('danger') };
  }
}
