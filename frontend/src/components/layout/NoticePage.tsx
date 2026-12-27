import type { ReactNode } from 'react';

import { SiteHeader } from './SiteHeader';

/** A page with one thing to say: an address that leads nowhere, an engine that does not answer. */
export function NoticePage({
  title,
  children,
  actions,
}: {
  title: string;
  children: ReactNode;
  actions: ReactNode;
}) {
  return (
    <>
      <SiteHeader />
      <main id="content" className="mx-auto max-w-6xl px-5 py-20 sm:px-6 md:py-28">
        <h1 className="font-display text-3xl leading-tight font-light text-mist-50 md:text-4xl">
          {title}
        </h1>
        <div className="mt-5 max-w-2xl text-base leading-relaxed text-mist-300 md:text-lg">
          {children}
        </div>
        <div className="mt-8 flex flex-wrap gap-3">{actions}</div>
      </main>
    </>
  );
}
