import type { ReactNode } from 'react';

import { cx } from '../../lib/cx';

export function Panel({
  title,
  eyebrow,
  actions,
  children,
  className,
  bodyClassName,
}: {
  title?: ReactNode;
  eyebrow?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}) {
  return (
    <section className={cx('panel flex flex-col overflow-hidden', className)}>
      {(title || eyebrow || actions) && (
        <header className="flex items-start justify-between gap-3 border-b border-abyss-600/60 px-4 py-3">
          <div className="min-w-0">
            {eyebrow && <p className="eyebrow">{eyebrow}</p>}
            {title && <h2 className="truncate text-sm font-semibold text-mist-50">{title}</h2>}
          </div>
          {actions && <div className="flex shrink-0 items-center gap-1">{actions}</div>}
        </header>
      )}
      <div className={cx('min-h-0 flex-1', bodyClassName ?? 'p-4')}>{children}</div>
    </section>
  );
}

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
      <p className="eyebrow truncate max-sm:tracking-[0.06em]">{label}</p>
      <p className={cx('data truncate text-lg leading-tight', tone)}>
        {value}
        {unit && <span className="ml-1 text-xs text-mist-400">{unit}</span>}
      </p>
    </div>
  );
}

export function Kbd({ children }: { children: ReactNode }) {
  return (
    <kbd className="rounded border border-abyss-500 bg-abyss-700 px-1.5 py-0.5 font-mono text-[0.65rem] text-mist-200">
      {children}
    </kbd>
  );
}
