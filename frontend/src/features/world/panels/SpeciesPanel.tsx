/** The tree of life of this run: simulated species over time, thickness showing abundance. */
import type { SpeciesTree } from '../../../types/api';
import { useSize } from '../../../hooks/useSize';
import { speciesColor } from '../scene/colors';
import { layoutTree, type TreeRow } from '../tree';

const ROW = 30;
const THICKEST = 13;

function ribbon(row: TreeRow, sx: (tick: number) => number, most: number, now: number): string {
  const middle = row.lane * ROW + 21;
  const end = row.node.extinct ?? now;
  const points = row.node.history.length > 0 ? row.node.history : [[row.node.born, 1] as const];
  const half = (members: number) =>
    members > 0 ? 0.6 + (THICKEST / 2) * Math.sqrt(members / most) : 0.3;
  const upper = points.map(
    ([tick, n]) => `${sx(tick).toFixed(1)} ${(middle - half(n)).toFixed(1)}`,
  );
  const lower = points.map(
    ([tick, n]) => `${sx(tick).toFixed(1)} ${(middle + half(n)).toFixed(1)}`,
  );
  const tail = half(points[points.length - 1]?.[1] ?? 0);
  upper.push(`${sx(end).toFixed(1)} ${(middle - tail).toFixed(1)}`);
  lower.push(`${sx(end).toFixed(1)} ${(middle + tail).toFixed(1)}`);
  return `M${upper.join('L')}L${lower.reverse().join('L')}Z`;
}

export function SpeciesPanel({
  tree,
  highlighted,
  onHighlight,
}: {
  tree: SpeciesTree | null;
  highlighted: number | null;
  onHighlight: (id: number | null) => void;
}) {
  const [ref, { width }] = useSize<HTMLDivElement>();
  const { rows, hidden } = layoutTree(tree?.species ?? []);
  const now = Math.max(1, tree?.tick ?? 1);
  const most = Math.max(1, ...rows.map((r) => r.node.peak));
  const sx = (tick: number) => 12 + (tick / now) * Math.max(1, width - 24);
  return (
    <div className="px-4 py-3">
      <p className="text-xs leading-relaxed text-mist-300">
        {tree ? (
          <>
            <span className="data text-mist-50">{tree.living}</span> living of{' '}
            <span className="data text-mist-50">{tree.total}</span> that ever formed. A simulated
            species is a cluster of similar genomes, not a biological species.
          </>
        ) : (
          'Reading the tree…'
        )}
      </p>
      <div ref={ref} className="mt-3">
        {width > 0 && rows.length > 0 && (
          <svg
            width={width}
            height={rows.length * ROW + 10}
            role="group"
            aria-label="Tree of simulated species over time"
          >
            {rows.map((row) => {
              const { node } = row;
              const active = highlighted === null || highlighted === node.id;
              const color = speciesColor(node.id);
              const nameX = Math.min(sx(node.born), Math.max(12, width - 150));
              return (
                <g
                  key={node.id}
                  role="button"
                  tabIndex={0}
                  aria-pressed={highlighted === node.id}
                  aria-label={`${node.name}: ${node.population} living, peak ${node.peak}`}
                  opacity={active ? (node.extinct === null ? 1 : 0.6) : 0.25}
                  className="cursor-pointer outline-offset-0"
                  onClick={() => onHighlight(highlighted === node.id ? null : node.id)}
                  onKeyDown={(event) => {
                    if (event.key !== 'Enter' && event.key !== ' ') return;
                    event.preventDefault();
                    event.stopPropagation();
                    onHighlight(highlighted === node.id ? null : node.id);
                  }}
                >
                  <title>
                    {`${node.name}\nborn at tick ${node.born}${
                      node.extinct === null ? '' : `, extinct at ${node.extinct}`
                    }\n${node.population} living, peak ${node.peak}`}
                  </title>
                  <rect x={0} y={row.lane * ROW} width={width} height={ROW} fill="transparent" />
                  {row.parentLane !== null && (
                    <path
                      d={`M${sx(node.born)} ${row.parentLane * ROW + 21}V${row.lane * ROW + 21}`}
                      stroke={color}
                      strokeOpacity={0.55}
                      strokeWidth={1.25}
                    />
                  )}
                  <path d={ribbon(row, sx, most, now)} fill={color} />
                  <text x={nameX} y={row.lane * ROW + 11} className="fill-mist-200 text-[10px]">
                    <tspan className="italic">{node.name}</tspan>
                    <tspan className="fill-mist-400 font-mono text-[9px]" dx={6}>
                      {node.extinct === null ? node.population : 'extinct'}
                    </tspan>
                  </text>
                </g>
              );
            })}
          </svg>
        )}
      </div>
      {hidden > 0 && (
        <p className="mt-2 text-xs text-mist-400">
          {hidden} smaller extinct branches are not drawn.
        </p>
      )}
    </div>
  );
}
