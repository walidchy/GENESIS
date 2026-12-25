/** Kaplan–Meier curves: the share of runs whose population is still alive after each tick. */
import { useState } from 'react';

import { niceTicks } from '../../components/charts/scale';
import { useSize } from '../../hooks/useSize';
import type { SurvivalCurve } from '../../types/experiments';
import { survivalAt } from './design';

export interface SurvivalSeries {
  label: string;
  color: string;
  curve: SurvivalCurve;
}

const PAD = { left: 44, right: 12, top: 10, bottom: 22 };

export function SurvivalChart({
  series,
  horizon,
  height = 200,
}: {
  series: SurvivalSeries[];
  horizon: number;
  height?: number;
}) {
  const [ref, size] = useSize<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const width = Math.max(size.width, 240);
  const plotW = width - PAD.left - PAD.right;
  const plotH = height - PAD.top - PAD.bottom;
  const x = (tick: number) => PAD.left + (tick / horizon) * plotW;
  const y = (share: number) => PAD.top + (1 - share) * plotH;

  return (
    <div>
      <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-mist-300">
        {series.map((s) => (
          <li key={s.label} className="flex items-center gap-1.5">
            <span className="h-0.5 w-3.5 rounded-full" style={{ background: s.color }} />
            {s.label}
          </li>
        ))}
      </ul>
      <div ref={ref} className="relative">
        <svg
          width={width}
          height={height}
          role="img"
          aria-label="Share of runs still alive over time, one step curve per condition"
          onPointerMove={(event) => {
            const box = event.currentTarget.getBoundingClientRect();
            const tick = ((event.clientX - box.left - PAD.left) / plotW) * horizon;
            setHover(tick >= 0 && tick <= horizon ? tick : null);
          }}
          onPointerLeave={() => setHover(null)}
        >
          {[0, 0.25, 0.5, 0.75, 1].map((share) => (
            <g key={share}>
              <line
                x1={PAD.left}
                x2={width - PAD.right}
                y1={y(share)}
                y2={y(share)}
                className="stroke-abyss-600/70"
              />
              <text
                x={PAD.left - 6}
                y={y(share) + 3}
                textAnchor="end"
                className="fill-mist-400 text-[10px]"
              >
                {Math.round(share * 100)}%
              </text>
            </g>
          ))}
          {niceTicks(0, horizon, 5)
            .filter((tick) => tick >= 0 && tick <= horizon)
            .map((tick) => (
              <text
                key={tick}
                x={x(tick)}
                y={height - 6}
                textAnchor="middle"
                className="fill-mist-400 text-[10px]"
              >
                {tick.toLocaleString('en')}
              </text>
            ))}
          {series.map((s, index) => {
            // curves that coincide stay visible: each is shifted by a fraction of its stroke
            const shift = (index - (series.length - 1) / 2) * 1.5;
            const points: [number, number][] = [[0, 1]];
            s.curve.time.forEach((time, i) => {
              points.push([time, points[points.length - 1]![1]], [time, s.curve.survival[i]!]);
            });
            points.push([horizon, points[points.length - 1]![1]]);
            return (
              <polyline
                key={s.label}
                fill="none"
                stroke={s.color}
                strokeWidth={2}
                points={points
                  .map(([t, v]) => `${x(t).toFixed(1)},${(y(v) + shift).toFixed(1)}`)
                  .join(' ')}
              />
            );
          })}
          {hover !== null && (
            <line
              x1={x(hover)}
              x2={x(hover)}
              y1={PAD.top}
              y2={PAD.top + plotH}
              className="stroke-mist-400/60"
            />
          )}
        </svg>
        {hover !== null && (
          <div
            className="pointer-events-none absolute top-1 z-10 rounded-md border border-abyss-500 bg-abyss-900/95 px-2.5 py-1.5 text-xs shadow-lg"
            style={
              x(hover) > width / 2 ? { right: width - x(hover) + 10 } : { left: x(hover) + 10 }
            }
          >
            <p className="data mb-1 text-mist-300">tick {Math.round(hover).toLocaleString('en')}</p>
            {series.map((s) => (
              <p key={s.label} className="flex items-center gap-1.5 text-mist-100">
                <span className="h-2 w-2 rounded-sm" style={{ background: s.color }} />
                {s.label}
                <span className="data ml-auto pl-3">
                  {Math.round(survivalAt(s.curve, hover) * 100)}% alive
                </span>
              </p>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
