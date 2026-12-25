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
