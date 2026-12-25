/**
 * One row per condition: every run as a dot, with the mean and its confidence interval above.
 * Showing the runs themselves keeps a mean from hiding a skewed or two-humped sample.
 */
import { useState } from 'react';

import { niceTicks } from '../../components/charts/scale';
import { useSize } from '../../hooks/useSize';
import type { Summary } from '../../types/experiments';
import { formatValue } from './design';

export interface StripRow {
  label: string;
  color: string;
  runs: { seed: number; value: number }[];
  summary: Summary;
}

const ROW = 46;
const PAD = { left: 10, right: 18, top: 6, bottom: 26 };

export function StripPlot({
  rows,
  label,
  unit,
}: {
  rows: StripRow[];
  label: string;
  unit: string;
}) {
  const [ref, { width }] = useSize<HTMLDivElement>();
  const [hover, setHover] = useState<{ x: number; y: number; text: string } | null>(null);
  const values = rows.flatMap((row) => [
    ...row.runs.map((run) => run.value),
    row.summary.ci_low,
    row.summary.ci_high,
  ]);
  const ticks = niceTicks(Math.min(...values), Math.max(...values), width < 420 ? 3 : 5);
  const low = ticks[0] ?? 0;
  const high = ticks[ticks.length - 1] ?? 1;
  const sx = (value: number) =>
    PAD.left + ((value - low) / (high - low || 1)) * Math.max(1, width - PAD.left - PAD.right);
  const height = PAD.top + rows.length * ROW + PAD.bottom;

  return (
    <div className="grid grid-cols-[minmax(5rem,11rem)_1fr] gap-x-3">
      <ul className="text-xs text-mist-200" style={{ paddingTop: PAD.top }}>
        {rows.map((row) => (
          <li key={row.label} className="flex items-center gap-2" style={{ height: ROW }}>
            <span className="size-2.5 shrink-0 rounded-sm" style={{ background: row.color }} />
            <span className="truncate" title={row.label}>
              {row.label}
            </span>
          </li>
        ))}
      </ul>
      <div ref={ref} className="relative min-w-0">
        {width > 0 && (
          <svg width={width} height={height} role="img" aria-label={label}>
            {ticks.map((tick) => (
              <g key={tick}>
                <line
                  x1={sx(tick)}
                  x2={sx(tick)}
                  y1={PAD.top}
                  y2={height - PAD.bottom}
                  className="stroke-abyss-500/50"
                />
                <text
                  x={sx(tick)}
                  y={height - PAD.bottom + 14}
                  textAnchor="middle"
                  className="fill-mist-400 font-mono text-[10px]"
                >
                  {formatValue(tick)}
                </text>
              </g>
            ))}
            {rows.map((row, r) => {
              const middle = PAD.top + r * ROW + ROW / 2;
              const { mean, ci_low: ciLow, ci_high: ciHigh } = row.summary;
              return (
                <g key={row.label}>
                  <path
                    d={`M${sx(ciLow)} ${middle - 9}H${sx(ciHigh)}M${sx(ciLow)} ${middle - 13}v8M${sx(ciHigh)} ${middle - 13}v8`}
                    className="stroke-mist-200"
                    strokeWidth={1.5}
                    fill="none"
                  />
                  <rect
                    x={sx(mean) - 1.5}
                    y={middle - 16}
                    width={3}
                    height={14}
                    rx={1}
                    className="fill-mist-50"
                  />
                  {row.runs.map((run, i) => {
                    const x = sx(run.value);
                    const y = middle + 7 + ((i % 3) - 1) * 4;
                    return (
                      <circle
                        key={run.seed}
                        cx={x}
                        cy={y}
                        r={4.5}
                        fill={row.color}
                        className="stroke-abyss-850"
                        strokeWidth={1.5}
                        onPointerEnter={() =>
                          setHover({
                            x,
                            y,
                            text: `seed ${run.seed}: ${formatValue(run.value)}${unit ? ` ${unit}` : ''}`,
                          })
                        }
                        onPointerLeave={() => setHover(null)}
                      />
                    );
                  })}
                </g>
              );
            })}
          </svg>
        )}
        {hover && (
          <p
            className="data pointer-events-none absolute z-10 -translate-x-1/2 rounded border border-abyss-500 bg-abyss-900 px-2 py-1 text-[0.68rem] whitespace-nowrap text-mist-100"
            style={{ left: Math.min(Math.max(hover.x, 60), width - 60), top: hover.y + 10 }}
          >
            {hover.text}
          </p>
        )}
        <p className="text-right text-[0.68rem] text-mist-400">
          Dots are single runs. Bar and whiskers: mean and its 95% confidence interval.
        </p>
      </div>
    </div>
  );
}
