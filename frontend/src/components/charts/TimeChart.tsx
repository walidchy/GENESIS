/** Lines over simulated time, with a crosshair, event marks and an optional pickable cursor. */
import { useState } from 'react';

import { useSize } from '../../hooks/useSize';
import { formatNumber, linePath, nearestIndex, niceCeil } from './scale';

export interface TimeSeries {
  key: string;
  label: string;
  color: string;
  ticks: number[];
  values: number[];
  /** Dashed and faint: a comparison run, not the one being watched. */
  reference?: boolean;
}

export interface TimeMark {
  tick: number;
  label: string;
}

const PAD = { top: 10, right: 10, bottom: 18, left: 40 };

export function TimeChart({
  series,
  marks = [],
  cursor = null,
  onPick,
  from = 0,
  ceiling,
  label,
  className = 'h-full',
}: {
  series: TimeSeries[];
  marks?: TimeMark[];
  cursor?: number | null;
  onPick?: (tick: number) => void;
  from?: number;
  /** Top of the axis for a quantity with a known upper bound, such as a share (1). */
  ceiling?: number;
  label: string;
  className?: string;
}) {
  const [ref, { width, height }] = useSize<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);

  const last = Math.max(from + 1, ...series.map((s) => s.ticks[s.ticks.length - 1] ?? 0));
  const top = ceiling ?? niceCeil(Math.max(0, ...series.flatMap((s) => s.values)));
  const inner = {
    width: Math.max(1, width - PAD.left - PAD.right),
    height: Math.max(1, height - PAD.top - PAD.bottom),
  };
  const sx = (tick: number) => PAD.left + ((tick - from) / (last - from)) * inner.width;
  const sy = (value: number) => PAD.top + (1 - value / top) * inner.height;
  const tickAt = (event: React.PointerEvent) => {
    const box = event.currentTarget.getBoundingClientRect();
    const share = (event.clientX - box.left - PAD.left) / inner.width;
    return Math.round(from + Math.min(1, Math.max(0, share)) * (last - from));
  };

  const near = hover === null ? [] : marks.filter((m) => Math.abs(sx(m.tick) - sx(hover)) < 7);
  return (
    <div ref={ref} className={`relative min-h-0 ${className}`}>
      {width > 0 && (
        <svg
          width={width}
          height={height}
          role="img"
          aria-label={label}
          className={onPick ? 'cursor-pointer' : ''}
          onPointerMove={(event) => setHover(tickAt(event))}
          onPointerLeave={() => setHover(null)}
          onClick={(event) => onPick?.(tickAt(event as unknown as React.PointerEvent))}
        >
          {[0, 0.5, 1].map((share) => (
            <g key={share}>
              <line
                x1={PAD.left}
                x2={width - PAD.right}
                y1={sy(top * share)}
                y2={sy(top * share)}
                className="stroke-abyss-500/50"
              />
              <text
                x={PAD.left - 6}
                y={sy(top * share) + 3}
                textAnchor="end"
                className="fill-mist-400 font-mono text-[9px]"
              >
                {formatNumber(top * share)}
              </text>
            </g>
          ))}
          <text x={PAD.left} y={height - 4} className="fill-mist-400 font-mono text-[9px]">
            {formatNumber(from)}
          </text>
          <text
            x={width - PAD.right}
            y={height - 4}
            textAnchor="end"
            className="fill-mist-400 font-mono text-[9px]"
          >
            tick {formatNumber(last)}
          </text>
          {marks.map((mark, i) => (
            <path
              key={i}
              d={`M${sx(mark.tick)} ${PAD.top - 4}l4 -5h-8z M${sx(mark.tick)} ${PAD.top}V${height - PAD.bottom}`}
              className="fill-mist-200 stroke-mist-300/35"
              strokeDasharray="2 3"
            />
          ))}
          {series.map((s) => (
            <path
              key={s.key}
              d={linePath(s.ticks, s.values, sx, sy)}
              fill="none"
              stroke={s.color}
              strokeWidth={s.reference ? 1.5 : 2}
              strokeOpacity={s.reference ? 0.65 : 1}
              strokeDasharray={s.reference ? '5 4' : undefined}
              strokeLinejoin="round"
            />
          ))}
          {cursor !== null && (
            <g>
              <line
                x1={sx(cursor)}
                x2={sx(cursor)}
                y1={PAD.top - 2}
                y2={height - PAD.bottom}
                className="stroke-mist-50"
                strokeWidth={1.5}
              />
              <circle cx={sx(cursor)} cy={PAD.top - 2} r={4} className="fill-mist-50" />
            </g>
          )}
          {hover !== null && (
            <g pointerEvents="none">
              <line
                x1={sx(hover)}
                x2={sx(hover)}
                y1={PAD.top}
                y2={height - PAD.bottom}
                className="stroke-mist-300/60"
              />
              {series.map((s) => {
                const i = nearestIndex(s.ticks, hover);
                return (
                  <circle
                    key={s.key}
                    cx={sx(s.ticks[i] ?? 0)}
                    cy={sy(s.values[i] ?? 0)}
                    r={4}
                    fill={s.color}
                    className="stroke-abyss-850"
                    strokeWidth={2}
                  />
                );
              })}
            </g>
          )}
        </svg>
      )}
      {hover !== null && width > 0 && (
        <div
          className="panel pointer-events-none absolute z-20 w-max max-w-64 px-2.5 py-1.5 text-xs"
          style={{
            bottom: height - PAD.top - 6,
            left: Math.min(Math.max(0, sx(hover) - 70), Math.max(0, width - 170)),
          }}
        >
          <p className="data text-mist-400">tick {formatNumber(hover)}</p>
          {series.map((s) => (
            <p key={s.key} className="flex items-center gap-2 text-mist-100">
              <span
                aria-hidden
                className="h-0.5 w-3 shrink-0 rounded"
                style={{ background: s.color, opacity: s.reference ? 0.65 : 1 }}
              />
              <span className="text-mist-300">{s.label}</span>
              <span className="data ml-auto pl-3">
                {formatNumber(s.values[nearestIndex(s.ticks, hover)] ?? 0)}
              </span>
            </p>
          ))}
          {near.map((mark, i) => (
            <p key={i} className="text-mist-200">
              ▾ {mark.label}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}

export function ChartLegend({ series }: { series: TimeSeries[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-mist-300">
      {series.map((s) => (
        <li key={s.key} className="flex items-center gap-1.5">
          <svg width="16" height="4" aria-hidden>
            <line
              x1="0"
              x2="16"
              y1="2"
              y2="2"
              stroke={s.color}
              strokeWidth="2"
              strokeDasharray={s.reference ? '4 3' : undefined}
            />
          </svg>
          {s.label}
        </li>
      ))}
    </ul>
  );
}
