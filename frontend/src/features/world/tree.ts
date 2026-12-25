/** Layout of the species tree: one lane per species, children next to their parent. */
import type { SpeciesNode } from '../../types/api';

export interface TreeRow {
  node: SpeciesNode;
  lane: number;
  parentLane: number | null;
  depth: number;
}

/**
 * Depth-first order, older branches first, so that every subtree is contiguous. When there are
 * more species than lanes, the smallest extinct leaves are left out first; `hidden` counts them.
 */
export function layoutTree(
  species: SpeciesNode[],
  maxLanes = 40,
): { rows: TreeRow[]; hidden: number } {
  const kept = new Map(species.map((s) => [s.id, s]));
  const childCount = new Map<number, number>();
  for (const s of species) {
    if (s.parent !== null) childCount.set(s.parent, (childCount.get(s.parent) ?? 0) + 1);
  }
  const candidates = () =>
    [...kept.values()]
      .filter((s) => !childCount.get(s.id))
      .sort(
        (a, b) =>
          Number(a.extinct === null) - Number(b.extinct === null) || a.peak - b.peak || b.id - a.id,
      );
  while (kept.size > maxLanes) {
    const drop = candidates()[0];
    if (!drop) break;
    kept.delete(drop.id);
    if (drop.parent !== null) childCount.set(drop.parent, (childCount.get(drop.parent) ?? 1) - 1);
  }

  const children = new Map<number | null, SpeciesNode[]>();
  for (const s of kept.values()) {
    const parent = s.parent !== null && kept.has(s.parent) ? s.parent : null;
    children.set(parent, [...(children.get(parent) ?? []), s]);
  }
  const rows: TreeRow[] = [];
  const visit = (node: SpeciesNode, parentLane: number | null, depth: number) => {
    const lane = rows.length;
    rows.push({ node, lane, parentLane, depth });
    const next = (children.get(node.id) ?? []).sort((a, b) => a.born - b.born || a.id - b.id);
    for (const child of next) visit(child, lane, depth + 1);
  };
  for (const root of (children.get(null) ?? []).sort((a, b) => a.id - b.id)) visit(root, null, 0);
  return { rows, hidden: species.length - kept.size };
}
