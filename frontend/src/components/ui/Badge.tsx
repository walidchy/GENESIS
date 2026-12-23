import type { ReactNode } from 'react';

import { cx } from '../../lib/cx';

export type Tone = 'neutral' | 'lumen' | 'moss' | 'iris' | 'ember' | 'alarm';

const TONES: Record<Tone, string> = {
  neutral: 'border-abyss-500 bg-abyss-700/60 text-mist-300',
  lumen: 'border-lumen-500/40 bg-lumen-500/10 text-lumen-300',
  moss: 'border-moss-500/40 bg-moss-500/10 text-moss-300',
  iris: 'border-iris-500/40 bg-iris-500/10 text-iris-300',
  ember: 'border-ember-500/40 bg-ember-500/10 text-ember-300',
  alarm: 'border-alarm-500/40 bg-alarm-500/10 text-alarm-400',
};

export function Badge({
  tone = 'neutral',
  children,
  className,
}: {
  tone?: Tone;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cx(
        'inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 font-mono text-[0.68rem] tracking-wide',
        TONES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function StatusDot({ tone, live = false }: { tone: Tone; live?: boolean }) {
  const color: Record<Tone, string> = {
    neutral: 'bg-mist-500 text-mist-500',
    lumen: 'bg-lumen-400 text-lumen-400',
    moss: 'bg-moss-400 text-moss-400',
    iris: 'bg-iris-400 text-iris-400',
    ember: 'bg-ember-400 text-ember-400',
    alarm: 'bg-alarm-500 text-alarm-500',
  };
  return (
    <span
      aria-hidden
      className={cx('inline-block size-2 rounded-full', color[tone], live && 'animate-pulse-dot')}
    />
  );
}
