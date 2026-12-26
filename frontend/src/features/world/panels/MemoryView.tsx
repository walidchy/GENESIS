/**
 * What the selected organism remembers: every place as the engine stores it, on a small map
 * around the organism and in a list. Nothing is drawn that the report does not contain.
 */
import { useState } from 'react';

import { cx } from '../../../lib/cx';
import type { MemoryPlace, MemoryReport } from '../../../types/api';
import { DANGER_MEMORY_COLOR, FOOD_MEMORY_COLOR } from '../chartColors';
import { describePlace, layoutMemory } from '../memoryMap';

const SIZE = 220;
const COLOR: Record<MemoryPlace['kind'], string> = {
  food: FOOD_MEMORY_COLOR,
  danger: DANGER_MEMORY_COLOR,
};
const WHAT: Record<MemoryPlace['kind'], string> = {
  food: 'Ate here',
  danger: 'Lost health here',
};

/** A dot where it ate, a cross where it lost health: the kinds differ in shape, not only hue. */
function Sign({
  kind,
  x,
  y,
  size,
}: {
  kind: MemoryPlace['kind'];
  x: number;
  y: number;
  size: number;
}) {
  if (kind === 'food') return <circle cx={x} cy={y} r={size * 0.5} fill={COLOR.food} />;
  return (
    <path
      d={`M${x - size} ${y - size}L${x + size} ${y + size}M${x - size} ${y + size}L${x + size} ${y - size}`}
      stroke={COLOR.danger}
      strokeWidth={1.6}
      strokeLinecap="round"
      fill="none"
    />
  );
}

function age(ticks: number): string {
  return ticks === 0 ? 'this tick' : `${ticks.toLocaleString('en-US')} ticks ago`;
}

export function MemoryView({
  memory,
  sight,
  heading,
}: {
  memory: MemoryReport;
  /** The organism's sensing range, in world units. */
  sight: number;
  /** The direction it faces, in radians from +x towards +y. */
  heading: number;
}) {
  const [active, setActive] = useState<number | null>(null);
  if (!memory.remembers) {
    return (
      <p className="text-xs leading-relaxed text-mist-300">
        Its line was founded without memory. It stores nothing and pays no upkeep.
      </p>
    );
  }
  const used = memory.places.length;
  const slots = `${used} of ${memory.slots} ${memory.slots === 1 ? 'slot' : 'slots'} in use`;
  if (used === 0) {
    return (
      <p className="text-xs leading-relaxed text-mist-300">
        {slots}. It has not stored a place yet: every organism starts with empty slots, whatever its
        parent remembered.
      </p>
    );
  }
  const layout = layoutMemory(memory, sight, SIZE);
  const centre = SIZE / 2;
  // The memory sense gives the bearing of the strongest food place, unless the organism is at it.
  const pointed = layout.places.find((entry) => entry.place.kind === 'food');
  const pointing = pointed && pointed.place.distance > memory.radius ? pointed : null;
  return (
    <div>
      <p className="text-xs text-mist-300">{slots}. A fainter circle is a weaker memory.</p>
      <svg
        viewBox={`0 0 ${SIZE} ${SIZE}`}
        role="img"
        aria-label={`Map of the ${used} ${used === 1 ? 'place' : 'places'} it remembers, seen from above with the organism at the centre`}
        className="mx-auto mt-2 block aspect-square w-full max-w-[220px] rounded-lg border border-abyss-600/70 bg-abyss-900/70"
      >
        <circle
          cx={centre}
          cy={centre}
          r={layout.sight}
          fill="none"
          className="stroke-mist-500"
          strokeDasharray="3 4"
        />
        {pointing && (
          <line
            x1={centre}
            y1={centre}
            x2={pointing.cx}
            y2={pointing.cy}
            stroke={COLOR.food}
            strokeOpacity={0.75}
          />
        )}
        {layout.places.map(({ place, cx: x, cy: y, r, opacity }) => (
          <g
            key={place.slot}
            opacity={active === place.slot ? 1 : opacity}
            onPointerEnter={() => setActive(place.slot)}
            onPointerLeave={() => setActive(null)}
          >
            <title>{describePlace(place)}</title>
            <circle
              cx={x}
              cy={y}
              r={r}
              fill={COLOR[place.kind]}
              fillOpacity={0.16}
              stroke={COLOR[place.kind]}
              strokeWidth={active === place.slot ? 2.5 : 1.5}
            />
            <Sign kind={place.kind} x={x} y={y} size={place.kind === 'food' ? 4.6 : 3.4} />
          </g>
        ))}
        <path
          d={`M${centre + 7} ${centre}L${centre - 4.5} ${centre - 4.2}L${centre - 4.5} ${centre + 4.2}Z`}
          transform={`rotate(${(heading * 180) / Math.PI} ${centre} ${centre})`}
          className="fill-mist-50 stroke-abyss-900"
          strokeWidth={1}
        />
      </svg>
      <ul className="mt-2 flex flex-wrap justify-center gap-x-3 gap-y-1 text-[0.68rem] text-mist-300">
        <li className="flex items-center gap-1">
          <svg width="10" height="10" aria-hidden>
            <Sign kind="food" x={5} y={5} size={4} />
          </svg>
          ate here
        </li>
        <li className="flex items-center gap-1">
          <svg width="10" height="10" aria-hidden>
            <Sign kind="danger" x={5} y={5} size={3.4} />
          </svg>
          lost health here
        </li>
        <li className="flex items-center gap-1">
          <svg width="12" height="10" aria-hidden>
            <circle
              cx={6}
              cy={5}
              r={4}
              fill="none"
              className="stroke-mist-400"
              strokeDasharray="2 2"
            />
          </svg>
          its sight
        </li>
        {pointing && (
          <li className="flex items-center gap-1">
            <svg width="12" height="10" aria-hidden>
              <line x1={0} y1={5} x2={12} y2={5} stroke={COLOR.food} />
            </svg>
            where its food memory points
          </li>
        )}
      </ul>
      <ol className="mt-3 grid gap-0.5" aria-label="Remembered places, strongest first">
        {memory.places.map((place) => (
          <li
            key={place.slot}
            onPointerEnter={() => setActive(place.slot)}
            onPointerLeave={() => setActive(null)}
            className={cx(
              'grid grid-cols-[0.9rem_1fr_4.4rem] items-center gap-2 rounded px-1.5 py-1 text-xs',
              active === place.slot && 'bg-abyss-600/60',
            )}
          >
            <svg width="12" height="12" aria-hidden>
              <Sign kind={place.kind} x={6} y={6} size={place.kind === 'food' ? 5 : 4} />
            </svg>
            <div className="min-w-0">
              <p className="text-mist-100">{WHAT[place.kind]}</p>
              <p className="text-[0.68rem] text-mist-400">
                {Math.round(place.distance).toLocaleString('en-US')} u away, {age(place.age)}
              </p>
            </div>
            <div title="Strength: 1 when the place is stored or refreshed, then fading">
              <div className="h-1.5 overflow-hidden rounded-full bg-abyss-600">
                <div
                  className="h-full rounded-full"
                  style={{
                    width: `${Math.min(1, Math.max(0, place.strength)) * 100}%`,
                    background: COLOR[place.kind],
                  }}
                />
              </div>
              <p className="data mt-0.5 text-right text-[0.68rem] text-mist-200">
                {place.strength.toFixed(2)}
              </p>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
