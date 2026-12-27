import { useId } from 'react';
import { LUMEN_200, LUMEN_400, MOSS_400 } from '../../styles/tokens';

/**
 * The GENESIS mark: an open cell membrane forming a "G", a two-strand helix entering it as
 * the crossbar, and a glowing nucleus. Geometry is shared with assets/brand/*.svg.
 */
export function GenesisMark({
  size = 32,
  title = 'GENESIS',
  className,
}: {
  size?: number;
  title?: string;
  className?: string;
}) {
  const id = useId().replace(/:/g, '');
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      role="img"
      aria-label={title}
      className={className}
    >
      <defs>
        <radialGradient id={`core-${id}`} cx="50%" cy="50%" r="50%">
          <stop offset="0" stopColor={LUMEN_200} />
          <stop offset="0.55" stopColor={LUMEN_400} />
          <stop offset="1" stopColor={LUMEN_400} stopOpacity="0" />
        </radialGradient>
      </defs>
      <circle cx="32" cy="32" r="11" fill={`url(#core-${id})`} opacity="0.5" />
      <path
        d="M48.85 17.86 A22 22 0 1 0 53.79 35.06"
        fill="none"
        stroke={LUMEN_400}
        strokeWidth="5"
        strokeLinecap="round"
      />
      <path
        d="M53.79 35.06 C47.5 35.6 45.5 29.2 39.5 31.6"
        fill="none"
        stroke={MOSS_400}
        strokeWidth="2.6"
        strokeLinecap="round"
      />
      <path
        d="M53.4 31.2 C47.4 30.4 45.6 36.6 39.6 34.6"
        fill="none"
        stroke={LUMEN_400}
        strokeWidth="2.6"
        strokeLinecap="round"
      />
      <circle cx="32" cy="33" r="5" fill={LUMEN_200} />
    </svg>
  );
}

export function GenesisWordmark({ className }: { className?: string }) {
  return (
    <span className={className}>
      <span className="font-display text-[1.05em] font-medium tracking-[0.32em]">GENESIS</span>
    </span>
  );
}
