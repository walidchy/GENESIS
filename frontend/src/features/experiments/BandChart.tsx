/** Mean of a quantity over time for each condition, with the confidence band across runs. */
import { useState } from 'react';

import { formatNumber, nearestIndex, niceCeil } from '../../components/charts/scale';
import { useSize } from '../../hooks/useSize';
import type { Band } from '../../types/experiments';
import { formatValue } from './design';

export interface BandSeries {
  label: string;
  color: string;
  band: Band;
}

const PAD = { left: 46, right: 12, top: 10, bottom: 22 };

/** Split a series at its gaps, so an undefined stretch is left empty instead of bridged. */
function segments(values: (number | null)[]): number[][] {
  const parts: number[][] = [];
  let current: number[] = [];
  values.forEach((value, i) => {
    if (value === null) {
      if (current.length) parts.push(current);
      current = [];
    } else current.push(i);
  });
  if (current.length) parts.push(current);
  return parts;
}

export function BandChart({
  ticks,
  series,
  label,
  height = 240,
}: {
  ticks: number[];
  series: BandSeries[];
  label: string;
  height?: number;
}) {
  const [ref, { width }] = useSize<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const last = ticks[ticks.length - 1] ?? 1;
  const peak = Math.max(0, ...series.flatMap((s) => s.band.high.map((v) => v ?? 0)));
  const top = niceCeil(peak);
  const sx = (tick: number) =>
    PAD.left + (tick / (last || 1)) * Math.max(1, width - PAD.left - PAD.right);
  const sy = (value: number) =>
    height - PAD.bottom - (value / top) * (height - PAD.top - PAD.bottom);
  const at = (i: number) => sx(ticks[i] ?? 0);
  const line = (values: (number | null)[], part: number[]) =>
    part
      .map((i, k) => `${k ? 'L' : 'M'}${at(i).toFixed(1)} ${sy(values[i] ?? 0).toFixed(1)}`)
      .join('');

  return (
    <div>
      <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-mist-200">
        {series.map((s) => (
          <li key={s.label} className="flex items-center gap-1.5">
            <span className="h-0.5 w-4 rounded-full" style={{ background: s.color }} />
            {s.label}
          </li>
        ))}
      </ul>
      <div ref={ref} className="relative">
        {width > 0 && (
          <svg
            width={width}
            height={height}
            role="img"
            aria-label={label}
            onPointerMove={(event) => {
              const box = event.currentTarget.getBoundingClientRect();
              const share = (event.clientX - box.left - PAD.left) / (width - PAD.left - PAD.right);
              setHover(nearestIndex(ticks, Math.min(1, Math.max(0, share)) * last));
            }}
            onPointerLeave={() => setHover(null)}
          >
            {[0, 0.25, 0.5, 0.75, 1].map((share) => (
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
                  className="fill-mist-400 font-mono text-[10px]"
                >
                  {formatNumber(top * share)}
                </text>
              </g>
            ))}
            <text x={PAD.left} y={height - 5} className="fill-mist-400 font-mono text-[10px]">
              0
            </text>
            <text
              x={width - PAD.right}
              y={height - 5}
              textAnchor="end"
              className="fill-mist-400 font-mono text-[10px]"
            >
              tick {formatNumber(last)}
            </text>
            {series.map((s) =>
              segments(s.band.mean).map((part) => (
                <g key={`${s.label}-${part[0]}`}>
                  <path
                    d={`${line(s.band.high, part)}${[...part]
                      .reverse()
                      .map((i) => `L${at(i).toFixed(1)} ${sy(s.band.low[i] ?? 0).toFixed(1)}`)
                      .join('')}Z`}
                    fill={s.color}
                    opacity={0.16}
                  />
                  <path d={line(s.band.mean, part)} stroke={s.color} strokeWidth={2} fill="none" />
                </g>
              )),
            )}
            {hover !== null && (
              <line
                x1={at(hover)}
                x2={at(hover)}
                y1={PAD.top}
                y2={height - PAD.bottom}
                className="stroke-mist-300/60"
              />
            )}
          </svg>
        )}
        {hover !== null && (
          <div
            className="pointer-events-none absolute top-1 z-10 rounded border border-abyss-500 bg-abyss-900/95 px-2.5 py-1.5 text-[0.7rem] text-mist-100"
            style={
              at(hover) > width / 2 ? { right: width - at(hover) + 10 } : { left: at(hover) + 10 }
            }
          >
            <p className="data mb-1 text-mist-300">tick {formatNumber(ticks[hover] ?? 0)}</p>
            {series.map((s) => {
              const mean = s.band.mean[hover];
              return (
                <p key={s.label} className="flex items-center gap-1.5 whitespace-nowrap">
                  <span className="size-2 rounded-sm" style={{ background: s.color }} />
                  <span className="text-mist-300">{s.label}</span>
                  <span className="data ml-auto pl-3">
                    {mean === null || mean === undefined
                      ? 'none alive'
                      : `${formatValue(mean)} (${formatValue(s.band.low[hover] ?? mean)} to ${formatValue(s.band.high[hover] ?? mean)})`}
                  </span>
                </p>
              );
            })}
          </div>
        )}
      </div>
      <p className="mt-1 text-right text-[0.68rem] text-mist-400">
        Lines: mean across runs. Bands: 95% confidence interval of that mean.
      </p>
    </div>
  );
}
