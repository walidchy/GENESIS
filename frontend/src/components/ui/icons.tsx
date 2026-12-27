/** Line icons drawn for GENESIS on a 20×20 grid. Decorative: the button carries the name. */
import type { ReactNode } from 'react';

function icon(children: ReactNode) {
  return function Icon({ size = 18 }: { size?: number }) {
    return (
      <svg
        width={size}
        height={size}
        viewBox="0 0 20 20"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden
      >
        {children}
      </svg>
    );
  };
}

export const PlayIcon = icon(<path d="M6 4l10 6-10 6z" fill="currentColor" />);
export const PauseIcon = icon(<path d="M7 4v12M13 4v12" strokeWidth="2.6" />);
export const CloseIcon = icon(<path d="M5.5 5.5l9 9M14.5 5.5l-9 9" />);
export const StepIcon = icon(<path d="M5 4l8 6-8 6zM16 4v12" />);
export const ResetIcon = icon(<path d="M4 10a6 6 0 1 0 2-4.5M4 3v3.5h3.5" />);
export const HomeIcon = icon(<path d="M3 7V3h4M13 3h4v4M17 13v4h-4M7 17H3v-4M8 10h4M10 8v4" />);
export const EyeIcon = icon(
  <>
    <path d="M2 10s3-5 8-5 8 5 8 5-3 5-8 5-8-5-8-5z" />
    <circle cx="10" cy="10" r="2.2" />
  </>,
);
export const BranchIcon = icon(
  <>
    <circle cx="5" cy="4" r="1.8" />
    <circle cx="5" cy="16" r="1.8" />
    <circle cx="15" cy="7" r="1.8" />
    <path d="M5 6v8M15 9c0 3.5-10 1.5-10 5" />
  </>,
);
export const SaveIcon = icon(<path d="M10 3v9M6 8.5l4 4 4-4M4 16.5h12" />);
export const OpenIcon = icon(<path d="M10 12.5v-9M6 7l4-4 4 4M4 16.5h12" />);
export const DroughtIcon = icon(
  <>
    <circle cx="10" cy="6" r="2.6" />
    <path d="M10 1v.8M5 6h-.8M15.8 6H15M3 13h5l1.5 2.5L12 13h5M6 17l1-1.5M13.5 17l-.8-1.8" />
  </>,
);
export const BloomIcon = icon(
  <path d="M10 17v-7M10 10C10 6 7 4 4 4c0 4 2.5 6 6 6zM10 12c0-3 2.500-5 6-5 0 3.500-2.500 5-6 5z" />,
);
export const HeatIcon = icon(
  <path d="M10 2c1 3.500 5 5 5 9.500a5 5 0 0 1-10 0C5 9 7 8 7.500 5.500 9 6.500 10 4.500 10 2zM10 17a2.200 2.200 0 0 1-2.200-2.300C7.800 13.200 10 12 10 10.500c1.500 1.500 2.200 2.700 2.200 4.200A2.200 2.200 0 0 1 10 17z" />,
);
export const ColdIcon = icon(
  <path d="M10 2v16M3 6l14 8M17 6L3 14M8 3.500l2 2 2-2M8 16.500l2-2 2 2" />,
);
export const MeteorIcon = icon(
  <>
    <circle cx="7" cy="13" r="4" />
    <path d="M10.500 9.500L17 3M12 13l4-4M7 8l4-4M6 12.500h.01M8 14.500h.01" />
  </>,
);
export const MigrationIcon = icon(
  <path d="M2 14c3-1 4-5 8-5M8 6.500L10.500 9 8 11.500M10 15c2.500-.5 3.500-3 7-3M15 9.500l2.300 2.500L15 14.500" />,
);
