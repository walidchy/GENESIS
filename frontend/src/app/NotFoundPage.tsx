import { Link, useLocation } from 'react-router';

import { SiteHeader } from '../components/layout/SiteHeader';
import { buttonClass } from '../components/ui/buttonClass';

export function NotFoundPage() {
  const { pathname } = useLocation();
  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-5 py-20 sm:px-6 md:py-28">
        <h1 className="font-display text-3xl leading-tight font-light text-mist-50 md:text-4xl">
          This habitat does not exist.
        </h1>
        <p className="mt-5 max-w-2xl text-base leading-relaxed text-mist-300 md:text-lg">
          GENESIS has no page at{' '}
          <span className="font-mono text-[0.9em] break-all text-mist-100">{pathname}</span>. The
          worlds are in the lab, and what was measured on them is on the home page.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link to="/world" className={buttonClass('primary', 'lg')}>
            Open the lab
          </Link>
          <Link to="/" className={buttonClass('secondary', 'lg')}>
            Return to the surface
          </Link>
        </div>
      </main>
    </>
  );
}
