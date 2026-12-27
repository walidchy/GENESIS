import { Link, NavLink } from 'react-router';

import { LINKS } from '../../app/links';
import { BackendStatus } from '../../features/system/BackendStatus';
import { cx } from '../../lib/cx';
import { GenesisMark, GenesisWordmark } from '../brand/GenesisMark';

const LINK = 'text-sm text-mist-300 transition-colors hover:text-mist-50';

function Internal({ to, children }: { to: string; children: string }) {
  return (
    <NavLink to={to} className={({ isActive }) => cx(LINK, isActive && 'text-mist-50')}>
      {children}
    </NavLink>
  );
}

function External({ href, children }: { href: string; children: string }) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className={cx(LINK, 'hidden sm:inline')}>
      {children}
    </a>
  );
}

/** The bar at the top of every page that is not the lab itself. */
export function SiteHeader() {
  return (
    <header className="border-b border-abyss-600/60 bg-abyss-900">
      <a
        href="#content"
        className="sr-only rounded-md bg-abyss-700 px-3 py-2 text-sm text-mist-50 focus:not-sr-only focus:absolute focus:top-3 focus:left-4 focus:z-50"
      >
        Skip to the content
      </a>
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-5 sm:px-6">
        <Link to="/" className="flex items-center gap-3 text-mist-50" aria-label="GENESIS home">
          <GenesisMark size={28} />
          <GenesisWordmark className="hidden text-sm min-[420px]:inline" />
        </Link>
        <nav aria-label="Primary" className="flex items-center gap-x-5 sm:gap-x-6">
          <Internal to="/world">Lab</Internal>
          <Internal to="/experiments">Experiments</Internal>
          <External href={LINKS.docs}>Documentation</External>
          <External href={LINKS.repository}>GitHub</External>
          <BackendStatus />
        </nav>
      </div>
    </header>
  );
}
