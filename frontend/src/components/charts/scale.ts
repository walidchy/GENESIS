/** Small pure helpers shared by the charts. */

/** A round number at or above `value`, so axes end on a readable tick. */
export function niceCeil(value: number): number {
  if (value <= 0) return 1;
  const power = 10 ** Math.floor(Math.log10(value));
  const step = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((s) => s * power >= value * 0.999) ?? 10;
  return step * power;
}

/** Index of the entry closest to `target` in an ascending list. O(log n). */
export function nearestIndex(sorted: number[], target: number): number {
  let lo = 0;
  let hi = sorted.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if ((sorted[mid] ?? 0) <= target) lo = mid;
    else hi = mid;
  }
  const a = Math.abs((sorted[lo] ?? 0) - target);
  const b = Math.abs((sorted[hi] ?? 0) - target);
  return b < a ? hi : lo;
}

export function formatNumber(value: number): string {
  if (Math.abs(value) >= 100 || Number.isInteger(value)) {
    return Math.round(value).toLocaleString('en-US');
  }
  return value.toFixed(Math.abs(value) >= 10 ? 1 : 2);
}

export function linePath(
  xs: number[],
  ys: number[],
  sx: (v: number) => number,
  sy: (v: number) => number,
): string {
  let path = '';
  for (let i = 0; i < xs.length; i++) {
    path += `${i === 0 ? 'M' : 'L'}${sx(xs[i] ?? 0).toFixed(1)} ${sy(ys[i] ?? 0).toFixed(1)}`;
  }
  return path;
}

/**
 * Round tick values covering `[low, high]`: steps of 1, 2, 2.5 or 5 times a power of ten.
 * The first tick is at or below `low` and the last at or above `high`.
 */
export function niceTicks(low: number, high: number, target = 5): number[] {
  if (!Number.isFinite(low) || !Number.isFinite(high)) return [0, 1];
  if (low === high) {
    const pad = low === 0 ? 1 : Math.abs(low) * 0.1;
    low -= pad;
    high += pad;
  }
  const rough = (high - low) / Math.max(1, target);
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = ([1, 2, 2.5, 5, 10].find((s) => s * power >= rough) ?? 10) * power;
  const first = Math.floor(low / step + 1e-9) * step;
  const ticks: number[] = [];
  for (let value = first; value < high + step * (1 - 1e-9); value += step) {
    ticks.push(Number(value.toPrecision(12)));
  }
  return ticks;
}
