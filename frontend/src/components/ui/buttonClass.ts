import { cx } from '../../lib/cx';

export type Variant = 'primary' | 'secondary' | 'ghost' | 'danger';
export type Size = 'sm' | 'md' | 'lg';

const VARIANTS: Record<Variant, string> = {
  primary:
    'bg-lumen-400 text-abyss-950 hover:bg-lumen-300 shadow-[var(--shadow-glow)] disabled:bg-abyss-600 disabled:text-mist-500 disabled:shadow-none',
  secondary:
    'border border-abyss-500 bg-abyss-800/80 text-mist-100 hover:border-lumen-500/60 hover:text-lumen-200 disabled:text-mist-500',
  ghost: 'text-mist-300 hover:bg-abyss-700/70 hover:text-mist-50 disabled:text-mist-500',
  danger:
    'border border-alarm-500/50 bg-alarm-500/10 text-alarm-400 hover:bg-alarm-500/20 disabled:opacity-50',
};

const SIZES: Record<Size, string> = {
  sm: 'h-8 gap-1.5 px-2.5 text-xs',
  md: 'h-10 gap-2 px-4 text-sm',
  lg: 'h-12 gap-2.5 px-6 text-base',
};

const BASE =
  'inline-flex items-center justify-center rounded-lg font-medium transition-colors duration-150 select-none disabled:cursor-not-allowed';

/** The look of a button, for a link that acts as one. */
export function buttonClass(variant: Variant = 'secondary', size: Size = 'md'): string {
  return cx(BASE, VARIANTS[variant], SIZES[size]);
}
