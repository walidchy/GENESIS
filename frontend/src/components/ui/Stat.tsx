import type { ReactNode } from 'react';

import { cx } from '../../lib/cx';

export function Stat({
  label,
  value,
  unit,
  hint,
  tone = 'text-mist-50',
}: {
  label: string;
  value: ReactNode;
  unit?: string;
  hint?: string;
  tone?: string;
}) {
  return (
    <div title={hint} className="min-w-0">
      <p className="label truncate">{label}</p>
      <p className={cx('truncate text-lg leading-tight font-medium', tone)}>
        {value}
        {unit && <span className="ml-1 text-xs text-mist-400">{unit}</span>}
      </p>
    </div>
  );
}

export function Kbd({ children }: { children: ReactNode }) {
  return (
    <kbd className="rounded-sm border border-abyss-500 bg-abyss-700 px-1.5 py-0.5 font-mono text-2xs text-mist-200">
      {children}
    </kbd>
  );
}
