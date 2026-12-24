import type { ReactNode } from 'react';

import { Link } from 'react-router';

import { LINKS } from '../../app/links';
import { GenesisMark, GenesisWordmark } from '../../components/brand/GenesisMark';
import { BackendStatus } from '../system/BackendStatus';

const PILLARS: Array<{ eyebrow: string; title: string; body: string; accent: string }> = [
  {
    eyebrow: '01 · ecosystem',
    title: 'A world with constraints',
    body: 'Biomes, temperature, obstacles and regenerating food. Energy is finite: every movement, sense and offspring has a cost.',
    accent: 'text-lumen-300',
  },
  {
    eyebrow: '02 · genome',
    title: 'Heredity and variation',
    body: 'Organisms carry genomes of bounded traits. Offspring inherit them with mutation; lineages persist, diverge or go extinct.',
    accent: 'text-moss-300',
  },
  {
    eyebrow: '03 · neural controller',
    title: 'Perception → decision',
    body: 'Each organism senses only its surroundings. A small neural network turns observations into actions; its weights evolve.',
    accent: 'text-iris-300',
  },
  {
    eyebrow: '04 · research',
    title: 'Experiments you can trust',
    body: 'Seeded, reproducible runs. Multi-seed comparisons with proper statistics, replays and alternative timelines.',
    accent: 'text-ember-300',
  },
];

function ExternalLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="text-sm text-mist-300 transition-colors hover:text-lumen-300"
    >
      {children}
    </a>
  );
}

export function LandingPage() {
  return (
    <div className="relative isolate overflow-hidden">
      {/* microscope-reticle backdrop: purely decorative, contains no simulated organisms */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_50%_-10%,rgb(34_211_192/0.16),transparent_60%),radial-gradient(ellipse_at_85%_80%,rgb(139_124_246/0.10),transparent_55%)]"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 -z-10 opacity-[0.07] [background-image:linear-gradient(rgb(169_184_200)_1px,transparent_1px),linear-gradient(90deg,rgb(169_184_200)_1px,transparent_1px)] [background-size:48px_48px] [mask-image:radial-gradient(ellipse_at_center,black,transparent_75%)]"
      />

      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <a href="/" className="flex items-center gap-3 text-mist-50" aria-label="GENESIS home">
          <GenesisMark size={30} />
          <GenesisWordmark className="text-sm" />
        </a>
        <nav aria-label="Primary" className="flex items-center gap-6">
          <ExternalLink href={LINKS.docs}>Documentation</ExternalLink>
          <ExternalLink href={LINKS.repository}>GitHub</ExternalLink>
          <BackendStatus />
        </nav>
      </header>

      <main>
        <section className="mx-auto flex max-w-6xl flex-col items-start gap-8 px-6 pt-20 pb-24 md:pt-28">
          <p className="eyebrow">artificial life · evolution · neural intelligence</p>
          <h1 className="max-w-4xl font-display text-5xl leading-[1.05] font-light text-mist-50 md:text-7xl">
            A living laboratory for <em className="text-lumen-300 not-italic">digital organisms</em>
            .
          </h1>
          <p className="max-w-2xl text-lg leading-relaxed text-mist-300">
            GENESIS simulates autonomous organisms with heritable genomes and neural controllers.
            They forage, compete, reproduce, mutate and die. Everything you observe emerges from the
            implemented rules — nothing is scripted to look alive.
          </p>
          <div className="flex flex-wrap items-center gap-4">
            <Link
              to="/world"
              className="inline-flex h-12 items-center rounded-lg bg-lumen-400 px-6 font-medium text-abyss-950 shadow-[var(--shadow-glow)] transition-colors hover:bg-lumen-300"
            >
              Enter the live lab
            </Link>
            <a
              href={LINKS.architecture}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-12 items-center rounded-lg border border-abyss-500 px-6 text-mist-100 transition-colors hover:border-lumen-500/60"
            >
              Architecture
            </a>
            <a
              href={LINKS.repository}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-12 items-center rounded-lg border border-abyss-500 px-6 text-mist-100 transition-colors hover:border-lumen-500/60"
            >
              Source on GitHub
            </a>
          </div>
        </section>

        <section
          aria-labelledby="pillars-title"
          className="mx-auto max-w-6xl border-t border-abyss-600/60 px-6 py-20"
        >
          <h2 id="pillars-title" className="eyebrow mb-10">
            four layers of a simulated life
          </h2>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {PILLARS.map((pillar) => (
              <article key={pillar.title} className="panel p-6">
                <p
                  className={`font-mono text-[0.68rem] tracking-[0.2em] uppercase ${pillar.accent}`}
                >
                  {pillar.eyebrow}
                </p>
                <h3 className="mt-3 font-display text-xl text-mist-50">{pillar.title}</h3>
                <p className="mt-3 text-sm leading-relaxed text-mist-300">{pillar.body}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-6 pb-24">
          <div className="panel grid gap-6 p-8 md:grid-cols-[1fr_2fr]">
            <h2 className="font-display text-2xl text-mist-50">What GENESIS is not</h2>
            <p className="text-sm leading-relaxed text-mist-300">
              GENESIS does not create life or conscious beings. Its organisms are simplified
              computational models inspired by living systems. They do not feel, understand or
              intend; any claim about their behaviour must be backed by a measurement from a
              reproducible experiment.
            </p>
          </div>
        </section>
      </main>

      <footer className="border-t border-abyss-600/60">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-6 text-xs text-mist-500">
          <span>
            GENESIS · built by{' '}
            <a href={LINKS.author} className="hover:text-mist-300" target="_blank" rel="noreferrer">
              Walid Chyboub
            </a>{' '}
            · MIT license
          </span>
          <span className="font-mono">engine runs locally · no cloud services required</span>
        </div>
      </footer>
    </div>
  );
}
